#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BLE 数据推送 worker（Fnfo 2.1）

BlueZ/WinRT + Bleak + 乐鑫 protocomm（esp_prov Security 1）实现 ESP32-C3
蓝牙加密推送（第 2 数据通道）。Fnfo 2.1.0 起 BLE 只用于数据传输，
不再承担 Wi-Fi 配网。模块职责：

  - BlePushSender()     常驻推送线程：断线自动重连、队列丢旧保新、非阻塞 send()
  - scan_devices()      同步扫描周边 Fnfo 设备（状态页「蓝牙设备」下拉列表用）
  - preflight()         蓝牙硬件/服务/适配器/电源/权限分层预检（状态页展示）

BLE 传输、Security 1 加密与 protobuf 编解码全部复用 app/esp_prov/ 中的
乐鑫官方客户端代码（来源与裁剪说明见 app/esp_prov/README.md）。
"""

import asyncio
import glob
import json
import os
import queue
import shutil
import subprocess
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

# 与 esp32_screen/esp32c3_mini_0.96tft 固件（fnfo20）FNFO_SERVICE_UUID_TEXT 一致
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
    不阻塞串口 sender，也不在日志中输出负载或 PoP。
    2.2.5 起不再自动发现：address 为空时保持待机（不扫描不连接），
    待状态页扫描选定设备后由 bridge 重建线程。"""

    def __init__(self, address, adapter=""):
        self.address = address
        self.adapter = adapter or ("winrt" if os.name == "nt" else "hci0")
        self._q = queue.Queue(maxsize=4)
        # 背光等控制命令走独立队列，优先于遥测发送且不被遥测「丢旧保新」挤掉
        self._bl_q = queue.Queue(maxsize=4)
        self._gen = 0                     # Security 1 会话代次：每次重连 +1，供背光状态补同步
        self._stop = threading.Event()
        self._link = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def is_connected(self):
        return self._link.is_set()

    def generation(self):
        return self._gen

    def send(self, payload, line):
        try:
            self._q.put_nowait(line)
        except queue.Full:
            try: self._q.get_nowait()          # 丢最旧，保最新
            except queue.Empty: pass
            self._q.put_nowait(line)

    def set_backlight(self, on, level=100, timeout=8.0):
        """通过 BLE fnfo-push 端点下发背光开关/亮度并等待固件确认。返回应答 dict，失败抛异常。
        由推送主循环调用，内部排队串行发送，不与 1Hz 遥测并发写 GATT。"""
        if not self.is_connected():
            raise RuntimeError("蓝牙未连接")
        lvl = max(0, min(100, int(level)))
        line = (json.dumps({"cmd": "backlight", "on": bool(on), "level": lvl},
                           separators=(",", ":")) + "\n").encode("ascii")
        item = {"line": line, "done": threading.Event(), "reply": None, "error": "", "cancelled": False}
        try:
            self._bl_q.put_nowait(item)
        except queue.Full:
            raise RuntimeError("上一项蓝牙背光命令仍在发送，请稍候再试")
        if not item["done"].wait(timeout):
            item["cancelled"] = True
            raise TimeoutError("蓝牙背光命令应答超时")
        if item["error"]:
            raise RuntimeError(item["error"])
        return item["reply"]

    def _fail_pending_backlight(self, message):
        while True:
            try:
                item = self._bl_q.get_nowait()
            except queue.Empty:
                return
            if not item["done"].is_set():
                item["error"] = message
                item["done"].set()

    def close(self):
        self._stop.set()
        self._thread.join(timeout=5)
        self._fail_pending_backlight("蓝牙通道已关闭")

    def _run(self):
        async def _main():
            while not self._stop.is_set():
                tp = None
                try:
                    if not self.address:
                        # 2.2.5 起不自动发现：未选定设备时保持待机，
                        # 状态页扫描选定后由 bridge 重建线程并传入地址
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
                    self._gen += 1
                    self._link.set()
                    print("[ble-push] session established", flush=True)
                    while not self._stop.is_set():
                        is_bl = True
                        try:
                            item = self._bl_q.get_nowait()
                        except queue.Empty:
                            is_bl = False
                            try:
                                item = self._q.get(timeout=0.2)
                            except queue.Empty:
                                continue
                        if is_bl and item["cancelled"]:
                            continue
                        raw = item["line"] if is_bl else item
                        try:
                            request = prov.custom_data_request(sec, raw.decode("latin-1"))
                            response = await asyncio.wait_for(tp.send_data(PUSH_ENDPOINT, request), timeout=8)
                            reply = json.loads(sec.decrypt_data(str_to_bytes(response)).decode("utf-8"))
                        except Exception as exc:
                            if is_bl:
                                item["error"] = f"{type(exc).__name__}: {exc}"
                                item["done"].set()
                            raise
                        if is_bl:
                            # 2.3.18+ 固件在 fnfo-push 收到 backlight 时直接应答 backlight/level/bl_pin；
                            # 旧固件只回 {"ok":true} 且不会执行 BLE 背光，明确报错避免误判成功。
                            if reply.get("ok") is True and isinstance(reply.get("backlight"), bool):
                                item["reply"] = reply
                            else:
                                item["error"] = "当前固件不支持蓝牙背光控制（请升级固件至 2.3.18+）"
                            item["done"].set()
                            continue
                        if reply.get("ok") is not True:
                            raise RuntimeError("BLE push endpoint rejected payload")
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    # 失败原因打印到 bridge.log / fnfo-pc.log（不含负载与 PoP），便于排障
                    print(f"[ble-push] cycle failed: {type(exc).__name__}: {exc}", flush=True)
                finally:
                    self._link.clear()
                    self._fail_pending_backlight("蓝牙连接中断，背光命令未送达")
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


