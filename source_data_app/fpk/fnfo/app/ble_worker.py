#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BLE 数据推送 worker（Fnfo 2.1）

BlueZ/WinRT + Bleak + 乐鑫 protocomm（esp_prov Security 1）实现 ESP32-C3
蓝牙加密推送（第 2 数据通道）。Fnfo 2.1.0 起 BLE 只用于数据传输，
不再承担 Wi-Fi 配网。模块职责：

  - BlePushSender()     常驻推送线程：断线自动重连、队列丢旧保新、非阻塞 send()
  - scan_devices()      同步扫描周边 Fnfo 设备（状态页「蓝牙设备」下拉列表用）
  - preflight()         BlueZ 环境 / 适配器 / 电源 / 权限预检（状态页展示）

BLE 传输、Security 1 加密与 protobuf 编解码全部复用 app/esp_prov/ 中的
乐鑫官方客户端代码（来源与裁剪说明见 app/esp_prov/README.md）。
"""

import asyncio
import glob
import json
import os
import queue
import sys
import threading

# 离线依赖（vendor 解包 wheel）与乐鑫 esp_prov 客户端必须先加入 sys.path
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
# vendor 内 cryptography 是 NAS/Linux 原生扩展；Windows 必须优先使用本机 / PyInstaller
# 打包的 WinRT 与 cryptography，不能让 Linux .so 抢占模块搜索路径。
_DEP_PATHS = [os.path.join(_APP_DIR, "esp_prov")]
if os.name != "nt":
    _DEP_PATHS.insert(0, os.path.join(_APP_DIR, "vendor"))
for _p in reversed(_DEP_PATHS):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

# 与 ESP32_display_fnfo20 固件 FNFO_SERVICE_UUID_TEXT 一致
SERVICE_UUID = "7c9e4f10-6b52-4f0e-9f31-2d7a64f0b821"

# BLE 相关依赖缺失时（无 vendor / 系统库不全）bridge 仍可正常串口推送：
# 全部导入包进 try，preflight 以 ERROR_TEXT["dependency"] 给出中文错误
BLE_DEPS_OK = False
BLE_DEPS_ERROR = ""
try:
    import bleak                      # noqa: F401  (ble_cli 依赖检测)
    from bleak import BleakScanner    # noqa: F401
    import dbus_fast                  # noqa: F401  预检读适配器属性用
    from dbus_fast import Variant     # noqa: F401  managed_objects 属性解包用
    import proto                      # noqa: F401
    import security                   # noqa: F401
    import transport                  # noqa: F401
    import prov                       # noqa: F401
    from utils import str_to_bytes    # noqa: F401
    import esp_prov as esp_prov_cli   # noqa: F401  官方 session helper
    BLE_DEPS_OK = True
except Exception as _exc:             # ImportError / protobuf 兼容性错误等
    BLE_DEPS_ERROR = f"{type(_exc).__name__}: {_exc}"

ERROR_TEXT = {
    "service": "BlueZ 服务未运行",
    "adapter": "未检测到蓝牙适配器",
    "power": "蓝牙适配器已关闭",
    "rfkill": "蓝牙适配器被 rfkill 阻止",
    "permission": "当前进程无 BlueZ D-Bus 权限",
    "dependency": "缺少 Python BLE 依赖",
}

# BLE 推送通道：Security 1 会话建立后向 fnfo-push（GATT ff54）写加密 JSON。
# PoP 是固件编译期公开的物理持有证明，不从配置读取、不写入日志或 API；
# 修改 FNFO_POP 时需与固件同步重编译。
PUSH_ENDPOINT = "fnfo-push"
FNFO_POP = "fnfo2026"


async def _scan_devices_async(adapter="", timeout=8):
    """Bleak 扫描周边 Fnfo 设备：广播名 FNFO_ 前缀（2.1 固件唯一名 FNFO_+MAC 末 4 位）
    或广播服务 UUID（兼容 2.0 固件）。返回 [{address, name, rssi}] 按 RSSI 降序；
    扫描异常向上抛，由调用方决定提示方式。"""
    from bleak import BleakScanner
    kwargs = {"timeout": timeout, "return_adv": True}
    if os.name != "nt" and adapter:
        kwargs["adapter"] = adapter
    found = []
    for dev, adv in (await BleakScanner.discover(**kwargs)).values():
        name = dev.name or adv.local_name or ""
        uuids = [u.lower() for u in (adv.service_uuids or [])]
        if name.upper().startswith("FNFO_") or SERVICE_UUID.lower() in uuids:
            found.append({"address": dev.address, "name": name,
                          "rssi": adv.rssi if isinstance(adv.rssi, int) else -200})
    found.sort(key=lambda d: d["rssi"], reverse=True)
    return found


def scan_devices(adapter="", timeout=8):
    """同步扫描入口（bridge.py 在 HTTP 线程直接调用，一次约 timeout 秒）。
    结果 [{address, name, rssi}]；蓝牙依赖缺失时抛 RuntimeError。"""
    if not BLE_DEPS_OK:
        raise RuntimeError(ERROR_TEXT["dependency"] + (f"（{BLE_DEPS_ERROR}）" if BLE_DEPS_ERROR else ""))
    return asyncio.run(_scan_devices_async(adapter, timeout))


class BlePushSender:
    """protocomm Security 1 推送：专用线程、独立事件循环、断线自动重连。
    send() 非阻塞，队列满时丢最旧保最新；连接与发送失败仅反映到链路状态，
    不阻塞串口 sender，也不在日志中输出负载或 PoP。"""

    def __init__(self, address, adapter=""):
        self.address = address
        # 配置的固定地址不自动改写；自动发现的地址连接失败时清除并重新扫描
        # （设备重启后广播地址可能变化）
        self._static_addr = bool(address)
        self.adapter = adapter or ("winrt" if os.name == "nt" else "hci0")
        self._q = queue.Queue(maxsize=4)
        self._stop = threading.Event()
        self._link = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def is_connected(self):
        return self._link.is_set()

    def send(self, payload, line):
        try:
            self._q.put_nowait(line)
        except queue.Full:
            try: self._q.get_nowait()          # 丢最旧，保最新
            except queue.Empty: pass
            self._q.put_nowait(line)

    def close(self):
        self._stop.set()
        self._thread.join(timeout=5)

    async def _discover_address(self):
        """未保存设备地址时自动发现（复用 _scan_devices_async 的扫描结果）：
        优先 2.1 固件唯一广播名（FNFO_ 前缀，最可靠），匹配不到再取服务 UUID
        兜底设备（兼容仍运行 2.0 固件的设备）；同优先级取 RSSI 最强者。"""
        devices = await _scan_devices_async(self.adapter)
        for d in devices:
            if d["name"].upper().startswith("FNFO_"):
                return d["address"]
        return devices[0]["address"] if devices else ""

    def _run(self):
        async def _main():
            while not self._stop.is_set():
                tp = None
                try:
                    if not self.address:
                        self.address = await self._discover_address()
                    if not self.address:
                        await asyncio.sleep(3)
                        continue
                    tp = transport.Transport_BLE(
                        service_uuid=SERVICE_UUID,
                        nu_lookup={"prov-session": "ff51",
                                   "proto-ver": "ff53", PUSH_ENDPOINT: "ff54"})
                    await asyncio.wait_for(
                        tp.connect(devname=self.address, iface=self.adapter), timeout=18)
                    sec = security.Security1(FNFO_POP, False)
                    if not await asyncio.wait_for(esp_prov_cli.establish_session(tp, sec), timeout=15):
                        raise RuntimeError("BLE Security 1 session failed")
                    self._link.set()
                    print("[ble-push] session established", flush=True)
                    while not self._stop.is_set():
                        try:
                            item = self._q.get(timeout=0.5)
                        except queue.Empty:
                            continue
                        request = prov.custom_data_request(sec, item.decode("latin-1"))
                        response = await asyncio.wait_for(tp.send_data(PUSH_ENDPOINT, request), timeout=8)
                        reply = json.loads(sec.decrypt_data(str_to_bytes(response)).decode("utf-8"))
                        if reply.get("ok") is not True:
                            raise RuntimeError("BLE push endpoint rejected payload")
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    # 失败原因打印到 bridge.log / fnfo-pc.log（不含负载与 PoP），便于排障
                    print(f"[ble-push] cycle failed: {type(exc).__name__}: {exc}", flush=True)
                    if not self._static_addr and self.address:
                        self.address = ""      # 自动发现的地址连不上：下轮重新扫描
                finally:
                    self._link.clear()
                    if tp is not None:
                        try:
                            await tp.disconnect()
                        except Exception:
                            pass
                await asyncio.sleep(2)         # 重连间隔
        asyncio.run(_main())


def _rfkill_blocked():
    for state_file in glob.glob("/sys/class/bluetooth/hci*/rfkill*/state"):
        try:
            if open(state_file).read().strip() == "0":
                return True
        except OSError:
            continue
    return False


async def _list_adapters():
    """通过 D-Bus ObjectManager 读取 org.bluez.Adapter1 列表（名称/地址/电源）。
    必须显式 bus_type=SYSTEM：dbus_fast 的 MessageBus 默认是 SESSION 总线，
    应用环境若带 DBUS_SESSION_BUS_ADDRESS 会落到 user 总线（org.bluez 只在 system 总线）。"""
    from dbus_fast import BusType
    from dbus_fast.aio import MessageBus
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    try:
        introspection = await bus.introspect("org.bluez", "/")
        obj = bus.get_proxy_object("org.bluez", "/", introspection)
        om = obj.get_interface("org.freedesktop.DBus.ObjectManager")
        objects = await om.call_get_managed_objects()
    finally:
        bus.disconnect()
    adapters = []
    for path, ifaces in objects.items():
        if "org.bluez.Adapter1" in ifaces:
            props = ifaces["org.bluez.Adapter1"]

            def _val(key, default=""):
                v = props.get(key)
                return v.value if isinstance(v, Variant) else (default if v is None else v)

            adapters.append({
                "name": path.rsplit("/", 1)[-1],
                "address": str(_val("Address")),
                "powered": bool(_val("Powered", False)),
            })
    return sorted(adapters, key=lambda a: a["name"])


def preflight():
    """BlueZ 环境预检（按固定顺序映射首个错误；失败只影响 BLE，不抛异常）。
    全程走 D-Bus（dbus-fast），不依赖 busctl/bluetoothctl CLI——部分系统
    （如 fnOS）内置 BlueZ 守护进程但不提供命令行工具，按工具存在与否判断会误杀。"""
    info = {"available": False, "adapters": [], "error": ""}
    if not BLE_DEPS_OK:
        info["error"] = ERROR_TEXT["dependency"] + (f"（{BLE_DEPS_ERROR}）" if BLE_DEPS_ERROR else "")
        return info
    if os.name == "nt":
        # Windows（PC 版）：BLE 走 WinRT/bleak，没有 BlueZ/D-Bus 概念——依赖可用即可
        info["available"] = True
        info["adapters"] = [{"name": "winrt", "address": "local", "powered": True}]
        return info
    try:
        # 服务在位、适配器枚举、电源状态一次 D-Bus 调用全部拿到
        info["adapters"] = asyncio.run(_list_adapters())
    except PermissionError:
        info["error"] = ERROR_TEXT["permission"]
        return info
    except Exception as exc:
        dbus_name = getattr(exc, "name", "") or ""
        if "AccessDenied" in dbus_name:
            info["error"] = ERROR_TEXT["permission"]
        else:
            # ServiceUnknown / 连不上 system bus 等：BlueZ 未在运行
            info["error"] = ERROR_TEXT["service"]
        return info
    if not info["adapters"]:
        info["error"] = ERROR_TEXT["adapter"]
        return info
    if not any(a.get("powered") for a in info["adapters"]):
        # Powered=False 时用 sysfs rfkill state 区分「已关闭」与「被 rfkill 阻止」
        info["error"] = ERROR_TEXT["rfkill"] if _rfkill_blocked() else ERROR_TEXT["power"]
        return info
    info["available"] = True
    return info