# D-Bus 预检硬超时（秒）：防止部分机器上 bluetoothd 激活卡死或总线繁忙拖垮状态页。
# 旧代码未设超时，向未运行的 org.bluez 发 introspect 会触发 D-Bus 自动激活 bluetooth.service，
# 在无蓝牙硬件机器上每次都卡满 D-Bus 守护进程 25 秒激活超时。
_DBUS_CONNECT_TIMEOUT = 3.0
_DBUS_AUTH_TIMEOUT = 2.0
_DBUS_CALL_TIMEOUT = 3.0


class _BlueZServiceNotRunning(Exception):
    """org.bluez 当前在系统总线上无属主（未运行，未触发自动激活）。"""


async def _name_has_owner(bus, bus_name):
    """只查询 D-Bus 守护进程（org.freedesktop.DBus），不向目标服务发消息，绝不触发自动激活。"""
    from dbus_fast import MessageType
    from dbus_fast.message import Message
    reply = await asyncio.wait_for(
        bus.call(Message(
            destination="org.freedesktop.DBus",
            path="/org/freedesktop/DBus",
            interface="org.freedesktop.DBus",
            member="NameHasOwner",
            signature="s",
            body=[bus_name],
        )),
        timeout=_DBUS_CALL_TIMEOUT,
    )
    if reply.message_type == MessageType.ERROR or not reply.body:
        return False
    return bool(reply.body[0])


async def _list_adapters():
    """通过 D-Bus ObjectManager 读取 org.bluez.Adapter1 列表（名称/地址/电源）。
    必须显式 bus_type=SYSTEM：dbus_fast 的 MessageBus 默认是 SESSION 总线，
    应用环境若带 DBUS_SESSION_BUS_ADDRESS 会落到 user 总线（org.bluez 只在 system 总线）。
    先用 NameHasOwner 确认 BlueZ 已在线再 introspect，避免触发服务激活；全程带超时。"""
    from dbus_fast import BusType
    from dbus_fast.aio import MessageBus
    bus = None
    try:
        bus = await asyncio.wait_for(
            MessageBus(bus_type=BusType.SYSTEM, auth_timeout=_DBUS_AUTH_TIMEOUT).connect(),
            timeout=_DBUS_CONNECT_TIMEOUT,
        )
        if not await _name_has_owner(bus, "org.bluez"):
            raise _BlueZServiceNotRunning()
        introspection = await asyncio.wait_for(
            bus.introspect("org.bluez", "/", timeout=_DBUS_CALL_TIMEOUT),
            timeout=_DBUS_CALL_TIMEOUT + 1.0,
        )
        obj = bus.get_proxy_object("org.bluez", "/", introspection)
        om = obj.get_interface("org.freedesktop.DBus.ObjectManager")
        objects = await asyncio.wait_for(om.call_get_managed_objects(), timeout=_DBUS_CALL_TIMEOUT)
    finally:
        if bus is not None:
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


def _sysfs_hcis():
    """内核已识别的蓝牙适配器（/sys/class/bluetooth/hci*）：驱动已绑定且硬件在位才有节点。"""
    try:
        return sorted(p for p in os.listdir("/sys/class/bluetooth") if p.startswith("hci"))
    except OSError:
        return []


def _usb_bt_devices():
    """USB 总线上的蓝牙接口（bInterfaceClass=e0 + SubClass=01 + Protocol=01，蓝牙标准
    USB 接口类，不按 VID/PID 白名单，sysfs 值为无 0x 前缀的小写 hex）。
    返回去重后的 ["VID:PID", ...]。"""
    found = set()
    base = "/sys/bus/usb/devices"
    try:
        entries = os.listdir(base)
    except OSError:
        return []
    for name in entries:
        if ":" not in name:            # 只看接口节点（形如 3-5:1.0）
            continue
        iface = os.path.join(base, name)

        def _read(field, _iface=iface):
            try:
                with open(os.path.join(_iface, field)) as f:
                    return f.read().strip().lower()
            except OSError:
                return ""

        if (_read("bInterfaceClass"), _read("bInterfaceSubClass"),
                _read("bInterfaceProtocol")) != ("e0", "01", "01"):
            continue
        dev = os.path.join(base, name.split(":", 1)[0])
        try:
            with open(os.path.join(dev, "idVendor")) as f:
                vid = f.read().strip()
            with open(os.path.join(dev, "idProduct")) as f:
                pid = f.read().strip()
        except OSError:
            continue
        found.add(f"{vid}:{pid}")
    return sorted(found)


def _pci_bt_devices():
    """PCI 总线上的蓝牙控制器（PCI class 0x0d1110）。返回 PCI 地址列表。"""
    found = []
    base = "/sys/bus/pci/devices"
    try:
        entries = os.listdir(base)
    except OSError:
        return found
    for name in entries:
        try:
            with open(os.path.join(base, name, "class")) as f:
                cls = f.read().strip().lower()
        except OSError:
            continue
        if cls == "0x0d1110":
            found.append(name)
    return found


def _linux_hardware():
    """sysfs 层蓝牙硬件判定（不依赖服务与 CLI）：
    - 内核有 hci 节点 = 硬件与驱动就绪（present）
    - USB/PCI 见蓝牙设备但无 hci = 有硬件、驱动未加载或固件加载失败（driver_missing）
    - 都没有 = 无硬件或在 BIOS 关闭（none）"""
    hcis = _sysfs_hcis()
    usb = _usb_bt_devices()
    pci = _pci_bt_devices()
    verdict = "present" if hcis else ("driver_missing" if (usb or pci) else "none")
    return {"verdict": verdict, "hci": hcis, "usb": usb, "pci": pci}


# WinRT Windows.Devices.Radios 官方枚举值：
# RadioKind.Bluetooth=3；RadioState: Unknown=0 / On=1 / Off=2 / Disabled=3（无 Uninitialized）。
# 历史版本误写为 On=2 / Off=3 / Disabled=4，导致蓝牙开启（state=1）显示「状态未知」且
# powered=False，而关闭蓝牙（state=2）反而显示「已开启」。用整数常量比对，避免各 pywinrt
# 版本枚举成员命名（On / ON）差异。
_RADIO_STATE_ON = 1
_RADIO_STATE_OFF = 2
_RADIO_STATE_DISABLED = 3
_RADIO_STATE_NOTE = {0: "状态未知", 1: "已开启", 2: "已关闭", 3: "已禁用"}


def _format_bt_address(value):
    """BluetoothAdapter.bluetooth_address（uint64）转为 XX:XX:XX:XX:XX:XX。"""
    n = int(value or 0)
    if not n:
        return ""
    return ":".join(f"{(n >> (8 * i)) & 0xFF:02X}" for i in reversed(range(6)))


def _win_bt_adapter_details(device_id=""):
    """SetupAPI 枚举 Bluetooth 设备类（GUID_DEVCLASS_BLUETOOTH），按 device_id 对应的
    PnP InstanceId 匹配默认蓝牙适配器的硬件友好名称（如“英特尔(R) 无线 Bluetooth(R)”）。
    仅读取系统信息，失败返回空 dict，不影响预检主流程。"""
    if os.name != "nt":
        return {}
    try:
        import ctypes
        import ctypes.wintypes as w

        class _GUID(ctypes.Structure):
            _fields_ = [("Data1", w.DWORD), ("Data2", w.WORD), ("Data3", w.WORD),
                        ("Data4", ctypes.c_ubyte * 8)]

        class _SP_DEVINFO_DATA(ctypes.Structure):
            _fields_ = [("cbSize", w.DWORD), ("ClassGuid", _GUID),
                        ("DevInst", w.DWORD), ("Reserved", ctypes.c_size_t)]

        did = (device_id or "").split("#{", 1)[0]
        if did.upper().startswith("\\\\?\\"):
            did = did[4:]
        target = did.replace("#", "\\").upper()

        ole32 = ctypes.windll.ole32
        setupapi = ctypes.windll.setupapi
        setupapi.SetupDiGetClassDevsW.restype = w.HANDLE
        setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(_GUID), w.LPCWSTR, w.HWND, w.DWORD]
        setupapi.SetupDiEnumDeviceInfo.restype = w.BOOL
        setupapi.SetupDiEnumDeviceInfo.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(_SP_DEVINFO_DATA)]
        setupapi.SetupDiGetDeviceInstanceIdW.restype = w.BOOL
        setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
            w.HANDLE, ctypes.POINTER(_SP_DEVINFO_DATA), w.LPWSTR, w.DWORD, ctypes.POINTER(w.DWORD)]
        setupapi.SetupDiGetDeviceRegistryPropertyW.restype = w.BOOL
        setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
            w.HANDLE, ctypes.POINTER(_SP_DEVINFO_DATA), w.DWORD, ctypes.POINTER(w.DWORD),
            ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
        setupapi.SetupDiDestroyDeviceInfoList.restype = w.BOOL
        setupapi.SetupDiDestroyDeviceInfoList.argtypes = [w.HANDLE]

        cls = _GUID()
        ole32.CLSIDFromString(ctypes.c_wchar_p("{E0CBF06C-CD8B-4647-BB8A-263B43F0F974}"),
                              ctypes.byref(cls))
        hd = setupapi.SetupDiGetClassDevsW(ctypes.byref(cls), None, None, 0x02)  # DIGCF_PRESENT
        invalid = ctypes.c_void_p(-1).value
        if not hd or hd == invalid:
            return {}
        best_name, best_len = "", -1
        try:
            idx = 0
            while True:
                di = _SP_DEVINFO_DATA()
                di.cbSize = ctypes.sizeof(_SP_DEVINFO_DATA)
                if not setupapi.SetupDiEnumDeviceInfo(hd, idx, ctypes.byref(di)):
                    break
                idx += 1
                ibuf = ctypes.create_unicode_buffer(512)
                if not setupapi.SetupDiGetDeviceInstanceIdW(hd, ctypes.byref(di), ibuf, 512, None):
                    continue
                inst = ibuf.value.upper()
                # 排除 BTH/BTHLE/BTHLEDEVICE 子设备，只匹配物理适配器 USB/PCI 节点
                if not (inst.startswith("USB\\") or inst.startswith("PCI\\")):
                    continue
                if target and inst != target and not target.startswith(inst + "\\"):
                    continue
                name = ""
                for prop_id in (0x0C, 0x00):    # SPDRP_FRIENDLYNAME, SPDRP_DEVICEDESC
                    buf = ctypes.create_unicode_buffer(256)
                    need = w.DWORD()
                    rtype = w.DWORD()
                    ok = setupapi.SetupDiGetDeviceRegistryPropertyW(
                        hd, ctypes.byref(di), prop_id, ctypes.byref(rtype), buf, 512, ctypes.byref(need))
                    if ok and rtype.value == 1 and buf.value:   # REG_SZ
                        name = buf.value
                        break
                if name and len(inst) > best_len:
                    best_name, best_len = name, len(inst)
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(hd)
        return {"name": best_name} if best_name else {}
    except Exception:
        return {}


async def _winrt_radios_async():
    """WinRT 枚举本机蓝牙无线电（Windows.Devices.Radios），并用 BluetoothAdapter 补充
    真实 MAC 与硬件友好名称。RadioState：Unknown=0 / On=1 / Off=2 / Disabled=3；
    Unknown 不当作已关闭处理（powered 记 False、note 记「状态未知」），由扫描阶段实测。"""
    from winrt.windows.devices.radios import Radio
    radios = []
    for r in await Radio.get_radios_async():
        if int(r.kind) != 3:            # RadioKind.Bluetooth=3（WiFi=1 / MobileBroadband=2）
            continue
        state = int(r.state)
        radios.append({
            "name": r.name or "蓝牙无线电",
            "address": "本机",
            "powered": state == _RADIO_STATE_ON,
            "note": _RADIO_STATE_NOTE.get(state, "状态未知"),
            "state": state,
        })
    try:
        from winrt.windows.devices.bluetooth import BluetoothAdapter
        ba = await BluetoothAdapter.get_default_async()
        if ba is not None:
            mac = _format_bt_address(getattr(ba, "bluetooth_address", 0))
            details = _win_bt_adapter_details(getattr(ba, "device_id", "") or "")
            hw_name = details.get("name") or ""
            for item in radios:
                if mac:
                    item["address"] = mac
                if hw_name:
                    item["name"] = hw_name
    except Exception:
        pass                            # 增强信息失败时保留 Radio 原始字段
    return radios


def _winrt_radios():
    """_winrt_radios_async 同步封装；winrt-Windows.Devices.Radios 缺失（旧打包）或
    API 异常时返回 None，调用方降级为仅依赖检查。"""
    try:
        return asyncio.run(_winrt_radios_async())
    except Exception:
        return None


def preflight():
    """蓝牙环境预检（失败只影响 BLE，不抛异常），分层给出可操作结论：
    内核硬件 → BlueZ 服务 → 适配器注册 → 电源/rfkill，错误文案直接说明
    「无硬件 / 有硬件缺驱动 / 硬件正常但服务未运行」，用户无需 SSH 即可定性。
    可自动修复的状态附带 fix 动作计划（白名单命令，见 _plan_fix）。
    全程走 D-Bus（dbus-fast）与 sysfs，不依赖 bluetoothctl/busctl CLI——部分系统
    （如 fnOS）不提供命令行工具，按工具存在与否判断会误杀。"""
    info = _preflight_impl()
    fix = _plan_fix(info)
    if fix:
        info["fix"] = fix
    return info


def _preflight_impl():
    info = {"available": False, "adapters": [], "error": "", "hardware": "unknown"}
    if not BLE_DEPS_OK:
        info["error"] = ERROR_TEXT["dependency"] + (f"（{BLE_DEPS_ERROR}）" if BLE_DEPS_ERROR else "")
        return info
    if os.name == "nt":
        # Windows（PC 版）：BLE 走 WinRT/bleak。有 winrt-Windows.Devices.Radios 时枚举真实
        # 无线电给出硬件判定；缺失（旧打包）降级为仅依赖检查，如实标注「硬件未验证」
        radios = _winrt_radios()
        if radios is None:
            info["available"] = True
            info["adapters"] = [{"name": "winrt", "address": "本机", "powered": True,
                                 "note": "硬件未验证（打包缺少 winrt-Windows.Devices.Radios）"}]
            return info
        if not radios:
            info["hardware"] = "none"
            info["error"] = "未检测到蓝牙硬件：本机无蓝牙无线电（或已在 BIOS / 设备管理器中禁用）"
            return info
        info["hardware"] = "present"
        info["adapters"] = radios
        if all(r["state"] in (_RADIO_STATE_OFF, _RADIO_STATE_DISABLED) for r in radios):
            # Off(2) / Disabled(3) 才算确认被关；Unknown(0) 状态未知，交给扫描阶段实测
            info["error"] = "蓝牙硬件存在但已关闭/被禁用：请在 Windows 设置中打开蓝牙（或在设备管理器中启用）"
            return info
        info["available"] = True
        return info
    hw = _linux_hardware()
    info["hardware"] = hw["verdict"]
    hw_bus = "、".join(hw["usb"] + hw["pci"])
    hw_hints = {
        "present": f"内核已识别蓝牙适配器（{'、'.join(hw['hci'])}），硬件与驱动正常",
        "driver_missing": f"检测到蓝牙硬件（{hw_bus}）但内核驱动未加载或固件加载失败（无 hci 适配器），可查 dmesg 蓝牙日志",
        "none": "未检测到蓝牙硬件（无内置蓝牙模块或 USB 适配器，或已在 BIOS 关闭）",
    }[hw["verdict"]]
    if hw["verdict"] == "none":
        # sysfs 已确认无任何蓝牙硬件（无 hci / 无 USB 蓝牙接口 / 无 PCI 蓝牙控制器）：
        # 无需也不应访问 D-Bus 上的 org.bluez（会触发无硬件机器上的服务激活 25s 超时）。
        info["error"] = f"{ERROR_TEXT['service']}：{hw_hints}"
        return info
    try:
        # 服务在位、适配器枚举、电源状态一次 D-Bus 调用全部拿到（全程带超时）
        info["adapters"] = asyncio.run(_list_adapters())
    except _BlueZServiceNotRunning:
        info["error"] = f"{ERROR_TEXT['service']}：{hw_hints}"
        return info
    except PermissionError:
        info["error"] = ERROR_TEXT["permission"]
        return info
    except Exception as exc:
        dbus_name = getattr(exc, "name", "") or ""
        if "AccessDenied" in dbus_name:
            info["error"] = ERROR_TEXT["permission"]
            return info
        # ServiceUnknown / 连不上 system bus 等：BlueZ 未在运行——附硬件判定给下一步指引
        if hw["verdict"] == "present":
            info["error"] = f"{ERROR_TEXT['service']}：{hw_hints}——启动 BlueZ 服务即可（未安装时先 apt install bluez）"
        else:
            info["error"] = f"{ERROR_TEXT['service']}：{hw_hints}"
        return info
    if not info["adapters"]:
        if hw["verdict"] == "present":
            # BlueZ 在跑、内核也有 hci 却未注册：少见（适配器后插入/固件崩溃等）
            info["error"] = f"{ERROR_TEXT['adapter']}：{hw_hints}，但 BlueZ 未注册——尝试重启蓝牙服务"
        else:
            info["error"] = f"{ERROR_TEXT['adapter']}：{hw_hints}"
        return info
    if not any(a.get("powered") for a in info["adapters"]):
        # Powered=False 时用 sysfs rfkill state 区分「已关闭」与「被 rfkill 阻止」（硬件在位已明确）
        info["error"] = ERROR_TEXT["rfkill"] if _rfkill_blocked() else ERROR_TEXT["power"]
        return info
    info["available"] = True
    return info


_BLUETOOTHD_PATHS = ("/usr/libexec/bluetooth/bluetoothd",   # 新 Debian / 上游 make install
                     "/usr/sbin/bluetoothd",                # 旧 Debian / 其他发行版
                     "/usr/lib/bluetooth/bluetoothd")


def _bluetoothd_exists():
    """bluetoothd（bluez 包）是否已安装：fnOS 无 CLI，按二进制路径判断。"""
    if any(os.path.isfile(p) for p in _BLUETOOTHD_PATHS):
        return True
    return shutil.which("bluetoothd") is not None


_FIX_CMD_TIMEOUT = {"apt-get": 240, "systemctl": 30, "rfkill": 15, "modprobe": 15}


def _plan_fix(info):
    """按预检结果给出可自动执行的修复计划（应用以 root 运行；命令白名单 argv，不经 shell）：
    - 硬件正常但 BlueZ 未运行：未安装先 apt-get 装 bluez，再 systemctl enable --now（一键安装或启动）
    - rfkill 阻止：rfkill unblock bluetooth
    - 适配器已关闭（BlueZ 在跑）：D-Bus 置 Powered=true
    - 有硬件缺驱动：modprobe btusb（无效时按预检提示查 dmesg）
    无硬件 / 依赖缺失 / Windows（GUI 内操作）没有自动修复，返回 None。"""
    if os.name == "nt" or not BLE_DEPS_OK or info.get("available"):
        return None
    err = info.get("error", "")
    hw = info.get("hardware")
    if "BlueZ 服务未运行" in err:
        if hw != "present":
            return None                     # 无硬件/缺驱动时装服务无意义
        actions = []
        if not _bluetoothd_exists():
            actions.append(["apt-get", "install", "-y", "--no-install-recommends", "bluez"])
        actions.append(["systemctl", "enable", "--now", "bluetooth"])
        return {"label": "安装/启动蓝牙服务（bluez）", "actions": actions, "power_on": False}
    if "被 rfkill 阻止" in err:
        return {"label": "解除 rfkill 阻断",
                "actions": [["rfkill", "unblock", "bluetooth"]], "power_on": False}
    if err == ERROR_TEXT["power"]:
        return {"label": "打开蓝牙适配器电源", "actions": [], "power_on": True}
    if hw == "driver_missing":
        return {"label": "加载蓝牙驱动模块（btusb）",
                "actions": [["modprobe", "btusb"]], "power_on": False}
    return None


def run_fix(plan):
    """执行 _plan_fix 生成的修复计划，返回 (是否全部成功, 日志文本)。
    动作与输出由调用方（bridge）写入 bridge.log；命令为白名单 argv，不含用户输入。"""
    out = []
    ok = True
    env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
    for cmd in plan.get("actions", []):
        timeout = _FIX_CMD_TIMEOUT.get(cmd[0], 30)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
            out.append(f"$ {' '.join(cmd)} → 退出码 {r.returncode}")
            tail = (r.stderr or r.stdout or "").strip()
            if r.returncode != 0:
                ok = False
                if tail:
                    out.append("  " + tail[-400:].replace("\n", "\n  "))
        except Exception as exc:            # FileNotFoundError / TimeoutExpired 等
            ok = False
            out.append(f"$ {' '.join(cmd)} → 失败：{type(exc).__name__}: {exc}")
    if plan.get("power_on"):
        try:
            n = _power_on_adapters()
            out.append(f"D-Bus 适配器上电：已置 Powered=true {n} 个")
        except Exception as exc:
            ok = False
            out.append(f"D-Bus 适配器上电失败：{type(exc).__name__}: {exc}")
    return ok, ("\n".join(out) or "无动作")


async def _power_on_adapters_async():
    """D-Bus 把 Powered=false 的蓝牙适配器上电（BlueZ 在跑时；无需 bluetoothctl CLI）。"""
    from dbus_fast import BusType, Variant
    from dbus_fast.aio import MessageBus
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    switched = 0
    try:
        root_intro = await bus.introspect("org.bluez", "/")
        obj = bus.get_proxy_object("org.bluez", "/", root_intro)
        om = obj.get_interface("org.freedesktop.DBus.ObjectManager")
        objects = await om.call_get_managed_objects()
        for path, ifaces in objects.items():
            if "org.bluez.Adapter1" not in ifaces:
                continue
            powered = ifaces["org.bluez.Adapter1"].get("Powered")
            if isinstance(powered, Variant) and not powered.value:
                intro = await bus.introspect("org.bluez", path)
                aobj = bus.get_proxy_object("org.bluez", path, intro)
                props = aobj.get_interface("org.freedesktop.DBus.Properties")
                await props.call_set("org.bluez.Adapter1", "Powered", Variant("b", True))
                switched += 1
    finally:
        bus.disconnect()
    return switched


def _power_on_adapters():
    return asyncio.run(_power_on_adapters_async())
