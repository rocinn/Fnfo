#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESP32 OLED 状态屏桥接（fnOS fpk 应用版，Fnfo 2.1）

与仓库根目录的 fnos_bridge.py 功能一致：
  - CPU / 内存 / 温度 / 运行时间 / 网速 全部直读 /proc、/sys，不依赖 fnOS API
  - 每 1 秒推送一次 JSON 状态，ESP32 收到后刷新屏幕
  - 设备不存在 / 中途断开时自动等待重试，进程永不退出

2.1 数据通道（无 Wi-Fi；串口与蓝牙可同时启用，主循环在安全点应用开关）：
  - serial：USB 串口（默认，始终可用，连接与推送开关解耦）
  - ble：app/ble_worker.py，BlueZ/WinRT + Bleak + 乐鑫 protocomm Security 1
    加密推送（fnfo-push 端点）；BLE 只用于数据传输，不承担 Wi-Fi 配网

与 fnos_bridge.py 的差异：
  - 串口用标准库 termios 实现（fpk 内无需 pip 安装 pyserial）
  - SERIAL_DEV / SERIAL_PUSH / BLE_PUSH / BLE_* / UI_TYPE / THEME 由 cmd/main
    从应用配置（bridge.conf）注入；可在状态页切换，切换后回写 bridge.conf，重启后保留
  - 日志直接打印到 stdout，由 cmd/main 重定向到 var/bridge.log
  - 内嵌一个状态页 HTTP 服务（默认 8964 端口）：桌面图标点开即可看到
    推送状态、串口/蓝牙通道卡片和日志尾部

推送 JSON 中的 uiType 字段决定 ESP32 的数据显示界面：
default 经典三段式 / card 分区卡片式 / bars 进度条卡片（温度 + 网速）/
dash 深色仪表盘（设备名 + 时钟 + 双进度条 + 网速/IP，无「在线」字样）/
eva E 型号唯一参考数据屏（紫顶栏 fnOS/时钟 + 翠绿/暖橙 12 段条 + 底部 IP，需固件 2.3.9+）/
d1 D1 内嵌小电视蓝青复古电视 OSD 屏（内嵌细框 + 大 IP + OSD 仪表 + 温度网速，需固件 2.3.10+）/
d2 D2 外伸小电视品牌粉信号电平台（双 25 段细颗粒竖直电平柱 + 6x10 标签 + 同色大百分比 + 粉色页签 IP 卡，需固件 2.3.10+，细颗粒与标签自 2.3.13 起）/
tiga F 光之色带平直光条屏（红 CPU / 蓝紫 MEM 19 段拉直光带由中心向两侧展开，屏幕内无蓝点 + 大 IP + 温度网速条，需固件 2.3.15+）；
固件收到缺失或非法值时回退为 card；旧版 fnfo20/robot_card 收到 eva / d1 / d2 / tiga 回退 card，
更旧固件直接忽略 uiType / colors 字段。
"""

import base64
import glob
import json
import os
import re
import shlex
import socket
import struct
import sys
import threading
import time
import urllib.parse
import zlib
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    import termios                # Linux/fnOS：串口配置（NAS 主路径）
except ImportError:               # Windows：termios 不存在，串口走 pyserial
    termios = None

_PYSERIAL = None                  # Windows 下的 pyserial 模块（安装后启用串口推送）
if os.name == "nt":
    try:
        import serial as _PYSERIAL
        from serial.tools import list_ports as _serial_list_ports
    except ImportError:
        _PYSERIAL = None

# 运行目录与离线依赖：vendor 内是解包后的 wheel（含 Rust/C 原生扩展，不能当 zip 导入）
APP_DIR = os.path.dirname(os.path.abspath(__file__))
VENDOR_DIR = os.path.join(APP_DIR, "vendor")
# vendor 内含 Linux 原生扩展；Windows 源码运行与 EXE 都使用本机/打包的 WinRT 依赖。
if os.name != "nt" and os.path.isdir(VENDOR_DIR) and VENDOR_DIR not in sys.path:
    sys.path.insert(0, VENDOR_DIR)
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

try:
    import tft_sim
except Exception:
    tft_sim = None

UI_TYPES = ("default", "card", "bars", "dash", "eva", "d1", "d2", "tiga", "r1", "r2", "r3")

# ---- 数据界面 DIY 配色（2.4.0）：默认表与固件 UI_COLOR_KEYS / tftSim.ts UI_COLOR_DEFAULTS 同构 ----
UI_COLOR_DEFAULTS = {
    "default": {"bg": "#0C0C0C", "text": "#FFFFFF", "line": "#949494"},
    "card": {"head": "#1C54BB", "foot": "#2E2E2E", "text": "#FFFFFF", "mid": "#FFFFFF",
             "div": "#D8D8D8", "label": "#66686C", "cpu": "#1C9854", "mem": "#E6781E"},
    "bars": {"head": "#1C54BB", "foot": "#2E2E2E", "text": "#FFFFFF", "mid": "#FFFFFF",
             "track": "#DEDEDE", "label": "#66686C", "cpu": "#1C9854", "membar": "#0F6CBD",
             "temp": "#303030", "net": "#66686C"},
    "dash": {"bg": "#000000", "accent": "#4F8CFF", "value": "#4F8CFF", "label": "#9EA0A4",
             "net": "#9EA0A4", "time": "#8C8E94", "name": "#FAFAFA", "track": "#2C2E32"},
    "eva": {"bg": "#1B1028", "panel": "#2D1A44", "purple": "#9359E2", "lime": "#18C96B",
            "orange": "#F59216", "text": "#FFFFFF", "dim": "#422863"},
    "d1": {"bg": "#071C29", "panel": "#0E2C40", "cyan": "#23ADE5", "label": "#7CD6F7",
           "text": "#F7FBFF", "dim": "#16435C"},
    "d2": {"bg": "#1A0D17", "panel": "#33172B", "pink": "#FB7299", "cyan": "#23ADE5",
           "label": "#F3B8CB", "text": "#FFF8FA", "track": "#3D2138"},
    "tiga": {"bg": "#0B1220", "panel": "#172338", "red": "#E5323E", "purple": "#8B6BFF",
             "text": "#F0F4FA", "track": "#263349"},
    "r1": {"bg": "#0E1117", "panel": "#1B202B", "accent": "#5BB8FF", "mint": "#46D6B0",
           "text": "#F4F6FA", "muted": "#8A94A6", "track": "#2C3444"},
    "r2": {"bg": "#F2EFE6", "head": "#6E7B5B", "dot": "#CF2E20", "text": "#23262B",
           "meter": "#4F5B43", "track": "#DAD6CA", "muted": "#6B7064"},
    "r3": {"paper": "#F4F1E9", "ink": "#252A28", "azure": "#5E938C", "seal": "#C22B1F",
           "muted": "#787C76", "track": "#DED9CD", "line": "#D5D9D2"},
}
UI_COLORS_LIMIT = 96
_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")

def _normalize_ui_colors(data, strict=False):
    """清洗配色覆盖集：仅保留 (已知布局, 已知键, #RRGGBB, 非默认) 的项；超上限抛 ValueError。
    strict=True 时（API 写入路径）遇到未知布局/键或非法颜色直接抛错，便于状态页提示。"""
    if not isinstance(data, dict):
        return {}
    out, total = {}, 0
    for layout, colors in data.items():
        if layout not in UI_TYPES or not isinstance(colors, dict):
            if strict:
                raise ValueError(f"未知布局: {layout}")
            continue
        cleaned = {}
        for key, val in colors.items():
            if key not in UI_COLOR_DEFAULTS[layout]:
                if strict:
                    raise ValueError(f"未知颜色键: {layout}.{key}")
                continue
            if not isinstance(val, str) or not _HEX_COLOR.fullmatch(val):
                if strict:
                    raise ValueError(f"颜色格式错误: {layout}.{key}={val!r}（须为 #RRGGBB）")
                continue
            if val.upper() == UI_COLOR_DEFAULTS[layout][key]:
                continue                      # 与默认相同 = 重置，不落库
            cleaned[key] = val.upper()
        if cleaned:
            out[layout] = cleaned
            total += len(cleaned)
    if total > UI_COLORS_LIMIT:
        raise ValueError(f"配色项超过上限 {UI_COLORS_LIMIT}")
    return out

def _load_ui_colors():
    raw = os.environ.get("UI_COLORS", "").strip()
    if not raw:
        return {}
    try:
        return _normalize_ui_colors(json.loads(raw))
    except (ValueError, TypeError):
        return {}                           # 坏 JSON/超上限：静默回空配置

UI_COLORS_CFG = _load_ui_colors()

# Windows（PC 版）没有 cmd/main 注入配置：exe 启动时读取同目录 fnfo-pc.conf（KEY=VALUE
# 格式与 NAS 端 bridge.conf 相同，_rewrite_conf 可直接回写），把白名单键注入环境——
# 显式设置的环境变量优先，空值跳过（沿用各键默认值）。源码运行/无文件时自然跳过。
_PC_CONF_KEYS = ("SERIAL_DEV", "PUSH_INTERVAL", "STATUS_PORT", "UI_TYPE", "THEME",
                 "SERIAL_PUSH", "BLE_PUSH", "BLE_ADAPTER", "BLE_DEVICE_ADDR", "UI_COLORS",
                 "BACKLIGHT", "BACKLIGHT_LEVEL")

def _load_pc_conf():
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return
    path = os.path.join(os.path.dirname(sys.executable), "fnfo-pc.conf")
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except OSError:
        return
    for line in lines:
        key, sep, val = line.strip().partition("=")
        if not sep or key not in _PC_CONF_KEYS or key in os.environ:
            continue
        try:                                    # _rewrite_conf 用 shlex.quote 转义，读取端对应还原
            parsed = shlex.split(val)[0] if val else ""
        except ValueError:
            parsed = val
        if parsed:
            os.environ[key] = parsed

_load_pc_conf()

SERIAL        = os.environ.get("SERIAL_DEV", "/dev/ttyACM0")
PUSH_INTERVAL = float(os.environ.get("PUSH_INTERVAL", "1"))
STATUS_PORT   = int(os.environ.get("STATUS_PORT", "8964"))
# 推送设备名称：主机名（NAS 系统设置里的设备名 / Windows 计算机名），截断 20 字符
# 控制推送行宽；屏幕页脚左侧显示（2.2.3 固件），旧固件忽略未知字段不受影响
DEVICE_NAME   = (socket.gethostname() or "NAS").strip()[:20] or "NAS"

def _packaged_pc_version():
    """PyInstaller 构建时由 exe-v* 标签写入；普通 FPK 仍由 cmd/main 注入 manifest 版本。"""
    if not getattr(sys, "frozen", False):
        return "dev"
    try:
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        with open(os.path.join(base, "pc_version.txt"), encoding="ascii") as f:
            version = f.read().strip()
        return version if re.fullmatch(r"\d+\.\d+\.\d+", version) else "dev"
    except (OSError, UnicodeError):
        return "dev"

VERSION       = os.environ.get("BRIDGE_VERSION", _packaged_pc_version())
CONF_FILE     = os.environ.get("BRIDGE_CONF", "")          # cmd/main 注入，状态页改 uiType / 主题后回写持久化
if not CONF_FILE and os.name == "nt" and getattr(sys, "frozen", False):
    CONF_FILE = os.path.join(os.path.dirname(sys.executable), "fnfo-pc.conf")   # PC 版设置持久化
UI_TYPE       = os.environ.get("UI_TYPE", "default").strip().lower()   # ESP32 数据界面样式
if UI_TYPE not in UI_TYPES:
    UI_TYPE = "default"
THEME         = os.environ.get("THEME", "auto").strip().lower()        # 状态页主题外观
if THEME not in ("dark", "light", "auto"):
    THEME = "auto"

def _env_on(key, default):
    """布尔环境变量：未设置时用 default；"1"/"on"/"true"/"yes" 视为开。"""
    v = os.environ.get(key)
    if v is None or v.strip() == "":
        return default
    return v.strip().lower() in ("1", "on", "true", "yes")

# 2.1 双通道：串口（默认开）与 BLE 可同时推送（互不阻塞）
SERIAL_PUSH_ON = _env_on("SERIAL_PUSH", True)                       # 默认串口开
BLE_PUSH_ON = _env_on("BLE_PUSH", False)                            # BLE 推送，默认关
BACKLIGHT_ON = _env_on("BACKLIGHT", True)                           # 屏幕背光/亮屏，默认开
def _env_bl_level():
    try:
        v = int(os.environ.get("BACKLIGHT_LEVEL", "100"))
    except ValueError:
        v = 100
    return max(5, min(100, v))
BACKLIGHT_LEVEL_VAL = _env_bl_level()                               # 背光亮度百分比 5..100
BLE_ADAPTER = os.environ.get("BLE_ADAPTER", "hci0")
BLE_DEVICE_ADDR = os.environ.get("BLE_DEVICE_ADDR", "")
HOST_PROC     = "/proc"
HOST_SYS      = "/sys"

# Windows（PC 版）：默认串口自动挑第一个 COM 口（SERIAL_DEV 环境变量显式配置时不覆盖）
if os.name == "nt" and _PYSERIAL and os.environ.get("SERIAL_DEV") is None \
        and SERIAL.startswith("/dev/"):
    try:
        _coms = sorted(p.device for p in _serial_list_ports.comports())
        if _coms:
            SERIAL = _coms[0]
    except Exception:
        pass

# ---------------------------------------------------------------- 运行状态（状态页用）
def _transport_summary(serial_on, ble_on=False):
    """纯参数式：STATE 构建期间（STATE 尚不存在）也要能调用。"""
    parts = []
    if bool(serial_on): parts.append("serial")
    if bool(ble_on): parts.append("ble")
    return "+".join(parts) if parts else "none"

STATE = {
    "serial_dev": SERIAL,
    "serial_open": False,
    "serial_error": "",
    "started_at": time.time(),
    "tx_total": 0,
    "tx_last_time": None,
    "tx_last_line": "",
    "metrics": None,         # 最近一轮推送的指标快照（状态页仿真画面用，避免 HTTP 线程重复采样）
    "tx_ok": False,          # 最近一轮是否至少一路成功推送
    "serial_push": SERIAL_PUSH_ON,      # 串口通道开关（可与其他通道同时开）
    "ble_push": BLE_PUSH_ON,            # BLE 推送通道开关
    "backlight": BACKLIGHT_ON,          # 期望的屏幕背光/亮屏状态（主循环下发到固件）
    "backlight_level": BACKLIGHT_LEVEL_VAL,  # 期望的背光亮度百分比（GPIO PWM 模式生效）
    "bl_pin": None,                     # 固件回报的背光控制引脚（-1 = BLK 接 3V3，非 GPIO 控制）
    "transport": _transport_summary(SERIAL_PUSH_ON, BLE_PUSH_ON),  # 兼容字段：当前启用通道摘要
    "transport_error": "",              # 最近一次通道切换失败原因
    "push": {
        "mode": _transport_summary(SERIAL_PUSH_ON, BLE_PUSH_ON),
        "serial_last_success": None,    # 串口通道最近成功时刻
        "ble_last_success": None,       # BLE 通道最近成功时刻
        "last_success_time": None,      # 任意通道最近成功时刻
        "last_error": "",
    },
}
LOG_RING = deque(maxlen=2048)
LOG_LOCK = threading.Lock()

# 状态页请求的待执行变更：HTTP 线程写 pending 并立即置位开关状态，
# sender 创建/关闭等收尾由主循环在安全点消费
PENDING = {"serial": None, "ble": None}   # None=无变更
# 真机屏幕像素回读请求：HTTP 线程投递并等待 event；push_loop 安全点独占串口执行收发，避免并发冲突
SCREENSHOT_REQ = {"requested": False, "event": threading.Event(), "result": None, "error": ""}
# 背光开关请求：由 push_loop 安全点按当前推送通道下发（串口或 BLE），避免与 1Hz 推送并发写冲突
BACKLIGHT_REQ = {"requested": False, "on": True, "level": 100, "event": threading.Event(), "result": False, "error": "", "channel": ""}
# 记录已同步下发的目标 (fd / BLE 会话代次, on, level)：重连后自动补发一次，旧固件不应答也不反复重试
BACKLIGHT_SYNC = {"fd": None, "on": None, "level": None, "ble_gen": None}
SERIAL_SENDER = None              # 常驻串口连接（主循环创建，独立于推送开关）
BLE_SENDER = None                 # BLE 推送通道 sender（启用时存在）
FAIL_LOG = {"n": 0}               # 连续整轮全失败计数
_SINGLE_INSTANCE_MUTEX = None     # Windows 单实例互斥体句柄（进程退出由内核自动释放）
_WINDOW_ACTIVATOR = None          # PC 版唤醒已有窗口回调（供重复双击 exe 时调用）

# ---------------------------------------------------------------- 日志
def log(m):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {m}"
    print(line, flush=True)
    with LOG_LOCK:
        LOG_RING.append(line)

def rgb565_to_png(raw, w=160, h=80):
    """把 160×80 小端 RGB565 原始像素编码为标准 PNG（纯标准库，EXE 无需额外图像依赖）。"""
    def _chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    rows = bytearray()
    for y in range(h):
        rows.append(0)                       # PNG filter type 0
        base = y * w * 2
        for x in range(w):
            i = base + x * 2
            c = raw[i] | (raw[i + 1] << 8)
            r5, g6, b5 = (c >> 11) & 0x1F, (c >> 5) & 0x3F, c & 0x1F
            rows += bytes(((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2)))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + _chunk(b"IEND", b""))

# ---------------------------------------------------------------- 状态页
STATUS_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fnfo</title>
<script src="/tft_sim.js" defer></script>
<script>
(function () {
  var t = "__DEFAULT_THEME__";
  if (t !== "light" && t !== "dark") {
    t = (window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches) ? "light" : "dark";
  }
  document.documentElement.dataset.theme = t;
})();
</script>
<style>
  :root {
    color-scheme: dark;
    --accent: #60cdff;
    --accent-deep: #0090c8;
    --on-accent: #02131d;
    --text-1: #ffffff;
    --text-2: rgba(255,255,255,.79);
    --text-3: rgba(255,255,255,.55);
    --text-4: rgba(255,255,255,.38);
    --card: rgba(255,255,255,.045);
    --card-hover: rgba(255,255,255,.075);
    --stroke: rgba(255,255,255,.085);
    --stroke-hi: rgba(255,255,255,.17);
    --reveal: rgba(255,255,255,.07);
    --item-hover: rgba(255,255,255,.07);
    --btn-bg: rgba(255,255,255,.055);
    --track: rgba(255,255,255,.08);
    --popup-bg: rgba(38,42,46,.88);
    --logs-bg: rgba(8,10,12,.55);
    --shadow: 0 1px 2px rgba(0,0,0,.3), 0 10px 30px rgba(0,0,0,.22);
    --popup-shadow: 0 8px 30px rgba(0,0,0,.5);
    --ok: #79db75;
    --warn: #ffd166;
    --err: #ff9aa2;
    --ok-bg: rgba(121,219,117,.13);
    --ok-line: rgba(121,219,117,.38);
    --warn-bg: rgba(255,209,102,.13);
    --warn-line: rgba(255,209,102,.38);
  }
  :root[data-theme="light"] {
    color-scheme: light;
    --accent: #0078d4;
    --accent-deep: #106ebe;
    --on-accent: #ffffff;
    --text-1: rgba(0,0,0,.9);
    --text-2: rgba(0,0,0,.73);
    --text-3: rgba(0,0,0,.55);
    --text-4: rgba(0,0,0,.38);
    --card: rgba(255,255,255,.6);
    --card-hover: rgba(255,255,255,.82);
    --stroke: rgba(0,0,0,.06);
    --stroke-hi: rgba(0,0,0,.13);
    --reveal: rgba(0,0,0,.05);
    --item-hover: rgba(0,0,0,.05);
    --btn-bg: rgba(255,255,255,.65);
    --track: rgba(0,0,0,.08);
    --popup-bg: rgba(255,255,255,.92);
    --logs-bg: rgba(255,255,255,.55);
    --shadow: 0 1px 2px rgba(0,0,0,.05), 0 10px 30px rgba(0,0,0,.08);
    --popup-shadow: 0 8px 30px rgba(0,0,0,.16);
    --ok: #0e7a0e;
    --warn: #9d6700;
    --err: #c42b1c;
    --ok-bg: rgba(14,122,14,.1);
    --ok-line: rgba(14,122,14,.32);
    --warn-bg: rgba(157,103,0,.1);
    --warn-line: rgba(157,103,0,.32);
  }
  * { box-sizing: border-box; }
  html, body { min-height: 100%; }
  body { margin: 0; min-height: 100vh; overflow-x: hidden; overflow-y: auto;
         display: flex; flex-direction: column;
         font-family: "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI",
                      system-ui, -apple-system, "Microsoft YaHei", sans-serif;
         color: var(--text-1);
         background:
           radial-gradient(1100px 560px at 78% -12%, rgba(0,144,200,.16), transparent 60%),
           radial-gradient(900px 520px at 8% 112%, rgba(96,205,255,.09), transparent 62%),
           linear-gradient(180deg, #1a1d21 0%, #14171a 55%, #101214 100%);
         background-attachment: fixed; }
  :root[data-theme="light"] body {
         background:
           radial-gradient(1100px 560px at 78% -12%, rgba(0,120,212,.11), transparent 60%),
           radial-gradient(900px 520px at 8% 112%, rgba(0,150,200,.08), transparent 62%),
           linear-gradient(180deg, #f7f9fc 0%, #f0f3f7 55%, #e9edf2 100%); }
  header { padding: 13px 16px 6px; display: flex; align-items: center; gap: 16px;
           flex-wrap: wrap; }
  .title-wrap { margin-right: auto; }
  .subtitle { font-size: 13px; color: var(--text-3); margin-top: 3px; }
  .infobadge { display: inline-flex; align-items: center; gap: 8px; height: 30px;
               padding: 0 14px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
               background: var(--card-hover); border: 1px solid var(--stroke);
               color: var(--text-2);
               backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); }
  .infobadge .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-3); }
  .infobadge.ok   { color: var(--ok); background: var(--ok-bg); border-color: var(--ok-line); }
  .infobadge.ok   .dot { background: var(--ok); box-shadow: 0 0 8px rgba(121,219,117,.6); }
  .infobadge.wait { color: var(--warn); background: var(--warn-bg); border-color: var(--warn-line); }
  .infobadge.wait .dot { background: var(--warn); box-shadow: 0 0 8px rgba(255,209,102,.55);
                         animation: pulse 1.6s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: .45; } }
  main { padding: 5px 16px 13px; flex: 1; min-height: 0; overflow: visible;
         display: flex; flex-direction: column; }
  main > .cards, main > .setcard, main > h2 { flex: 0 0 auto; }   /* 卡片区固定，超出视口时整页滚动 */
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
           gap: 16px; margin-bottom: 8px; }
  .card { position: relative; border-radius: 8px; padding: 16px 18px 14px;
          background: var(--card); border: 1px solid var(--stroke);
          backdrop-filter: blur(28px) saturate(140%); -webkit-backdrop-filter: blur(28px) saturate(140%);
          box-shadow: var(--shadow);
          transition: transform .18s ease, border-color .18s ease, background-color .18s ease; }
  .card::before { content: ""; position: absolute; inset: 0; border-radius: inherit;
                  pointer-events: none;
                  background: radial-gradient(240px 200px at var(--mx, 50%) var(--my, 50%),
                              var(--reveal), transparent 70%);
                  opacity: 0; transition: opacity .3s; }
  .card:hover { border-color: var(--stroke-hi); background: var(--card-hover);
                transform: translateY(-1px); }
  .card:hover::before { opacity: 1; }
  .card .k { font-size: 12px; color: var(--text-3); margin-bottom: 8px; letter-spacing: .4px; }
  .card .k-hint { margin-left: 8px; color: var(--text-4); letter-spacing: 0; }
  .card .v { font-family: "Segoe UI Variable Display", "Segoe UI Variable", "Segoe UI",
                           system-ui, "Microsoft YaHei", sans-serif;
             font-size: 20px; font-weight: 600; overflow-wrap: anywhere; }
  .card .v.ok   { color: var(--ok); }
  .card .v.wait { color: var(--warn); }
  .card .v.err  { color: var(--err); }
  .card .sub { font-size: 12px; color: var(--text-3); margin-top: 6px;
               word-break: break-all; line-height: 1.55; }
  .prog { height: 4px; border-radius: 999px; background: var(--track);
          margin-top: 12px; overflow: hidden; }
  .prog > i { display: block; height: 100%; border-radius: inherit; width: 0;
              background: linear-gradient(90deg, var(--accent-deep), var(--accent));
              transition: width .5s ease; }
  .prog.warn > i { background: linear-gradient(90deg, var(--warn), var(--warn)); }
  .btn { height: 34px; padding: 0 16px; border-radius: 4px; cursor: pointer; white-space: nowrap;
         border: 1px solid var(--accent); background: var(--accent); color: var(--on-accent);
         font: inherit; font-size: 13.5px; font-weight: 600;
         backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
         transition: background .15s, border-color .15s, transform .06s; }
  .btn:hover { background: var(--accent-deep); border-color: var(--accent-deep); }
  .btn:active { transform: scale(.97); }
  .btn:disabled { background: var(--btn-bg); border-color: var(--stroke); color: var(--text-3);
                  cursor: default; transform: none; }
  .btn-danger { background: var(--err); border-color: var(--err); }
  .btn-danger:hover { background: #a32316; border-color: #a32316; }
  .btn-danger:disabled { background: var(--btn-bg); border-color: var(--stroke); color: var(--text-3); }
  .btn-plain { background: var(--btn-bg); border-color: var(--stroke-hi); color: var(--text-1); }
  .btn-plain:hover { background: var(--card-hover); border-color: var(--stroke-hi); }
  /* ---------------- Fluent 开关（推送通道切换） ---------------- */
  .toggle { position: relative; width: 40px; height: 20px; border-radius: 999px; cursor: pointer;
            border: 1px solid var(--stroke-hi); background: var(--btn-bg); padding: 0;
            transition: background .15s, border-color .15s; }
  .toggle::after { content: ""; position: absolute; top: 2px; left: 2px; width: 14px; height: 14px;
                   border-radius: 50%; background: var(--text-2); transition: left .15s ease, background .15s; }
  .toggle[aria-checked="true"] { background: var(--accent); border-color: var(--accent); }
  .toggle[aria-checked="true"]::after { left: 22px; background: var(--on-accent); }
  .toggle:disabled { opacity: .45; cursor: default; }
  /* ---------------- Fluent 文本/下拉输入（2.0 新卡片） ---------------- */
  .in { height: 34px; padding: 0 10px; border-radius: 4px; width: 100%; min-width: 0;
        border: 1px solid var(--stroke-hi); border-bottom-color: var(--text-4);
        background: var(--btn-bg); color: var(--text-1); font: inherit; font-size: 14px;
        backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); }
  .in:focus-visible { outline: none; border-color: var(--accent); border-bottom-color: var(--accent); }
  .in::placeholder { color: var(--text-4); }
  select.in { cursor: pointer; }
  .in:disabled { opacity: .45; cursor: default; }
  /* ---------------- Fluent ComboBox ---------------- */
  .card.combo-host { z-index: 100; }   /* 弹层展开时提升整个父卡片，避免被后续卡片遮挡 */
  .combo { position: relative; flex: 1; min-width: 0; }
  .combo-btn { display: flex; align-items: center; gap: 8px; width: 100%; height: 34px;
               padding: 0 10px 0 12px; border-radius: 4px; cursor: pointer; text-align: left;
               border: 1px solid var(--stroke-hi); border-bottom-color: var(--text-4);
               background: var(--btn-bg); color: var(--text-1);
               font: inherit; font-size: 14px;
               backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
               transition: background .15s, border-color .15s; }
  .combo-btn:hover { background: var(--card-hover); border-bottom-color: var(--text-2); }
  .combo-btn:focus-visible { outline: none; border-color: var(--accent);
                             border-bottom-color: var(--accent); }
  .combo.open .combo-btn { border-color: var(--accent); border-bottom-color: var(--accent); }
  .combo-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis;
                white-space: nowrap; }
  .combo-chev { flex: none; width: 12px; height: 12px;
                background-color: var(--text-3);
                -webkit-mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'><path d='M2 4l4 4 4-4' fill='none' stroke='black' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>") center / contain no-repeat;
                mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'><path d='M2 4l4 4 4-4' fill='none' stroke='black' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>") center / contain no-repeat;
                transition: transform .15s ease; }
  .combo.open .combo-chev { transform: rotate(180deg); }
  .combo-popup { position: absolute; top: calc(100% + 6px); left: 0; right: 0; z-index: 1000;
                 max-height: 240px; overflow-y: auto; padding: 4px; border-radius: 8px;
                 background: var(--popup-bg); border: 1px solid var(--stroke);
                 box-shadow: var(--popup-shadow);
                 backdrop-filter: blur(30px) saturate(160%); -webkit-backdrop-filter: blur(30px) saturate(160%);
                 opacity: 0; transform: translateY(-4px); pointer-events: none;
                 transition: opacity .12s ease, transform .12s ease; }
  .combo.open .combo-popup { opacity: 1; transform: none; pointer-events: auto; }
  .combo-item { display: flex; align-items: center; gap: 8px; padding: 8px 10px;
                border-radius: 5px; font-size: 13.5px; color: var(--text-1); cursor: pointer;
                overflow-wrap: anywhere; }
  .combo-item:hover { background: var(--item-hover); }
  .combo-item .check { flex: none; width: 14px; height: 14px; opacity: 0; color: var(--accent); }
  .combo-item[aria-selected="true"] .check { opacity: 1; }
  .combo-popup::-webkit-scrollbar { width: 8px; }
  .combo-popup::-webkit-scrollbar-thumb { background: var(--track); border-radius: 999px; }
  /* ---------------- Fluent SegmentedControl（主题切换） ---------------- */
  .seg { display: inline-flex; padding: 3px; border-radius: 999px; height: 34px;
         background: var(--btn-bg); border: 1px solid var(--stroke);
         backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); }
  .seg button { border: 0; background: transparent; color: var(--text-2); height: 26px;
                padding: 0 18px; border-radius: 999px; font: inherit; font-size: 13px;
                font-weight: 600; cursor: pointer; transition: background .15s, color .15s; }
  .seg button:hover { color: var(--text-1); }
  .seg button[aria-pressed="true"] { background: var(--accent); color: var(--on-accent); }
  .setrow { display: flex; gap: 20px; flex-wrap: wrap; margin-top: 12px; }
  .setitem { flex: 1 1 260px; min-width: 0; }
  .setitem-narrow { flex: 0 1 auto; }
  .setitem-full { flex: 1 1 100%; }                                 /* 独占整行（蓝牙环境检测） */
  .theme-wrap { display: inline-flex; align-items: center; gap: 10px; }
  .theme-label { font-size: 12.5px; color: var(--text-3); white-space: nowrap; }
  /* ---------------- 数据界面：自适应平铺仿真图选择（超出自动换行） ---------------- */
  .ui-picker { position: relative; margin-top: 10px; }
  .ui-strip { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 160px), 1fr));
              gap: 12px; width: 100%; padding: 2px;
              user-select: none; -webkit-user-select: none; }
  .ui-opt { min-width: 0; padding: 0; border: 0; background: transparent; cursor: pointer;
            font: inherit; color: var(--text-2); text-align: center; border-radius: 8px; }
  .ui-thumb { position: relative; display: block; width: 100%; aspect-ratio: 2/1;
              border-radius: 6px; overflow: hidden; border: 2px solid var(--stroke-hi);
              background: #000; transition: border-color .15s ease, box-shadow .15s ease; }
  .ui-thumb canvas { display: block; width: 100%; height: 100%;
                     image-rendering: pixelated; image-rendering: crisp-edges; }
  .ui-opt:hover .ui-thumb { border-color: var(--accent); }
  .ui-opt:focus-visible { outline: none; }
  .ui-opt:focus-visible .ui-thumb { border-color: var(--accent); box-shadow: 0 0 0 2px var(--ok-line); }
  .ui-opt[aria-selected="true"] .ui-thumb { border-color: #22c55e;
    box-shadow: 0 0 0 1px rgba(34,197,94,.45), 0 4px 14px rgba(34,197,94,.18); }
  .ui-opt[aria-selected="true"] .ui-name { color: var(--text-1); font-weight: 600; }
  .ui-check { position: absolute; top: 4px; right: 4px; width: 20px; height: 20px;
              border-radius: 50%; background: #16a34a; color: #fff;
              display: flex; align-items: center; justify-content: center;
              box-shadow: 0 1px 4px rgba(0,0,0,.45);
              opacity: 0; transform: scale(.7); transition: opacity .15s, transform .15s; }
  .ui-check svg { width: 13px; height: 13px; }
  .ui-opt[aria-selected="true"] .ui-check { opacity: 1; transform: scale(1); }
  .ui-name { display: block; margin-top: 6px; font-size: 12px; line-height: 1.35; white-space: nowrap; }
  /* ---------------- 数据界面配色（DIY） ---------------- */
  .ui-colors { margin-top: 12px; border-top: 1px solid var(--stroke-hi); padding-top: 10px; }
  .ui-colors-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
  .ui-colors-title { font-size: 13px; color: var(--text-2); margin-right: auto; }
  .ui-color-rows { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 6px 14px; }
  .ui-color-row { display: flex; align-items: center; gap: 8px; min-height: 30px; position: relative; }
  .ui-color-swatch { width: 22px; height: 22px; border-radius: 6px; border: 1px solid var(--stroke-hi);
                     cursor: pointer; padding: 0; flex: 0 0 auto; }
  .ui-color-name { font-size: 12px; color: var(--text-2); white-space: nowrap; }
  .ui-color-hex { font-size: 11px; color: var(--text-3); }
  .ui-color-revert { margin-left: auto; font-size: 11px; padding: 2px 8px; }
  /* ---------------- 自定义取色弹窗（替代原生 input[type=color]，底部 HEX 默认聚焦） ---------------- */
  .ui-color-pop { position: fixed; z-index: 3000; width: 236px; padding: 10px; border-radius: 10px;
                  background: var(--popup-bg); border: 1px solid var(--stroke);
                  box-shadow: var(--popup-shadow);
                  backdrop-filter: blur(30px) saturate(160%); -webkit-backdrop-filter: blur(30px) saturate(160%);
                  display: none; }
  .ui-color-pop.open { display: block; }
  .ui-color-sv { position: relative; height: 120px; border-radius: 6px; cursor: crosshair; overflow: hidden; }
  .ui-color-cursor { position: absolute; width: 12px; height: 12px; border: 2px solid #fff; border-radius: 50%;
                     box-shadow: 0 0 0 1px rgba(0,0,0,.6); transform: translate(-6px,-6px); pointer-events: none; }
  .ui-color-hue { position: relative; height: 14px; margin-top: 8px; border-radius: 7px; cursor: pointer;
                  background: linear-gradient(to right, #f00 0%, #ff0 17%, #0f0 33%, #0ff 50%, #00f 67%, #f0f 83%, #f00 100%); }
  .ui-color-hcursor { position: absolute; top: -2px; width: 6px; height: 18px; border: 2px solid #fff; border-radius: 3px;
                      box-shadow: 0 0 0 1px rgba(0,0,0,.5); transform: translateX(-3px); pointer-events: none; }
  .ui-color-hexrow { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
  .ui-color-hexin { flex: 1; min-width: 0; font: inherit; font-size: 12px; padding: 5px 8px; border-radius: 6px;
                    border: 1px solid var(--stroke-hi); background: transparent; color: var(--text-1);
                    text-transform: uppercase; }
  .ui-color-hexin.bad { border-color: var(--err); color: var(--err); }
  .ui-color-final { width: 26px; height: 26px; border-radius: 6px; border: 1px solid var(--stroke-hi); flex: 0 0 auto; }
  .ui-color-done { font-size: 12px; padding: 4px 10px; flex: 0 0 auto; }
  h2 { font-size: 13px; font-weight: 600; color: var(--text-3); margin: 10px 0 5px;
       letter-spacing: .5px; }
  h2::before { content: ""; display: inline-block; width: 3px; height: 12px; border-radius: 2px;
               background: var(--accent); margin-right: 8px; vertical-align: -1px; }
  pre, code { font-family: "Cascadia Code", "Cascadia Mono", Consolas, Menlo, monospace; }
  #logs { flex: 1 0 160px; min-height: 160px; overflow-y: auto; border-radius: 8px; padding: 12px 16px;
          background: var(--logs-bg); border: 1px solid var(--stroke);
          backdrop-filter: blur(28px); -webkit-backdrop-filter: blur(28px);
          font-size: 12px; line-height: 1.75; color: var(--text-2); white-space: pre-wrap;
          overflow-wrap: anywhere; }
  #logs::-webkit-scrollbar { width: 10px; }
  #logs::-webkit-scrollbar-thumb { background: var(--track); border-radius: 999px;
                                   border: 2px solid transparent; background-clip: content-box; }
  #logs::-webkit-scrollbar-thumb:hover { background-color: var(--stroke-hi); }
  footer { text-align: center; color: var(--text-4); font-size: 12px; padding: 4px 0 11px; }
  footer b { color: var(--text-3); font-weight: 600; }
  #toast { position: fixed; left: 50%; bottom: 28px; z-index: 50;
           transform: translateX(-50%) translateY(16px);
           background: var(--popup-bg); border: 1px solid var(--stroke-hi); border-radius: 6px;
           padding: 10px 18px; font-size: 13px; color: var(--text-1);
           backdrop-filter: blur(30px); -webkit-backdrop-filter: blur(30px);
           box-shadow: var(--popup-shadow);
           opacity: 0; pointer-events: none;
           transition: opacity .25s ease, transform .25s ease; }
  #toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
  #toast.err { border-color: var(--err); color: var(--err); }
  @keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  header, .cards .card, .setcard, main > h2, #logs { animation: rise .45s cubic-bezier(.2,.8,.2,1) backwards; }
  .cards .card:nth-child(1) { animation-delay: .05s; }
  .cards .card:nth-child(2) { animation-delay: .12s; }
  .setcard { animation-delay: .32s; }
  main > h2 { animation-delay: .38s; }
  #logs { animation-delay: .44s; }
  /* ---------------- 移动端适配（窄屏手机直接访问状态页） ---------------- */
  @media (max-width: 640px) {
    body { height: auto; min-height: 100vh; overflow: auto; }   /* 整页滚动，不再挤压日志区 */
    header { padding: 8px 8px 4px; gap: 10px; }
    .subtitle { font-size: 12px; }
    .infobadge { height: 28px; padding: 0 12px; font-size: 12px; }
    main { padding: 3px 8px 7px; overflow: visible; }
    .cards { grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 5px; }
    .card { padding: 12px 14px 10px; }
    .card .k { font-size: 11px; margin-bottom: 6px; }
    .card .v { font-size: 17px; }
    .card .sub { font-size: 11px; margin-top: 4px; }
    .setrow { gap: 12px; margin-top: 8px; }
    .setitem { flex: 1 1 100%; }                                 /* 设置项整行排列 */
    .setitem-narrow { flex: 1 1 100%; }
    .btn, .combo-btn { height: 40px; font-size: 14px; }          /* 触控目标加大 */
    .seg { height: 38px; }
    .seg button { height: 30px; padding: 0 16px; font-size: 13px; }
    .combo-popup { max-height: 50vh; }
    h2 { margin: 7px 0 4px; }
    #logs { flex: none; height: 42vh; min-height: 200px; }        /* 日志区固定高度内部滚动 */
    footer { padding: 2px 0 8px; font-size: 11px; }
    #toast { bottom: 18px; max-width: calc(100vw - 32px); text-align: center; }
  }
  /* ---------------- 设置/通道卡片窄屏适配 ---------------- */
  @media (max-width: 640px) {
    #ble_link_card .setitem { flex: 1 1 100%; }
    #ble_link_card .in, #ble_link_card .btn { height: 40px; min-height: 40px; font-size: 14px; }
    .theme-label { display: none; }
  }
</style>
</head>
<body class="__APP_VARIANT__">
<header>
  <div class="title-wrap">
    <div class="subtitle">NAS / PC 状态推送 · USB 串口 / 蓝牙 BLE · 每秒刷新</div>
  </div>
  <div class="theme-wrap">
    <span class="theme-label" id="theme_label">当前界面主题</span>
    <div class="seg" role="group" aria-labelledby="theme_label">
      <button type="button" data-theme-set="dark" aria-pressed="true">深色</button>
      <button type="button" data-theme-set="light" aria-pressed="false">浅色</button>
    </div>
  </div>
  <span class="infobadge" id="badge"><span class="dot"></span><span id="badge_text">加载中…</span></span>
</header>
<main>
  <div class="cards">
    <div class="card"><div class="k">数据推送</div>
      <div class="v" id="c_tx">-</div></div>
    <div class="card"><div class="k">进程已运行</div>
      <div class="v" id="c_up">-</div></div>
  </div>
  <div class="card setcard" style="margin-bottom:9px">
    <div class="k">串口设置<span class="k-hint">选择即生效并保存，重启后保留；串口连接始终按配置尝试，推送开关仅控制数据发送</span></div>
    <div class="setrow">
      <div class="setitem"><div class="k">串口设备<span class="k-hint">配置后始终尝试连接，与推送开关无关</span></div>
        <div style="display:flex;gap:8px">
          <div class="combo" id="ser_sel" data-combo>
            <button type="button" class="combo-btn" aria-haspopup="listbox" aria-expanded="false">
              <span class="combo-text"></span><span class="combo-chev"></span></button>
            <div class="combo-popup" role="listbox"></div>
          </div>
          <button id="ser_refresh" class="btn" type="button" title="重新检测串口设备（如刚插入的设备）">刷新</button>
        </div>
        <div class="sub" id="serial_link_state">等待设备</div></div>
      <div class="setitem"><div class="k">USB 串口推送<span class="k-hint">仅控制串口数据推送，不控制串口连接</span></div>
        <div style="display:flex;align-items:center;gap:10px;min-height:34px">
          <button id="toggle_serial" class="toggle" role="switch" aria-checked="true" aria-label="USB 串口推送开关" type="button"></button>
          <span class="sub" id="toggle_serial_state">推送已开启</span>
        </div></div>
    </div>
  </div>
  <div class="card setcard" style="margin-bottom:9px">
    <div class="k">屏幕背光<span class="k-hint">跟随当前推送通道：串口开启优先走 USB 串口，串口关闭时走蓝牙 BLE</span></div>
    <div class="setrow">
      <div class="setitem"><div class="k">背光开关与亮度<span class="k-hint" id="bl_hint">BLK 接 GPIO3 可 PWM 调亮度，接 3V3 仅控亮/熄屏</span></div>
        <div style="display:flex;align-items:center;gap:10px;min-height:34px">
          <button id="toggle_backlight" class="toggle" role="switch" aria-checked="true" aria-label="屏幕背光开关" type="button"></button>
          <span class="sub" id="toggle_backlight_state">背光已开启</span>
        </div>
        <div style="display:flex;align-items:center;gap:8px;margin-top:2px">
          <input id="backlight_level" type="range" min="5" max="100" step="5" value="100" style="flex:1;accent-color:var(--accent);cursor:pointer" aria-label="背光亮度">
          <span class="sub" id="backlight_level_val" style="min-width:36px;text-align:right">100%</span>
        </div></div>
    </div>
  </div>
  <div class="card setcard" style="margin-bottom:9px">
    <div class="k">数据界面<span class="k-hint">点击仿真图切换布局（与固件同字库点阵实时绘制），选择即生效并保存，重启后保留</span></div>
    <div class="ui-picker" id="ui_picker">
      <div class="ui-strip" id="ui_strip" role="listbox" aria-label="数据界面">
        <button type="button" class="ui-opt" role="option" data-value="default" aria-selected="false" aria-label="布局 1">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">1</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="card" aria-selected="false" aria-label="布局 2">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">2</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="bars" aria-selected="false" aria-label="布局 3">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">3</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="dash" aria-selected="false" aria-label="布局 4">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">4</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="eva" aria-selected="false" aria-label="布局 5">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">5</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="d1" aria-selected="false" aria-label="布局 6">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">6</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="d2" aria-selected="false" aria-label="布局 7">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">7</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="tiga" aria-selected="false" aria-label="布局 8">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">8</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="r1" aria-selected="false" aria-label="布局 9">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">9</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="r2" aria-selected="false" aria-label="布局 10">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">10</span>
        </button>
        <button type="button" class="ui-opt" role="option" data-value="r3" aria-selected="false" aria-label="布局 11">
          <span class="ui-thumb"><canvas width="160" height="80"></canvas>
            <span class="ui-check"><svg viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg></span>
          </span>
          <span class="ui-name">11</span>
        </button>
      </div>
    </div>
    <div class="ui-colors" id="ui_colors">
      <div class="ui-colors-head">
        <span class="ui-colors-title" id="ui_colors_title">配色</span>
        <button type="button" class="btn" id="ui_colors_reset_layout">重置当前布局</button>
      </div>
      <div class="ui-color-rows" id="ui_color_rows"></div>
    </div>
  </div>
  <div class="card setcard" id="ble_link_card" style="margin-bottom:9px">
    <div class="k">蓝牙连接<span class="k-hint">扫描后手动选定目标屏幕，未选定不连接；与 USB 串口可同时独立推送、互不干扰</span></div>
    <div class="setrow">
      <div class="setitem setitem-full"><div class="k">蓝牙环境<span class="k-hint">分层结论：硬件 / 驱动 / 服务 / rfkill；可自动处理时出现一键修复</span></div>
        <div style="display:flex;gap:8px">
          <button id="ble_check" class="btn" type="button">检测蓝牙环境</button>
          <button id="ble_fix" class="btn" type="button" style="display:none" aria-label="一键修复蓝牙环境">一键修复</button>
        </div>
        <div class="sub" id="ble_env" style="margin-top:8px">尚未检测</div></div>
      <div class="setitem"><div class="k">蓝牙 BLE 推送<span class="k-hint">protocomm Security 1 加密推送，仅控制数据推送</span></div>
        <div style="display:flex;align-items:center;gap:10px;min-height:34px">
          <button id="toggle_ble" class="toggle" role="switch" aria-checked="false" aria-label="蓝牙 BLE 推送开关" type="button"></button>
          <span class="sub" id="toggle_ble_state">推送已关闭</span>
        </div></div>
      <div class="setitem"><div class="k">连接状态</div>
        <div class="v" id="ble_connection">未连接</div>
        <div class="sub" id="ble_link_state">开启后请扫描并选定设备</div></div>
      <div class="setitem"><div class="k">设备地址</div>
        <div class="sub" id="ble_device_address">未选定（请扫描选择）</div></div>
      <div class="setitem"><div class="k">蓝牙设备<span class="k-hint">扫描约 8 秒；名字与屏幕顶栏一致，可按名/MAC 对照选定</span></div>
        <div style="display:flex;gap:8px">
          <div class="combo" id="ble_sel" data-combo>
            <button type="button" class="combo-btn" aria-haspopup="listbox" aria-expanded="false">
              <span class="combo-text"></span><span class="combo-chev"></span></button>
            <div class="combo-popup" role="listbox"></div>
          </div>
          <button id="ble_refresh" class="btn" type="button" title="扫描周边 Fnfo 蓝牙设备（约 8 秒）">扫描设备</button>
        </div></div>
    </div>
  </div>
  <h2>运行日志（最近 <span id="log_count">0</span> / 2048 条，最新在最上）</h2>
  <div id="logs">-</div>
</main>
<footer>v<b id="f_ver">-</b> · 状态页端口 <b id="f_port">-</b></footer>
<div id="toast" role="status"></div>
<script>
var _refreshBusy = false, _refreshAgain = false, _refreshSeq = 0, _appliedSeq = 0, _stateEpoch = 0;
function currentTheme() { return document.documentElement.dataset.theme === "light" ? "light" : "dark"; }
function applyTheme(t, save) {
  document.documentElement.dataset.theme = t;
  document.querySelectorAll("[data-theme-set]").forEach(function (b) {
    b.setAttribute("aria-pressed", String(b.dataset.themeSet === t));
  });
  if (save) {
    _stateEpoch++;
    fetch("/api/theme", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme: t })
    }).then(r => r.json()).then(resp => {
      if (!resp.ok) toast("主题保存失败，请查看日志", true);
      else toast("主题已保存");
    }).catch(() => toast("主题保存失败：无法连接", true));
  }
}
document.querySelectorAll("[data-theme-set]").forEach(function (b) {
  b.addEventListener("click", function () { applyTheme(b.dataset.themeSet, true); });
});
applyTheme(currentTheme(), false);

/* ---------------- Fluent ComboBox ---------------- */
var CHECK_SVG = '<svg class="check" viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg>';
function comboClose(el) {
  el.classList.remove("open");
  el.querySelector(".combo-btn").setAttribute("aria-expanded", "false");
  // 同一卡片可能有多个 ComboBox（串口/数据界面）：只要还有一个展开就不能撤掉层级提升，
  // 否则另一个弹层会在 click 命中测试时被下方卡片遮挡，出现点击穿透。
  const card = el.closest(".card");
  if (card && !card.querySelector(".combo.open")) card.classList.remove("combo-host");
}
function comboOpen(el) {
  document.querySelectorAll(".combo.open").forEach(comboClose);
  el.classList.add("open");
  el.querySelector(".combo-btn").setAttribute("aria-expanded", "true");
  const card = el.closest(".card");
  if (card) card.classList.add("combo-host");
}
function comboRender(el) {
  // 选项与选中值未变时不重建 innerHTML：避免 2 秒轮询反复销毁弹层节点导致闪烁/悬停丢失
  var sig = JSON.stringify([el._options, el._value]);
  if (el._renderSig === sig) return;
  el._renderSig = sig;
  var popup = el.querySelector(".combo-popup");
  popup.innerHTML = el._options.map(function (o) {
    return '<div class="combo-item" role="option" data-value="' + esc(o.value) + '" aria-selected="'
         + String(o.value === el._value) + '">' + CHECK_SVG + "<span>" + esc(o.text) + "</span></div>";
  }).join("");
  var cur = el._options.filter(function (o) { return o.value === el._value; })[0];
  el.querySelector(".combo-text").textContent = cur ? cur.text : "-";
}
function comboSetOptions(el, options, value, silent) {
  el._options = options;
  if (value !== undefined && value !== null) el._value = value;
  if (!el._options.some(function (o) { return o.value === el._value; }) && el._options.length) {
    el._value = el._options[0].value;
    if (!silent) el.dispatchEvent(new CustomEvent("combo:change", { detail: { value: el._value } }));
  }
  el.value = el._value;
  comboRender(el);
}
function comboSetValue(el, value, silent) {
  if (el._value === value) return;
  el._value = value;
  el.value = value;
  comboRender(el);
}
function initCombo(el) {
  el._options = Array.prototype.map.call(el.querySelectorAll(".combo-item"), function (item) {
    return { value: item.dataset.value, text: item.querySelector("span").textContent };
  });
  el._value = "";
  el.value = "";
  comboRender(el);
  el.querySelector(".combo-btn").addEventListener("click", function () {
    el.classList.contains("open") ? comboClose(el) : comboOpen(el);
  });
  el.querySelector(".combo-popup").addEventListener("click", function (e) {
    var item = e.target.closest(".combo-item");
    if (!item) return;
    comboSetValue(el, item.dataset.value);
    comboClose(el);
    el.dispatchEvent(new CustomEvent("combo:change", { detail: { value: item.dataset.value } }));
  });
  document.addEventListener("pointerdown", function (e) {
    if (!el.contains(e.target)) comboClose(el);
  });
  el.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { comboClose(el); el.querySelector(".combo-btn").focus(); }
  });
}
document.querySelectorAll("[data-combo]").forEach(initCombo);

// PC 版（Windows）蓝牙环境检测基于 WinRT Radio / BluetoothAdapter，无 Linux BlueZ / rfkill 概念
if (document.body.classList.contains("pc")) {
  const btHint = document.querySelector("#ble_link_card .setitem-full .k-hint");
  if (btHint) btHint.textContent = "检测本机蓝牙适配器与开关状态；关闭蓝牙请到 Windows 设置中开启";
}

function fmtUp(s) {
  if (s < 60) return s + " 秒";
  if (s < 3600) return Math.floor(s/60) + " 分 " + (s%60) + " 秒";
  return Math.floor(s/86400) + " 天 " + Math.floor(s%86400/3600) + " 时 "
       + Math.floor(s%3600/60) + " 分";
}
function esc(t) {
  return (t || "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
}
var toastTimer;
function toast(msg, isErr) {
  var t = document.getElementById("toast");
  t.textContent = msg;
  t.className = isErr ? "err show" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () { t.className = ""; }, 2600);
}
document.addEventListener("pointermove", function (e) {
  var c = e.target && e.target.closest && e.target.closest(".card");
  if (!c) return;
  var r = c.getBoundingClientRect();
  c.style.setProperty("--mx", (e.clientX - r.left) + "px");
  c.style.setProperty("--my", (e.clientY - r.top) + "px");
});
var blPending = false, blLevel = 100, blTimer = null, blQueued = null;
function refresh(force) {
  if (_refreshBusy) {
    _refreshAgain = true;               // 已有轮询在跑：合并为结束后再补一次，绝不并发堆积
    return Promise.resolve();
  }
  _refreshBusy = true;
  var mySeq = ++_refreshSeq, myEpoch = _stateEpoch;
  var _ctrl = (typeof AbortController !== "undefined") ? new AbortController() : null;
  var _abTimer = _ctrl ? setTimeout(function () { try { _ctrl.abort(); } catch (e) {} }, 8000) : null;
  function _cleanupRefresh() {
    if (_abTimer) clearTimeout(_abTimer);
    _refreshBusy = false;
    if (_refreshAgain) {
      _refreshAgain = false;
      setTimeout(function () { refresh(true); }, 0);
    }
  }
  return fetch("/api/status", _ctrl ? { signal: _ctrl.signal } : {}).then(function (r) {
    return r.json();
  }).then(s => {
    if (mySeq < _appliedSeq || myEpoch !== _stateEpoch) {
      // 请求发出后发生过设置写操作（或已有更新快照落地）：丢弃旧快照，防止选中态/开关被改回旧值
      _refreshAgain = true;
      return;
    }
    _appliedSeq = mySeq;
    const badge = document.getElementById("badge");
    const badgeText = document.getElementById("badge_text");
    const enabledChannels = [];
    if (s.serial_push) enabledChannels.push("串口");
    if (s.ble_push) enabledChannels.push("蓝牙");
    let badgeLabel, badgeCls;
    if (!enabledChannels.length) {
      badgeLabel = "未启用推送通道"; badgeCls = "infobadge";
    } else {
      const channelsReady = (!s.serial_push || s.serial_open)
          && (!s.ble_push || s.ble_connected);
      badgeLabel = "运行中 · " + enabledChannels.join(" + ")
          + (channelsReady ? " 推送中" : "（部分通道待连接）");
      badgeCls = channelsReady ? "infobadge ok" : "infobadge wait";
    }
    if (badgeText.textContent !== badgeLabel) badgeText.textContent = badgeLabel;
    if (badge.className !== badgeCls) badge.className = badgeCls;

    const sls = document.getElementById("serial_link_state");
    let slsText, slsColor;
    if (s.serial_open) {
      slsText = "串口已打开 · " + (s.serial_push ? "正在推送数据（周期 " + s.push_interval + "s）" : "仅保持连接，数据推送已关闭");
      slsColor = "var(--ok)";
    } else if (s.serial_error) {
      slsText = "串口未连接 · 错误：" + s.serial_error + "（将自动重试）";
      slsColor = "var(--err)";
    } else {
      slsText = "串口等待设备 · 已配置，将自动重连（与推送开关无关）";
      slsColor = "var(--text-3)";
    }
    if (sls.textContent !== slsText) sls.textContent = slsText;
    if (sls.style.color !== slsColor) sls.style.color = slsColor;

    const tx = document.getElementById("c_tx");
    let txText, txCls;
    if (s.tx_last_time) {
      const age = Math.max(0, Math.round(s.now - s.tx_last_time));
      txText = "累计 " + s.tx_total + " 行";
      txCls = age <= 5 ? "v ok" : "v wait";
    } else {
      txText = "尚未发送"; txCls = "v wait";
    }
    if (tx.textContent !== txText) tx.textContent = txText;
    if (tx.className !== txCls) tx.className = txCls;

    document.getElementById("c_up").textContent = fmtUp(s.process_uptime);

    const logArr = (s.logs || []);
    const logCount = document.getElementById("log_count");
    if (logCount.textContent !== String(logArr.length)) logCount.textContent = String(logArr.length);
    const logsEl = document.getElementById("logs");
    const logsText = logArr.slice().reverse().join("\\n") || "（暂无）";
    // 文本未变化时不重写 textContent，避免大段文本 + 毛玻璃背景每 2 秒全量重排重绘闪烁
    if (logsEl.textContent !== logsText) logsEl.textContent = logsText;
    document.getElementById("f_ver").textContent = s.version;
    document.getElementById("f_port").textContent = s.status_port;
    if (s.theme === "dark" || s.theme === "light") applyTheme(s.theme, false);
    lastServerUiType = s.ui_type;
    uiColorsLoaded = true;        // 快照已到，此后才允许编辑（saveUiColors 合并依赖它）
    if (!uiColorsPending && !popCtx && JSON.stringify(s.ui_colors || {}) !== JSON.stringify(uiColors)) {
      uiColors = s.ui_colors || {};
      renderColorRows();
    }
    if (s.metrics) latestMetrics = s.metrics;
    if (!uiPendingValue && s.ui_type !== currentUiType) selectUiType(s.ui_type);
    else renderSimCanvases();
    const serSel = document.getElementById("ser_sel");
    if (serSel && !serSel.classList.contains("open") && (force || !serSel.matches(":focus-within"))) {
      const ports = (s.serial_ports || []).slice();
      if (ports.indexOf(s.serial_dev) < 0) ports.unshift(s.serial_dev);
      comboSetOptions(serSel, ports.map(p => ({ value: p, text: p })), s.serial_dev, true);
    }
    const bleSel = document.getElementById("ble_sel");
    if (bleSel) {
      bleSelected = s.ble_selected || "";
      if (!bleSel._options.length) bleComboFill(bleSelected);          // 首次渲染出当前选项
      else if (!bleSel.matches(":focus-within")) comboSetValue(bleSel, bleSelected);
    }

    /* ---- 通道错误按通道并入「串口设置」与「蓝牙连接」卡片 ---- */
    const push = s.push || {};
    const errs = (push.last_error || s.transport_error || "").split("；").filter(Boolean);
    const bleErr = errs.filter(e => e.indexOf("蓝牙:") === 0 || errs.length === 1 && e.indexOf("串口:") !== 0 && !!s.transport_error).join("；");

    // 通道开关：两路可同时启用（串口开关在「串口设置」，蓝牙开关在「蓝牙连接」）
    const tser = document.getElementById("toggle_serial");
    tser.setAttribute("aria-checked", String(!!s.serial_push));
    document.getElementById("toggle_serial_state").textContent =
        s.serial_push ? "推送已开启" : "推送已关闭";
    if (!blPending) {
      const on = s.backlight !== false;
      document.getElementById("toggle_backlight").setAttribute("aria-checked", String(on));
      document.getElementById("toggle_backlight_state").textContent = on ? "背光已开启" : "背光已关闭";
      if (typeof s.backlight_level === "number") blLevel = s.backlight_level;
      const slider = document.getElementById("backlight_level");
      if (document.activeElement !== slider) slider.value = blLevel;
      document.getElementById("backlight_level_val").textContent = blLevel + "%";
      var blCh = s.backlight_channel === "ble" ? "蓝牙 BLE"
          : (s.backlight_channel === "serial" ? "USB 串口" : "");
      var blMode = (typeof s.bl_pin === "number" && s.bl_pin >= 0)
          ? ("GPIO" + s.bl_pin + " PWM 调光")
          : (s.bl_pin === -1 ? "面板亮/熄屏（BLK 直供）" : "BLK 接 GPIO3 可调亮度");
      document.getElementById("bl_hint").textContent =
          blCh ? ("跟随通道：" + blCh + " · " + blMode) : "未启用推送通道 · 请先开启串口或蓝牙";
    }
    const tbl = document.getElementById("toggle_ble");
    if (tbl) {
      tbl.setAttribute("aria-checked", String(!!s.ble_push));
      document.getElementById("toggle_ble_state").textContent = s.ble_push ? "推送已开启" : "推送已关闭";
      const connection = document.getElementById("ble_connection");
      connection.textContent = s.ble_connected ? "已连接" : (s.ble_push ? "连接中" : "未连接");
      connection.className = s.ble_connected ? "v ok" : (s.ble_push ? "v wait" : "v");
      const bls = document.getElementById("ble_link_state");
      if (bleErr && s.ble_push) {
        bls.textContent = bleErr.replace(/^蓝牙:\\s*/, "");
        bls.style.color = "var(--err)";
      } else {
        bls.style.color = "";
        if (s.ble_push) {
          bls.textContent = s.ble_connected ? "Security 1 会话正常，正在加密推送"
              : (s.ble_selected ? "正在连接选定设备，断开后每 2 秒重试"
                                : "尚未选定设备，请扫描后选择");
        } else {
          bls.textContent = "通道已关闭，串口推送不受影响";
        }
      }
      document.getElementById("ble_device_address").textContent =
          s.ble_connected ? (s.ble_address || "已连接")
          : (s.ble_selected || "未选定（请扫描选择）");
    }
    if (s.bluetooth) syncFixButton(s.bluetooth);   // 可修复状态在轮询中也保持按钮可见
  }).catch(err => {
    if (myEpoch === _stateEpoch) {
      const badge = document.getElementById("badge");
      document.getElementById("badge_text").textContent = "无法获取状态";
      badge.className = "infobadge";
    }
  }).finally(_cleanupRefresh);
}
/* ---------------- 数据界面：仿真缩略图即按钮，自适应平铺换行 ---------------- */
var UI_LAYOUT_NAMES = { default: "1", card: "2", bars: "3", dash: "4", eva: "5", d1: "6", d2: "7", tiga: "8", r1: "9", r2: "10", r3: "11" };   // 界面按数字序号 1–11 排列，不显示布局中文名
var currentUiType = "default";
var lastServerUiType = "default";
var uiPendingValue = null;               // 点击切换进行中，避免 2 秒轮询把选中态画回旧值
var latestMetrics = null;                // /api/status 携带的最近一轮真实推送指标
var simReady = false;

function simInputFor(uiType) {
  const base = latestMetrics || {
    ip: "192.168.1.100", name: "fnos", cpu: 32, mem: 45, cputemp: 46,
    uptime: 9 * 86400 + 4 * 3600 + 30 * 60, rx: 7852, tx: 52400,
    ts: Math.floor(Date.now() / 1000)
  };
  return Object.assign({}, base, { uiType: uiType });
}
function renderSimCanvases() {
  if (!simReady || !window.FnfoTftSim) return;
  document.querySelectorAll("#ui_strip .ui-opt").forEach(function (opt) {
    window.FnfoTftSim.drawTftFrameToCanvas(opt.querySelector("canvas"), simInputFor(opt.dataset.value), undefined, simColorsFor(opt.dataset.value));
  });
}
function selectUiType(uiType) {
  if (!UI_LAYOUT_NAMES[uiType]) uiType = "card";
  if (popCtx) closeColorPop();
  currentUiType = uiType;
  document.querySelectorAll("#ui_strip .ui-opt").forEach(function (opt) {
    opt.setAttribute("aria-selected", String(opt.dataset.value === uiType));
  });
  renderColorRows();
}
function requestUiType(uiType) {
  _stateEpoch++;
  uiPendingValue = uiType;
  fetch("/api/ui_type", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ui_type: uiType })
  }).then(r => r.json()).then(resp => {
    uiPendingValue = null;
    if (!resp.ok) {
      toast("设置失败，请查看日志", true);
      selectUiType(lastServerUiType);
    } else {
      lastServerUiType = uiType;
      toast("数据界面已切换并保存");
    }
    refresh();
  }).catch(() => {
    uiPendingValue = null;
    selectUiType(lastServerUiType);
    toast("设置失败：无法连接", true);
  });
}
document.querySelectorAll("#ui_strip .ui-opt").forEach(function (opt) {
  opt.addEventListener("click", function () {
    const v = opt.dataset.value;
    selectUiType(v);
    requestUiType(v);
  });
});
document.getElementById("ui_strip").addEventListener("keydown", function (e) {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  const keys = Object.keys(UI_LAYOUT_NAMES);
  const idx = (keys.indexOf(currentUiType) + (e.key === "ArrowRight" ? 1 : -1) + keys.length) % keys.length;
  const next = keys[idx];
  e.preventDefault();
  selectUiType(next);
  requestUiType(next);
  const el = document.querySelector('#ui_strip .ui-opt[data-value="' + next + '"]');
  if (el) el.focus();
});
/* ---------------- 数据界面配色（DIY）：与 /api/ui_colors 对账 ---------------- */
var UI_COLOR_LABELS = {
  default: { bg: "背景", text: "文字", line: "分隔线" },
  card: { head: "顶栏", foot: "页脚", text: "顶栏/页脚文字", mid: "中间", div: "竖直中缝", label: "CPU/内存文字", cpu: "CPU值", mem: "内存值" },
  bars: { head: "顶栏", foot: "页脚", text: "顶栏/页脚文字", mid: "中间", track: "进度条右半部分", label: "CPU/内存/温度文字", cpu: "CPU进度条", membar: "内存进度条", temp: "温度值", net: "上传/下载" },
  dash: { bg: "背景", accent: "进度条颜色", value: "CPU/内存值", label: "CPU/内存文字", net: "上传/下载", time: "时钟", name: "设备名/IP", track: "进度条右半部分" },
  eva: { bg: "背景", panel: "底部状态条", purple: "顶栏/分隔线紫", lime: "翠绿强调", orange: "暖橙强调", text: "文字/数值/IP", dim: "暗槽/中缝" },
  d1: { bg: "背景", panel: "底部信息条", cyan: "内框/进度条", label: "CPU/MEM 标签", text: "文字/数值/IP", dim: "轨道/分隔线" },
  d2: { bg: "背景", panel: "IP 卡片底色", pink: "品牌粉/CPU", cyan: "信号青/内存", label: "柱顶标签", text: "时钟/IP/温度", track: "暗槽/分隔线" },
  tiga: { bg: "深空背景", panel: "底部信息条", red: "赤红CPU光条", purple: "蓝紫MEM光条", text: "银白文字", track: "暗轨道/分隔线" },
  r1: { bg: "深墨背景", panel: "磁贴底色", accent: "CPU/主强调", mint: "MEM薄荷", text: "文字/IP/百分比", muted: "标签/时钟/网速", track: "胶囊暗槽" },
  r2: { bg: "米白底/顶栏字", head: "橄榄顶栏", dot: "朱红圆点/超载", text: "标签/IP/百分比", meter: "计量格色", track: "空槽/细线", muted: "温度/网速" },
  r3: { paper: "宣纸底/印阴文", ink: "墨色文字/IP", azure: "天青细格/数值", seal: "朱砂印章", muted: "标签/时钟/温度", track: "空细格", line: "装裱框线" }
};
var uiColors = {};                // 服务器快照（覆盖集）
var uiColorsEdit = {};            // 编辑中本地态 {layout:{key:hex}}（优先于快照显示）
var uiColorsPending = false;      // 保存进行中：轮询不得用快照覆盖编辑态
var uiColorsLoaded = false;       // 首次快照到达前禁止编辑（否则合并保存会丢已存配色）
var uiColorsSaveTimer = null;

function simColorsFor(uiType) {
  var edit = uiColorsEdit[uiType] || uiColors[uiType];
  return (edit && Object.keys(edit).length) ? edit : undefined;
}
function renderColorRows() {
  if (!window.FnfoTftSim || !window.FnfoTftSim.UI_COLOR_DEFAULTS) return;
  var layout = currentUiType;
  var defs = window.FnfoTftSim.UI_COLOR_DEFAULTS[layout];
  var eff = Object.assign({}, defs, uiColors[layout] || {}, uiColorsEdit[layout] || {});
  var wrap = document.getElementById("ui_color_rows");
  wrap.textContent = "";
  Object.keys(defs).forEach(function (key) {
    var custom = eff[key].toUpperCase() !== defs[key].toUpperCase();
    var row = document.createElement("div");
    row.className = "ui-color-row";
    row.dataset.key = key;
    row.dataset.layout = layout;
    var swatch = document.createElement("button");
    swatch.type = "button";
    swatch.className = "ui-color-swatch";
    swatch.style.background = eff[key];
    swatch.setAttribute("aria-label", "更换" + (UI_COLOR_LABELS[layout][key] || key));
    swatch.addEventListener("click", function () { openColorPop(row); });
    row.appendChild(swatch);
    var name = document.createElement("span");
    name.className = "ui-color-name";
    name.textContent = UI_COLOR_LABELS[layout][key] || key;
    row.appendChild(name);
    var hex = document.createElement("code");
    hex.className = "ui-color-hex";
    hex.textContent = eff[key].toUpperCase();
    row.appendChild(hex);
    if (custom) {
      var revert = document.createElement("button");
      revert.type = "button";
      revert.className = "btn ui-color-revert";
      revert.textContent = "恢复";
      revert.addEventListener("click", function () { onUiColorRevert(layout, key); });
      row.appendChild(revert);
    }
    wrap.appendChild(row);
  });
  document.getElementById("ui_colors_title").textContent = "配色 · " + UI_LAYOUT_NAMES[layout];
}
function paintRowColor(row, value) {   // 仅更新行内色块与 hex 文本，不重建行（弹窗拖动时行引用必须保持稳定）
  row.querySelector(".ui-color-swatch").style.background = value;
  row.querySelector(".ui-color-hex").textContent = value.toUpperCase();
}
function scheduleUiColorsSave(layout) {
  clearTimeout(uiColorsSaveTimer);
  uiColorsSaveTimer = setTimeout(function () { saveUiColors(layout); }, 300);
}
function onUiColorInput(row, value) {
  var layout = row.dataset.layout, key = row.dataset.key;
  if (!uiColorsEdit[layout]) uiColorsEdit[layout] = {};
  uiColorsEdit[layout][key] = value.toUpperCase();
  paintRowColor(row, value);
  if (!row.querySelector(".ui-color-revert")) renderColorRows();   // 补「恢复」按钮
  scheduleUiColorsSave(layout);
  renderSimCanvases();
}
function onUiColorRevert(layout, key) {
  if (popCtx) closeColorPop();
  if (uiColorsEdit[layout]) delete uiColorsEdit[layout][key];
  else if (uiColors[layout]) { delete uiColors[layout][key]; saveUiColors(layout); }
  renderColorRows(); renderSimCanvases();
}
/* ---------------- 自定义取色弹窗：SV 色板 + 色相条 + 底部 HEX（默认聚焦） ----------------
 * 原生 <input type=color> 的弹窗形态由浏览器控制、页面无法指定默认模式，
 * 故自绘弹窗；HEX 输入固定在底部，打开即聚焦全选，回车/完成/点击外部/Esc 关闭。 */
var uiColorPopEl = null, popCtx = null;

function hexToRgb6(hex) {
  if (!/^#[0-9A-Fa-f]{6}$/.test(hex || "")) return null;
  return [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];
}
function rgbToHex2(r, g, b) {
  return "#" + [r, g, b].map(function (x) { return ("0" + x.toString(16)).slice(-2); }).join("").toUpperCase();
}
function hsvToRgb(h, s, v) {
  h = ((h % 360) + 360) % 360;
  var c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c, r = 0, g = 0, b = 0;
  if (h < 60) { r = c; g = x; }
  else if (h < 120) { r = x; g = c; }
  else if (h < 180) { g = c; b = x; }
  else if (h < 240) { g = x; b = c; }
  else if (h < 300) { r = x; b = c; }
  else { r = c; b = x; }
  return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
}
function rgbToHsv(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  var mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, h = 0;
  if (d) {
    if (mx === r) h = 60 * (((g - b) / d) % 6);
    else if (mx === g) h = 60 * ((b - r) / d + 2);
    else h = 60 * ((r - g) / d + 4);
  }
  if (h < 0) h += 360;
  return [h, mx ? d / mx : 0, mx];
}
function ensureColorPop() {
  if (uiColorPopEl) return uiColorPopEl;
  var el = document.createElement("div");
  el.className = "ui-color-pop";
  el.innerHTML =
    '<div class="ui-color-sv"><div class="ui-color-cursor"></div></div>' +
    '<div class="ui-color-hue"><div class="ui-color-hcursor"></div></div>' +
    '<div class="ui-color-hexrow">' +
      '<input class="ui-color-hexin" spellcheck="false" maxlength="7" aria-label="HEX 色值">' +
      '<span class="ui-color-final"></span>' +
      '<button type="button" class="btn ui-color-done">完成</button>' +
    '</div>';
  document.body.appendChild(el);
  var sv = el.querySelector(".ui-color-sv"), hue = el.querySelector(".ui-color-hue"),
      hexin = el.querySelector(".ui-color-hexin");
  function dragOn(target, fn) {
    target.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      if (document.activeElement && document.activeElement.classList
          && document.activeElement.classList.contains("ui-color-hexin"))
        document.activeElement.blur();      // 拖色板前释放 HEX 框焦点，刷新时回写新值
      fn(e);
      var mv = function (ev) { fn(ev); }, up = function () {
        window.removeEventListener("pointermove", mv);
        window.removeEventListener("pointerup", up);
      };
      window.addEventListener("pointermove", mv);
      window.addEventListener("pointerup", up);
    });
  }
  dragOn(sv, function (e) {
    var r = sv.getBoundingClientRect();
    popCtx.s = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    popCtx.v = 1 - Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));
    popCtx.dirty = true;
    refreshPop();
  });
  dragOn(hue, function (e) {
    var r = hue.getBoundingClientRect();
    popCtx.h = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * 360;
    popCtx.dirty = true;
    refreshPop();
  });
  hexin.addEventListener("input", function () {
    var v = hexin.value.trim();
    if (v && v[0] !== "#") v = "#" + v;
    var rgb = hexToRgb6(v);
    if (rgb) {
      hexin.classList.remove("bad");
      var hsv = rgbToHsv(rgb[0], rgb[1], rgb[2]);
      popCtx.h = hsv[0]; popCtx.s = hsv[1]; popCtx.v = hsv[2];
      popCtx.dirty = true;
      refreshPop(true);
    } else {
      hexin.classList.add("bad");
    }
  });
  hexin.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); closeColorPop(); }
  });
  el.querySelector(".ui-color-done").addEventListener("click", function () { closeColorPop(); });
  document.addEventListener("pointerdown", function (e) {
    if (!popCtx) return;
    if (uiColorPopEl.contains(e.target)) return;
    if (e.target.closest && e.target.closest(".ui-color-swatch")) return;  // 点其它色块 = 换目标
    closeColorPop();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && popCtx) closeColorPop();
  });
  uiColorPopEl = el;
  return el;
}
function refreshPop(fromHex) {   // fromHex: 由 HEX 输入触发时不要回写输入框本身
  if (!popCtx) return;
  var el = uiColorPopEl;
  var rgb = hsvToRgb(popCtx.h, popCtx.s, popCtx.v), hex = rgbToHex2(rgb[0], rgb[1], rgb[2]);
  var hueRgb = rgbToHex2.apply(null, hsvToRgb(popCtx.h, 1, 1));
  var sv = el.querySelector(".ui-color-sv");
  sv.style.background = "linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, " + hueRgb + ")";
  sv.querySelector(".ui-color-cursor").style.left = (popCtx.s * 100) + "%";
  sv.querySelector(".ui-color-cursor").style.top = ((1 - popCtx.v) * 100) + "%";
  el.querySelector(".ui-color-hcursor").style.left = (popCtx.h / 360 * 100) + "%";
  el.querySelector(".ui-color-final").style.background = hex;
  var hexin = el.querySelector(".ui-color-hexin");
  if (!fromHex && document.activeElement !== hexin) hexin.value = hex;
  if (!popCtx.dirty) return;      // 打开时的初始渲染只画弹窗本身，不触发保存
  // 行元素可能被保存回调重建过，每次按 (layout,key) 现查，绝不缓存引用
  var row = document.querySelector('.ui-color-row[data-layout="' + popCtx.layout + '"][data-key="' + popCtx.key + '"]');
  if (!row) return;
  var layout = popCtx.layout, key = popCtx.key;
  if (!uiColorsEdit[layout]) uiColorsEdit[layout] = {};
  uiColorsEdit[layout][key] = hex;
  paintRowColor(row, hex);
  scheduleUiColorsSave(layout);
  renderSimCanvases();
}
function openColorPop(row) {
  if (!uiColorsLoaded) {          // 首次快照未到达时不允许编辑，先拉取后再点
    refresh();
    return;
  }
  var el = ensureColorPop();
  var layout = row.dataset.layout, key = row.dataset.key;
  var defs = window.FnfoTftSim.UI_COLOR_DEFAULTS[layout];
  var eff = Object.assign({}, defs, uiColors[layout] || {}, uiColorsEdit[layout] || {});
  var rgb = hexToRgb6(eff[key]) || [255, 0, 0];
  var hsv = rgbToHsv(rgb[0], rgb[1], rgb[2]);
  popCtx = { layout: layout, key: key, h: hsv[0], s: hsv[1], v: hsv[2], dirty: false };
  el.classList.add("open");
  var rect = row.querySelector(".ui-color-swatch").getBoundingClientRect();
  var w = el.offsetWidth, hgt = el.offsetHeight;
  var left = Math.min(Math.max(6, rect.left), window.innerWidth - w - 6);
  var top = rect.bottom + 6;
  if (top + hgt > window.innerHeight - 6) top = Math.max(6, rect.top - hgt - 6);
  el.style.left = left + "px";
  el.style.top = top + "px";
  var hexin = el.querySelector(".ui-color-hexin");
  hexin.classList.remove("bad");
  refreshPop();
  hexin.value = rgbToHex2(rgb[0], rgb[1], rgb[2]);
  setTimeout(function () { hexin.focus(); hexin.select(); }, 0);   // 底部 HEX 默认聚焦全选
}
function closeColorPop() {
  if (!uiColorPopEl) return;
  uiColorPopEl.classList.remove("open");
  popCtx = null;
  renderColorRows();             // 关闭时同步「恢复」按钮等行结构
  renderSimCanvases();
}
function saveUiColors(layout) {
  _stateEpoch++;
  uiColorsPending = true;
  // 全量语义：服务端整布局替换，所以客户端必须把「已保存覆盖 + 编辑中改动」合并后提交，
  // 否则后改的颜色会清掉同布局先改的颜色
  var merged = Object.assign({}, (uiColors && uiColors[layout]) || {}, uiColorsEdit[layout] || {});
  fetch("/api/ui_colors", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ui_type: layout, colors: merged })
  }).then(function (r) { return r.json(); }).then(function (resp) {
    uiColorsPending = false;
    if (!resp.ok) { toast("配色保存失败：" + (resp.error || ""), true); return; }
    uiColors = resp.ui_colors || {};
    delete uiColorsEdit[layout];
    if (!popCtx) renderColorRows();   // 取色弹窗打开期间不重建行，避免干扰编辑
    renderSimCanvases();
  }).catch(function () {
    uiColorsPending = false;
    toast("配色保存失败：无法连接", true);
  });
}
function requestUiColorsReset(all) {
  _stateEpoch++;
  uiColorsPending = true;
  fetch("/api/ui_colors", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(all ? { reset_all: true } : { ui_type: currentUiType, colors: {} })
  }).then(function (r) { return r.json(); }).then(function (resp) {
    uiColorsPending = false;
    if (!resp.ok) { toast("重置失败：" + (resp.error || ""), true); return; }
    uiColors = resp.ui_colors || {};
    uiColorsEdit = {};
    renderColorRows(); renderSimCanvases();
    toast("当前布局配色已重置为默认");
  }).catch(function () { uiColorsPending = false; toast("重置失败：无法连接", true); });
}
document.getElementById("ui_colors_reset_layout").addEventListener("click", function () { requestUiColorsReset(false); });
function initTftSim() {
  if (simReady || !window.FnfoTftSim) return;
  window.FnfoTftSim.preloadTftFonts();
  simReady = true;
  selectUiType(currentUiType);
}
if (window.FnfoTftSim) initTftSim();
else window.addEventListener("load", initTftSim);

refresh();
setInterval(refresh, 2000);
document.getElementById("ser_sel").addEventListener("combo:change", function (e) {
  _stateEpoch++;
  fetch("/api/serial_dev", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ serial_dev: e.detail.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) toast("串口设置失败，请查看日志", true);
    else toast("串口已切换，正在重新打开…");
    refresh();
  }).catch(() => { toast("设置失败：无法连接", true); });
});
document.getElementById("ser_refresh").onclick = function () {
  const btn = this;
  btn.disabled = true;
  refresh(true).finally(() => { btn.disabled = false; });
};

/* ---------------- 蓝牙目标设备：扫描 + 手动选定（不自动连接扫描结果） ---------------- */
var bleDevices = [];                     // 最近一次 /api/ble_scan 结果（前端缓存，2 秒轮询不重扫）
var bleSelected = "";                    // 最近快照里的选定值（扫描后回填下拉用）
function bleComboFill(sel) {
  const opts = (bleDevices || []).map(function (d) {
    const rssi = (d.rssi && d.rssi !== -200) ? "，" + d.rssi + "dBm" : "";
    return { value: d.address,
             text: d.name ? d.name + "（" + d.address + rssi + "）" : d.address + rssi };
  });
  const known = sel && opts.some(o => o.value === sel);
  if (sel && !known) opts.unshift({ value: sel, text: sel + "（已保存）" });
  // 占位项（非自动发现）：选定前空值必须始终在选项里，否则 comboSetOptions 会
  // 自动回退到第一台扫描结果并触发选择请求，等于替用户自动连接
  if (!known) opts.push({ value: "", text: bleDevices.length ? "未选定（请从列表选择）" : "未选定（请扫描设备）" });
  comboSetOptions(document.getElementById("ble_sel"), opts, sel || "");
}
document.getElementById("ble_sel").addEventListener("combo:change", function (e) {
  if (!e.detail.value) return;           // 占位项（未选定）：不发起请求，等用户扫描后自选
  _stateEpoch++;
  fetch("/api/ble_device", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ble_device: e.detail.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) toast("蓝牙设备设置失败，请查看日志", true);
    else toast("已选定蓝牙设备，正在重新连接…");
    refresh();
  }).catch(() => { toast("设置失败：无法连接", true); });
});
document.getElementById("ble_refresh").onclick = async function () {
  const btn = this;
  btn.disabled = true;
  btn.textContent = "扫描中…";
  try {
    const r = await fetch("/api/ble_scan", { method: "POST" });
    const data = await r.json();
    if (!data.ok) { toast(data.error || "扫描失败", true); return; }
    bleDevices = data.devices || [];
    bleComboFill(bleSelected);
    toast(data.cached ? "已使用最近扫描结果（5 秒内）"
                      : "扫描完成，发现 " + bleDevices.length + " 台 Fnfo 设备");
  } catch (e) { toast("扫描失败：" + e.message, true); }
  finally { btn.disabled = false; btn.textContent = "扫描设备"; }
};

/* ---------------- 通道开关与蓝牙环境 ---------------- */
async function apiPost(path, body) {
  _stateEpoch++;
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok || !data.ok) throw new Error(data.error || "请求失败");
  return data;
}
function renderBtEnv(r) {
  const env = document.getElementById("ble_env");
  if (r.available && (r.adapters || []).length) {
    env.textContent = "蓝牙可用：" + r.adapters.map(a =>
        a.name + "（" + a.address + "，" + (a.note || (a.powered ? "已开启" : "已关闭")) + "）").join("、");
  } else {
    env.textContent = "蓝牙不可用：" + (r.error || "未知原因") + "（USB 串口通道不受影响）";
  }
  syncFixButton(r);
}
function syncFixButton(bt) {
  const fixBtn = document.getElementById("ble_fix");
  if (!fixBtn || fixBtn.disabled) return;
  const fx = bt && bt.fix;
  fixBtn.style.display = fx ? "" : "none";
  if (fx) fixBtn.textContent = "一键修复：" + fx.label;
}
document.getElementById("ble_check").onclick = async function () {
  const btn = this; btn.disabled = true;
  try {
    const r = await fetch("/api/bluetooth").then(r => r.json());
    renderBtEnv(r);
  } catch (e) { document.getElementById("ble_env").textContent = "无法获取蓝牙环境：" + e.message; }
  btn.disabled = false;
};
document.getElementById("ble_fix").onclick = async function () {
  const btn = this; const env = document.getElementById("ble_env");
  if (!confirm("将对系统执行蓝牙修复动作（安装/启动 bluez 服务、加载驱动模块、解除 rfkill 阻断或适配器上电），继续？")) return;
  btn.disabled = true;
  const old = btn.textContent;
  btn.textContent = "修复中…（需安装 bluez 时可能要几分钟）";
  try {
    _stateEpoch++;
    const r = await fetch("/api/ble_fix", { method: "POST" }).then(r => r.json());
    if (r && r.error && !r.snapshot) {
      env.textContent = "修复未执行：" + r.error;
    } else if (r && r.snapshot) {
      renderBtEnv(r.snapshot);
      env.textContent = "修复后重检 → " + env.textContent;
      if (r.snapshot.available) toast("修复成功，蓝牙已可用");
      else toast(r.ok ? "修复动作已执行，蓝牙仍不可用" : "修复存在失败项，详情见 bridge.log", true);
    } else {
      toast("修复动作已执行");
    }
    refresh();
  } catch (e) { env.textContent = "修复请求失败：" + e.message; }
  btn.textContent = old;
  btn.disabled = false;
};
async function setChannel(channel, on) {
  const id = channel === "serial" ? "toggle_serial" : "toggle_ble";
  const toggle = document.getElementById(id);
  const stateEl = document.getElementById(id + "_state");
  const prev = toggle.getAttribute("aria-checked") === "true";
  // 乐观更新：点击立即翻转开关（后端 /api/transport 也已改为立即置位，
  // 轮询回显与前端一致，不会再画回旧状态）；仅请求失败时回弹
  toggle.setAttribute("aria-checked", String(on));
  stateEl.textContent = on ? "推送已开启" : "推送已关闭";
  const body = {};
  body[channel] = on;
  try {
    await apiPost("/api/transport", body);
    toast("通道开关已生效");
    refresh();
  } catch (e) {
    toggle.setAttribute("aria-checked", String(prev));
    stateEl.textContent = prev ? "推送已开启" : "推送已关闭";
    toast(e.message, true);
  }
}
document.getElementById("toggle_serial").onclick = function () {
  setChannel("serial", document.getElementById("toggle_serial").getAttribute("aria-checked") !== "true");
};
document.getElementById("toggle_ble").onclick = function () {
  setChannel("ble", document.getElementById("toggle_ble").getAttribute("aria-checked") !== "true");
};
async function setBacklight(on, level, quiet) {
  if (blPending) {
    // 蓝牙往返比串口慢：拖动中的滑块请求合并保留最后一档，当前请求结束后补发，避免丢最终值
    if (quiet) blQueued = { on: on, level: level };
    return;
  }
  const toggle = document.getElementById("toggle_backlight");
  const stateEl = document.getElementById("toggle_backlight_state");
  const prev = toggle.getAttribute("aria-checked") === "true";
  blPending = true;
  toggle.disabled = true;
  toggle.setAttribute("aria-checked", String(on));
  stateEl.textContent = on ? "背光已开启" : "背光已关闭";
  try {
    const r = await apiPost("/api/backlight", { on: on, level: level });
    if (typeof r.level === "number") blLevel = r.level;
    document.getElementById("backlight_level").value = blLevel;
    document.getElementById("backlight_level_val").textContent = blLevel + "%";
    if (!quiet) toast(on ? "屏幕背光已开启" : "屏幕背光已关闭");
  } catch (e) {
    toggle.setAttribute("aria-checked", String(prev));
    stateEl.textContent = prev ? "背光已开启" : "背光已关闭";
    toast(e.message, true);
  } finally {
    blPending = false;
    toggle.disabled = false;
    if (blQueued) {
      const next = blQueued;
      blQueued = null;
      setBacklight(next.on, next.level, true);
    } else {
      refresh();
    }
  }
}
document.getElementById("toggle_backlight").onclick = function () {
  setBacklight(document.getElementById("toggle_backlight").getAttribute("aria-checked") !== "true", blLevel, false);
};
document.getElementById("backlight_level").addEventListener("input", function () {
  const lv = parseInt(this.value, 10);
  blLevel = lv;
  document.getElementById("backlight_level_val").textContent = lv + "%";
  clearTimeout(blTimer);
  blTimer = setTimeout(function () { setBacklight(true, lv, true); }, 160);
});
</script>
</body>
</html>
"""

def detect_ports():
    """列出串口设备：/dev/ttyACM*、/dev/ttyUSB*，以及不与二者重复的 /dev/serial/by-id/*。
    by-id 下的符号链接通常指向同一个 tty 设备（如 ESP32 的 USB JTAG/Serial 调试单元
    会同时枚举出 /dev/ttyACM0 和一条很长的 by-id 路径），同设备时只保留短路径。
    Windows（PC 版）用 pyserial 枚举 COM 口。"""
    if os.name == "nt" and _PYSERIAL:
        return sorted({p.device for p in _serial_list_ports.comports()})
    ports = sorted(set(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")))
    covered = {os.path.realpath(p) for p in ports}
    for p in sorted(glob.glob("/dev/serial/by-id/*")):
        if os.path.realpath(p) not in covered:
            ports.append(p)
    return ports

def snapshot():
    with LOG_LOCK:
        logs = list(LOG_RING)
    now = time.time()
    return {
        "serial_dev": STATE["serial_dev"],
        "serial_open": STATE["serial_open"],
        "serial_error": STATE["serial_error"],
        "tx_total": STATE["tx_total"],
        "tx_last_time": STATE["tx_last_time"],
        "tx_last_line": STATE["tx_last_line"],
        "metrics": STATE.get("metrics"),
        "started_at": STATE["started_at"],
        "process_uptime": int(now - STATE["started_at"]),
        "version": VERSION,
        "push_interval": PUSH_INTERVAL,
        "status_port": STATUS_PORT,
        "ui_type": UI_TYPE,
        "ui_colors": UI_COLORS_CFG,
        "theme": THEME,
        "serial_ports": detect_ports(),
        "now": now,
        # 状态页只展示最近 300 行尾部日志：减少轮询载荷与大段 DOM 重排开销
        "logs": logs[-300:],
        "transport": STATE["transport"],
        "transport_error": STATE["transport_error"],
        "serial_push": bool(STATE["serial_push"]),
        "backlight": bool(STATE["backlight"]),
        "backlight_level": int(STATE.get("backlight_level", 100)),
        "bl_pin": STATE.get("bl_pin"),
        "backlight_channel": backlight_channel(),
        "ble_push": bool(STATE["ble_push"]),
        "ble_connected": bool(STATE.get("ble_connected")),
        "push": dict(STATE["push"]),
        # ble_selected：状态页选定的目标设备（空串 = 尚未选定，BLE 线程待机不连接）；
        # ble_address：当前 BLE 线程实际连接的地址（未连接时为空），供「蓝牙连接」卡对照展示
        "ble_selected": BLE_DEVICE_ADDR,
        "ble_address": STATE.get("ble_address") or "",
    }

# ---------------------------------------------------------------- HTTP 公共助手
class _PayloadTooLarge(Exception):
    pass


SECRET_KEYS = {"password", "pop", "token"}


def _strip_secrets(obj):
    """公开 JSON 兜底脱敏：递归剔除任何名为 password/pop/token 的键。"""
    if isinstance(obj, dict):
        return {k: _strip_secrets(v) for k, v in obj.items()
                if str(k).lower() not in SECRET_KEYS}
    if isinstance(obj, list):
        return [_strip_secrets(v) for v in obj]
    return obj


def same_origin(handler):
    """写状态接口的同源校验：第三方站点发起的跨站请求一律拒绝。
    UI 确认对话框只是体验层，不能替代服务端校验（规格 6.1）。

    Sec-Fetch-Site 是浏览器强制附加的 forbidden header，页面 JS 无法伪造，可信：
    - cross-site（另一站点页面发起的 CSRF）→ 拒绝；
    - same-origin / same-site / none → 放行。same-site 覆盖 fnOS 主站（如 :5666）
      以新标签/链接打开本应用（:8964，同站不同端口）的访问形态，不是跨站攻击；
    - 经网关反代 / HTTPS 中继打开时浏览器视角仍是 same-origin，同样放行。
    旧客户端（老 WebView 等）不带 Sec-Fetch-Site，退回 Origin 对比：
    与 X-Forwarded-Host（反代场景）或 Host 比较 hostname，忽略 scheme 与端口。"""
    fetch_site = handler.headers.get("Sec-Fetch-Site", "").strip().lower()
    if fetch_site:
        return fetch_site != "cross-site"
    origin = handler.headers.get("Origin", "")
    if not origin:
        return True
    try:
        parsed = urllib.parse.urlsplit(origin)
    except ValueError:
        return False
    origin_host = (parsed.hostname or "").lower()
    if not origin_host:
        return False
    for header in ("X-Forwarded-Host", "Host"):
        # X-Forwarded-Host 允许逗号分隔的代理链，取每一项比对
        for host in handler.headers.get(header, "").split(","):
            host = host.strip()
            if not host:
                continue
            try:
                host_name = urllib.parse.urlsplit("//" + host).hostname
            except ValueError:
                continue
            if host_name and host_name.lower() == origin_host:
                return True
    return False


_BT_CACHE = {"t": 0.0, "info": None}
_BT_CACHE_LOCK = threading.Lock()         # 保护 _BT_CACHE 读写
_BT_STATE_LOCK = threading.Lock()         # 保护后台预检线程单飞状态
_BT_TASK = {"thread": None, "event": None}
_BT_LOG_SIG = {"sig": None}               # 只在预检结论变化时记一次日志，不随轮询刷屏
_BT_CACHE_TTL_OK = 5.0                    # 蓝牙可用：缓存 5 秒
_BT_CACHE_TTL_BAD = 30.0                  # 无硬件/服务未运行等不可用状态：缓存 30 秒（负缓存）
_BLE_FIX_LOCK = threading.Lock()          # 一键修复同时只允许一个任务


def _bt_ttl(info):
    return _BT_CACHE_TTL_OK if (info and info.get("available")) else _BT_CACHE_TTL_BAD


def _bt_cache_info():
    with _BT_CACHE_LOCK:
        return _BT_CACHE["info"], _BT_CACHE["t"]


def _bt_worker_main(done):
    try:
        t0 = time.monotonic()
        try:
            info = ble_worker.preflight()
        except Exception as exc:
            info = {"available": False, "adapters": [],
                    "error": f"蓝牙预检异常：{type(exc).__name__}: {exc}"}
        dt_ms = round((time.monotonic() - t0) * 1000, 1)
        with _BT_CACHE_LOCK:
            _BT_CACHE["info"] = info
            _BT_CACHE["t"] = time.time()    # 完成后才刷新时间戳，期间其他线程仍读旧缓存
        sig = (bool(info.get("available")), info.get("hardware"),
               (info.get("error") or "")[:100], len(info.get("adapters") or []))
        if sig != _BT_LOG_SIG["sig"] or dt_ms > 2000:
            _BT_LOG_SIG["sig"] = sig
            log(f"蓝牙环境预检: hardware={info.get('hardware')} 可用={info.get('available')} "
                f"耗时={dt_ms}ms 适配器={len(info.get('adapters') or [])} 说明={info.get('error') or '正常'}"
                + ("（后台异步完成，未阻塞状态接口）" if dt_ms > 2000 else ""))
    finally:
        with _BT_STATE_LOCK:
            # 先在锁内注销运行中的任务，再置位完成 Event，杜绝「done 已置位但线程仍显示 alive」的竞态
            if _BT_TASK["thread"] is threading.current_thread():
                _BT_TASK["thread"] = None
                _BT_TASK["event"] = None
        done.set()


def _bt_start_bg_refresh():
    """启动或复用唯一的后台预检线程（单飞），立即返回其完成 Event，不阻塞调用线程。"""
    with _BT_STATE_LOCK:
        t = _BT_TASK["thread"]
        if t is not None:
            return _BT_TASK["event"]
        done = threading.Event()
        t = threading.Thread(target=_bt_worker_main, args=(done,), daemon=True)
        _BT_TASK["thread"] = t
        _BT_TASK["event"] = done
        t.start()
        return done


def bluetooth_snapshot(force=False, wait=False, timeout=8.0):
    """蓝牙环境快照：
    - /api/status 默认调用（force=False, wait=False）：永不阻塞在 D-Bus 预检上，
      缓存新鲜直接返回；过期或首次访问立即触发单个后台刷新线程并马上返回现有/占位结果。
    - 手动「检测蓝牙环境」与一键修复（force=True, wait=True）：请求后台刷新并最多等待 timeout 秒，
      复用已在运行的任务，绝不并发跑多个预检。
    """
    if ble_worker is None:
        return {"available": False, "adapters": [],
                "error": f"蓝牙模块不可用（{BLE_IMPORT_ERROR}）"}
    info, ts = _bt_cache_info()
    now = time.time()
    fresh = info is not None and (now - ts) < _bt_ttl(info)
    if not force and fresh:
        return dict(info)
    if force or info is None or not fresh:
        done = _bt_start_bg_refresh()
        if wait:
            done.wait(timeout=timeout)
            info, _ = _bt_cache_info()     # 等待结束后必须重新读取最新缓存
        elif info is None:
            done.wait(timeout=0.05)         # 首次无缓存最多宽限 50ms，此后严格非阻塞
            info, _ = _bt_cache_info()
    if info is None:
        # 进程刚启动、后台首次预检尚未返回时的瞬时占位（下轮轮询即可拿到真实结果）
        return {"available": False, "adapters": [], "error": "", "hardware": "unknown", "pending": True}
    return dict(info)


class StatusHandler(BaseHTTPRequestHandler):
    # ---- 统一请求 / 响应助手 ----
    def send_json(self, status, payload):
        body = json.dumps(_strip_secrets(payload), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self, limit=4096):
        """读取 JSON body：Content-Length 超 4KB 抛 _PayloadTooLarge，只接受 dict。"""
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return {}
        if length > limit:
            raise _PayloadTooLarge
        try:
            body = json.loads(self.rfile.read(min(length, limit)) or b"{}")
        except (ValueError, TypeError, json.JSONDecodeError):
            return {}
        return body if isinstance(body, dict) else {}

    def route_path(self):
        return urllib.parse.urlsplit(self.path).path.rstrip("/") or "/"

    # ---- GET ----
    def do_GET(self):
        path = self.route_path()
        if path in ("/", "/index.html"):
            page = (STATUS_PAGE
                    .replace("__DEFAULT_THEME__", THEME if THEME in ("dark", "light") else "auto")
                    .replace("__APP_VARIANT__", "pc" if getattr(sys, "frozen", False) else "fpk"))
            body = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/tft_sim.js":
            if tft_sim is None:
                self.send_json(404, {"ok": False, "error": "not_found"})
                return
            body = tft_sim.sim_screen_js().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/status":
            snap = snapshot()
            snap["bluetooth"] = bluetooth_snapshot()
            self.send_json(200, snap)
        elif path == "/api/bluetooth":
            self.send_json(200, {"ok": True, **bluetooth_snapshot(force=True, wait=True, timeout=8.0)})
        else:
            self.send_json(404, {"ok": False, "error": "not_found"})

    # ---- POST ----
    def do_POST(self):
        # 所有写状态 API 先过同源校验：跨站一律 403
        if not same_origin(self):
            self.send_json(403, {"ok": False, "error": "跨站请求已拒绝"})
            return
        path = self.route_path()
        try:
            if path == "/api/ui_type":
                body = self.read_json()
                ok = set_ui_type(body.get("ui_type", ""))
                self.send_json(200 if ok else 400, {"ok": ok, "ui_type": body.get("ui_type", "")})
            elif path == "/api/ui_colors":
                body = self.read_json()
                ok, err = set_ui_colors(body)
                self.send_json(200 if ok else 400,
                               {"ok": ok, "error": err, "ui_colors": UI_COLORS_CFG})
            elif path == "/api/serial_dev":
                body = self.read_json()
                ok = set_serial_dev(body.get("serial_dev", ""))
                self.send_json(200 if ok else 400, {"ok": ok, "serial_dev": body.get("serial_dev", "")})
            elif path == "/api/ble_device":
                body = self.read_json()
                ok = set_ble_device(body.get("ble_device", ""))
                self.send_json(200 if ok else 400, {"ok": ok, "ble_device": body.get("ble_device", "")})
            elif path == "/api/ble_scan":
                self.handle_ble_scan()
            elif path == "/api/ble_fix":
                self.handle_ble_fix()
            elif path == "/api/theme":
                body = self.read_json()
                ok = set_theme(body.get("theme", ""))
                self.send_json(200 if ok else 400, {"ok": ok, "theme": body.get("theme", "")})
            elif path == "/api/transport":
                self.handle_transport()
            elif path == "/api/backlight":
                self.handle_backlight()
            elif path == "/api/screenshot":
                self.handle_screenshot()
            elif path == "/api/activate":
                # 重复双击 exe 时由单实例检测调用：唤醒已收起到托盘的窗口
                if _WINDOW_ACTIVATOR is not None:
                    try:
                        threading.Thread(target=_WINDOW_ACTIVATOR, daemon=True).start()
                    except Exception:
                        pass
                    self.send_json(200, {"ok": True, "window": True})
                else:
                    self.send_json(200, {"ok": True, "window": False})
            else:
                self.send_json(404, {"ok": False, "error": "not_found"})
        except _PayloadTooLarge:
            self.send_json(413, {"ok": False, "error": "请求体过大"})

    # ---- 接口处理函数 ----
    def handle_transport(self):
        """通道开关：{"serial":bool,"ble":bool}（可同时开启）。"""
        body = self.read_json()
        targets = {}
        for ch in ("serial", "ble"):
            if ch in body:
                if not isinstance(body[ch], bool):
                    self.send_json(400, {"ok": False, "error": f"{ch} 必须为 true/false"})
                    return
                targets[ch] = body[ch]
        if not targets:
            self.send_json(400, {"ok": False, "error": "参数必须为 serial/ble 布尔"})
            return
        for ch, on in targets.items():
            if not set_channel(ch, on):
                error = f"{ch} 通道开关失败"
                if ch == "ble" and on and ble_worker is None:
                    error += f"（蓝牙模块不可用：{BLE_IMPORT_ERROR}）"
                self.send_json(400, {"ok": False, "error": error})
                return
        self.send_json(200, {"ok": True, "serial": bool(STATE["serial_push"]),
                             "ble": bool(STATE["ble_push"])})

    def handle_backlight(self):
        """设置屏幕背光/亮屏：{"on":bool,"level":0..100}，跟随当前推送通道下发并等固件确认。"""
        body = self.read_json()
        on = body.get("on")
        if not isinstance(on, bool):
            self.send_json(400, {"ok": False, "error": "参数 on 必须为 true/false"})
            return
        level = body.get("level", STATE.get("backlight_level", 100))
        if isinstance(level, bool) or not isinstance(level, (int, float)) or not (0 <= level <= 100):
            self.send_json(400, {"ok": False, "error": "参数 level 必须为 0..100 的数值"})
            return
        if not backlight_channel():
            self.send_json(400, {"ok": False, "error": "请先开启 USB 串口或蓝牙推送通道（背光跟随当前推送通道）"})
            return
        if BACKLIGHT_REQ["requested"]:
            self.send_json(409, {"ok": False, "error": "上一项背光操作正在执行，请稍候再试"})
            return
        BACKLIGHT_REQ["on"] = on
        BACKLIGHT_REQ["level"] = int(round(level))
        BACKLIGHT_REQ["result"] = False
        BACKLIGHT_REQ["error"] = ""
        BACKLIGHT_REQ["channel"] = ""
        BACKLIGHT_REQ["event"].clear()
        BACKLIGHT_REQ["requested"] = True
        if not BACKLIGHT_REQ["event"].wait(timeout=12.0):
            self.send_json(504, {"ok": False, "error": "背光设置超时（请确认小屏在线且当前推送通道已连接）"})
            return
        if not BACKLIGHT_REQ["result"]:
            self.send_json(502, {"ok": False, "error": BACKLIGHT_REQ["error"] or "背光设置失败"})
            return
        self.send_json(200, {"ok": True, "on": bool(STATE["backlight"]),
                             "level": int(STATE.get("backlight_level", 100)),
                             "channel": BACKLIGHT_REQ.get("channel", "")})

    def handle_screenshot(self):
        """回读小屏当前画布 160×80 像素：请求由 push_loop 安全点执行，HTTP 线程等待结果后转 PNG 返回。"""
        try:
            if SCREENSHOT_REQ["requested"]:
                self.send_json(409, {"ok": False, "error": "上一张截图正在回读中，请稍候再试"})
                return
            SCREENSHOT_REQ["result"] = None
            SCREENSHOT_REQ["error"] = ""
            SCREENSHOT_REQ["event"].clear()
            SCREENSHOT_REQ["requested"] = True
            if not SCREENSHOT_REQ["event"].wait(timeout=7.0):
                self.send_json(504, {"ok": False, "error": "屏幕回读超时（请确认小屏在线且 USB 串口已连接）"})
                return
            if SCREENSHOT_REQ["result"] is None:
                self.send_json(502, {"ok": False, "error": SCREENSHOT_REQ["error"] or "屏幕回读失败"})
                return
            png = rgb565_to_png(SCREENSHOT_REQ["result"], 160, 80)
            self.send_json(200, {
                "ok": True, "w": 160, "h": 80,
                "png": "data:image/png;base64," + base64.b64encode(png).decode("ascii"),
                "ui_type": UI_TYPE, "ts": time.time(),
            })
        except Exception as exc:
            self.send_json(500, {"ok": False, "error": str(exc)})

    def handle_ble_scan(self):
        """扫描周边 Fnfo 蓝牙设备（约 8 秒）：ThreadingHTTPServer 请求线程内执行，
        不阻塞推送主循环；结果带时间戳缓存，重复点击/轮询在缓存期内直接复用。"""
        body = self.read_json()
        now = time.time()
        if _BLE_SCAN_CACHE["ts"] and now - _BLE_SCAN_CACHE["ts"] < 5:
            self.send_json(200, {"ok": True, "devices": _BLE_SCAN_CACHE["devices"], "cached": True})
            return
        try:
            devices = ble_worker.scan_devices(BLE_ADAPTER) if ble_worker else []
        except Exception as exc:
            self.send_json(200, {"ok": False, "devices": [],
                                 "error": f"扫描失败：{type(exc).__name__}: {exc}"})
            return
        _BLE_SCAN_CACHE.update(ts=now, devices=devices)
        self.send_json(200, {"ok": True, "devices": devices})

    def handle_ble_fix(self):
        """一键修复蓝牙环境（应用以 root 运行）：执行 preflight 附带的白名单修复计划
        （apt 装 bluez / systemctl 启动 / rfkill 解锁 / modprobe btusb / D-Bus 适配器上电），
        完成后重检并回传新状态。同一时刻仅允许一个任务；动作与输出进 bridge.log。"""
        if not _BLE_FIX_LOCK.acquire(blocking=False):
            self.send_json(409, {"ok": False, "error": "修复任务进行中，请稍候"})
            return
        try:
            plan = bluetooth_snapshot(force=True, wait=True, timeout=10.0).get("fix") if ble_worker else None
            if not plan:
                self.send_json(200, {"ok": False, "error": "当前状态没有可自动执行的修复动作"})
                return
            cmds = " && ".join(" ".join(a) for a in plan.get("actions", [])) or "（无 shell 命令）"
            print(f"[ble-fix] 开始：{plan['label']} | {cmds}"
                  + (" + D-Bus 适配器上电" if plan.get("power_on") else ""), flush=True)
            ok, log = ble_worker.run_fix(plan)
            print(f"[ble-fix] {'完成' if ok else '存在失败项'}\n[ble-fix] {log}", flush=True)
            snap = bluetooth_snapshot(force=True, wait=True, timeout=10.0)
            snap.pop("fix", None)
            self.send_json(200, {"ok": ok, "label": plan["label"], "log": log, "snapshot": snap})
        finally:
            _BLE_FIX_LOCK.release()

    def log_message(self, fmt, *args):
        pass               # 访问日志不进 bridge.log

def _rewrite_conf(key, value):
    """回写 bridge.conf 中某个 KEY= 行（不存在则追加）；失败仅记日志，不影响本次切换。
    值用 shlex.quote 转义（与 app_helper.sh 的 %q 兼容）：含空格/美元符号的
    SSID/Token 下次 source 仍还原为原字符串；临时文件按 0600 创建并 chmod，
    原子替换后权限不放宽。"""
    if not CONF_FILE:
        return
    try:
        lines = []
        replaced = False
        if os.path.exists(CONF_FILE):
            with open(CONF_FILE, encoding="utf-8") as f:
                for line in f:
                    if line.startswith(key + "="):
                        lines.append(f"{key}={shlex.quote(str(value))}\n")
                        replaced = True
                    else:
                        lines.append(line)
        if not replaced:
            lines.append(f"{key}={shlex.quote(str(value))}\n")
        tmp = CONF_FILE + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(lines)
        os.chmod(tmp, 0o600)
        os.replace(tmp, CONF_FILE)
    except OSError as e:
        log(f"回写 {key} 到 {CONF_FILE} 失败（不影响本次切换）: {e}")


def set_ui_type(t):
    """状态页切换数据界面：立即生效，并回写 bridge.conf 使重启后保留。"""
    global UI_TYPE
    t = (t or "").strip().lower()
    if t not in UI_TYPES:
        return False
    UI_TYPE = t
    _rewrite_conf("UI_TYPE", t)
    log(f"数据界面已切换为: {t}")
    return True


def set_ui_colors(body):
    """状态页 DIY 配色：全量替换某布局覆盖集（空 = 重置该布局），或 reset_all 全清。
    归一化后回写 conf（只存非默认项），下一帧推送即携带当前布局的 colors。"""
    global UI_COLORS_CFG
    if not isinstance(body, dict):
        return False, "请求体必须为 JSON 对象"
    try:
        if body.get("reset_all") is True:
            cfg = {}
        else:
            layout = (body.get("ui_type") or "").strip().lower()
            if layout not in UI_TYPES:
                return False, "未知布局"
            colors = body.get("colors")
            if not isinstance(colors, dict):
                return False, "colors 必须为对象"
            merged = dict(UI_COLORS_CFG)
            merged.pop(layout, None)         # 全量替换语义
            if colors:
                merged[layout] = colors
            cfg = _normalize_ui_colors(merged, strict=True)
    except ValueError as exc:
        return False, str(exc)
    UI_COLORS_CFG = cfg
    _rewrite_conf("UI_COLORS", json.dumps(UI_COLORS_CFG, separators=(",", ":")))
    log(f"数据界面配色已更新: {UI_COLORS_CFG}")
    return True, ""


def set_theme(t):
    """状态页切换主题外观：立即生效，并回写 bridge.conf 使重启后保留。"""
    global THEME
    t = (t or "").strip().lower()
    if t not in ("dark", "light", "auto"):
        return False
    THEME = t
    _rewrite_conf("THEME", t)
    log(f"主题外观已切换为: {t}")
    return True


# 状态页请求切换串口时置位，由主循环安全地关闭旧 fd 并按新设备重开
REOPEN = {"requested": False}
# 状态页请求切换蓝牙目标设备时置位，由主循环安全地重建 BLE 推送线程（同 REOPEN 模式）
BLE_REOPEN = {"requested": False}
# /api/ble_scan 结果缓存（ts, devices）：避免重复点击时反复占用蓝牙适配器扫描
_BLE_SCAN_CACHE = {"ts": 0.0, "devices": []}


def set_ble_device(addr):
    """状态页选定蓝牙目标设备（MAC 地址）。2.2.5 起移除自动发现：不接受空值，
    必须由用户扫描后明确选定；校验格式后回写配置，并请求主循环在安全点重建
    BLE 推送线程。"""
    global BLE_DEVICE_ADDR
    addr = (addr or "").strip().upper()
    if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", addr):
        return False
    if addr == BLE_DEVICE_ADDR:
        return True
    BLE_DEVICE_ADDR = addr
    _rewrite_conf("BLE_DEVICE_ADDR", addr)
    BLE_REOPEN["requested"] = True
    log("蓝牙目标设备已切换为: " + addr)
    return True


def set_serial_dev(dev):
    """状态页切换串口设备：校验 /dev/ 路径，回写配置，并请求主循环重开串口。"""
    global SERIAL
    dev = (dev or "").strip()
    valid_dev = re.fullmatch(r"/dev/[A-Za-z0-9_./+-]+", dev) or (
        os.name == "nt" and re.fullmatch(r"COM\d+", dev, re.I))
    if not valid_dev:
        return False
    if dev == SERIAL:
        return True
    SERIAL = dev
    STATE["serial_dev"] = dev
    _rewrite_conf("SERIAL_DEV", dev)
    REOPEN["requested"] = True
    log(f"串口设备已切换为: {dev}，正在重新打开...")
    return True


def set_channel(channel, on):
    """状态页请求开关某个推送通道（两路可同时开启）：校验后立即置位开关状态。
    状态页轮询回显的就是这个字段，立即置位使点击无需等主循环 tick 才翻转；
    sender 创建/关闭与配置回写等重活仍由主循环在安全点消费 PENDING 完成。"""
    if channel not in ("serial", "ble") or not isinstance(on, bool):
        return False
    if on and channel == "ble" and ble_worker is None:
        return False          # 蓝牙模块不可用：直接拒绝，避免前端乐观翻转后再回弹
    # BLE 推送需先在状态页扫描选定设备：未选定时 BlePushSender 待机，选定后由主循环重建
    if bool(STATE[f"{channel}_push"]) == on:
        return True                                   # 状态未变，直接受理
    PENDING[channel] = on
    STATE[f"{channel}_push"] = bool(on)               # 立即生效：下一轮推送即按新状态执行
    return True


try:
    import ble_worker
except Exception as _ble_exc:
    ble_worker = None
    BLE_IMPORT_ERROR = f"{type(_ble_exc).__name__}: {_ble_exc}"
else:
    BLE_IMPORT_ERROR = ""


class _StatusHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64     # 默认 backlog=5，瞬时并发连接稍多时容易丢握手
    # Windows 下 SO_REUSEADDR 允许两个进程同时监听同一 TCP 端口，
    # 会使前端轮询轮流命中不同进程的不同内存状态（界面来回闪）。Windows 禁用地址复用。
    allow_reuse_address = (os.name != "nt")


def start_status_server():
    try:
        srv = _StatusHTTPServer(("0.0.0.0", STATUS_PORT), StatusHandler)
    except OSError as e:
        log(f"状态页启动失败（端口 {STATUS_PORT} 被占用？{e}），串口推送不受影响")
        return None
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    log(f"状态页已启动: http://<NAS-IP>:{STATUS_PORT}/")
    return srv


EXE_SINGLE_INSTANCE_MUTEX_NAME = r"Local\FnfoPC.Exe.SingleInstance"  # 全局限定名：不含端口/版本，禁止 exe 多开


def _acquire_single_instance_mutex():
    """Windows exe：命名互斥体严格禁止多开（点 X 只是收起到托盘，旧进程仍在后台时尤其重要）。
    同一 Windows 会话内无论 STATUS_PORT 或 exe 文件名是否不同，都只允许一个实例持有。
    成功持有互斥体返回 True（句柄挂全局变量，进程退出由内核自动释放）；已有实例在跑返回 False。"""
    global _SINGLE_INSTANCE_MUTEX
    if os.name != "nt":
        return True
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.CreateMutexW(None, False, EXE_SINGLE_INSTANCE_MUTEX_NAME)
    if not handle:
        return False                    # 严格禁止多开：互斥体创建失败时宁可不启动也不冒险双开
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        return False
    _SINGLE_INSTANCE_MUTEX = handle
    return True


def _activate_existing_instance():
    """已有实例在运行时：只唤醒已有窗口/页面，本进程立即退出，绝不启动第二份后台推送或 HTTP 服务。"""
    import webbrowser
    url = f"http://127.0.0.1:{STATUS_PORT}"
    deadline = time.monotonic() + 5.0
    while True:
        try:
            req = urllib.request.Request(url + "/api/activate", data=b"{}", method="POST")
            with urllib.request.urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8") or "{}")
            if data.get("window"):
                return
            break                       # 已有实例以纯后台模式运行（无原生窗口），改用浏览器打开其状态页
        except Exception:
            if time.monotonic() >= deadline:
                return                  # 连不上已有实例也不启动新实例（严格不多开）
            time.sleep(0.25)            # 刚双击完第一个实例，HTTP 服务可能尚未就绪，短暂重试
    try:
        webbrowser.open(url + "/")
    except Exception:
        pass

# ---------------------------------------------------------------- 基础读取
def read_proc(path):
    with open(os.path.join(HOST_PROC, path)) as f:
        return f.read()

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
    s.close()
    return ip

# ---------------------------------------------------------------- 推送 sender：同一时刻只有主循环持有的一个
def _termios_setup(fd):
    """串口 115200 原始模式（个别驱动不支持完整 termios 属性时忽略，USB CDC 下不影响写入）。"""
    if termios is None:            # Windows：pyserial 已自行配置波特率
        return
    attrs = termios.tcgetattr(fd)
    attrs[0] &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK
                  | termios.ISTRIP | termios.INLCR | termios.IGNCR
                  | termios.ICRNL | termios.IXON)
    attrs[1] &= ~termios.OPOST
    attrs[2] &= ~(termios.CSIZE | termios.PARENB)
    attrs[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
    attrs[3] &= ~(termios.ECHO | termios.ECHONL | termios.ICANON
                  | termios.ISIG | termios.IEXTEN)
    attrs[4] = termios.B115200
    attrs[5] = termios.B115200
    termios.tcsetattr(fd, termios.TCSANOW, attrs)


class SerialSender:
    """USB 串口 sender：非阻塞打开、失败每 2 秒重试，绝不阻塞主循环。
    Linux/fnOS 走 os.open + termios；Windows（PC 版）走 pyserial。"""

    def __init__(self, dev):
        self.dev = dev
        self.fd = None                 # Linux：os 句柄；Windows：pyserial.Serial 对象
        self.retry_at = 0
        self._rxbuf = bytearray()      # 截图回读专用 Python 缓冲（仅 push_loop 线程访问）

    def close(self):
        self._rxbuf.clear()
        if self.fd is not None:
            if os.name == "nt" and _PYSERIAL:
                try: self.fd.close()
                except Exception: pass
            else:
                try: os.close(self.fd)
                except OSError: pass
        self.fd = None
        STATE["serial_open"] = False

    def _windows_pick_com(self):
        """Windows：配置的 COM 口尚未出现或重插后编号变化时，自动改绑第一个可用 COM 口。
        同步全局 SERIAL，避免后续重建 sender 时又退回已消失的旧 COM 口。"""
        global SERIAL
        try:
            _coms = sorted(p.device for p in _serial_list_ports.comports())
        except Exception:
            return
        if _coms and self.dev not in _coms:
            log(f"串口 {self.dev} 不在当前设备列表（{', '.join(_coms)}），改绑 {_coms[0]}")
            self.dev = _coms[0]
            SERIAL = self.dev
            STATE["serial_dev"] = self.dev

    def _open(self):
        if os.name == "nt" and _PYSERIAL:
            # 占位符（启动时无 COM 口）或配置的 COM 口消失（重插后编号变化）时自动改绑
            self._windows_pick_com()
            # write_timeout 必须有界：否则拔出瞬间驱动写阻塞/flush 会卡死推送主循环
            self.fd = _PYSERIAL.Serial(self.dev, 115200, timeout=0.05, write_timeout=1)
            return
        self.fd = os.open(self.dev, os.O_RDWR | getattr(os, "O_NOCTTY", 0)
                          | getattr(os, "O_NONBLOCK", 0))
        try:
            _termios_setup(self.fd)
        except termios.error:
            pass          # 个别驱动不支持完整 termios 属性，USB CDC 下不影响写入

    def connect(self):
        """按配置尝试打开串口；与是否推送数据无关，失败由主循环每 2 秒重试。
        已打开状态下每次循环探测句柄活性，保证关闭推送开关时拔出 ESP 也能及时发现。"""
        if self.fd is not None:
            if os.name == "nt" and _PYSERIAL:
                try:
                    _ = self.fd.in_waiting     # 设备拔出时 pyserial ClearCommError 抛 SerialException
                except OSError as e:
                    self.close()
                    STATE["serial_error"] = str(e)
                    return False
            return True
        if time.monotonic() < self.retry_at:
            return False
        self.retry_at = time.monotonic() + 2
        try:
            self._open()
        except (OSError, ValueError) as e:
            self.fd = None
            STATE["serial_open"] = False
            STATE["serial_error"] = str(e)
            return False
        STATE["serial_open"] = True
        STATE["serial_error"] = ""
        log(f"串口已打开: {self.dev}")
        return True

    def send(self, payload, line):
        if not self.connect():
            raise OSError(STATE["serial_error"] or "串口暂不可用")
        try:
            if os.name == "nt" and _PYSERIAL:
                self.fd.write(line)
                self.fd.flush()          # 提交 overlapped 写，避免滞留驱动队列与后续命令合并
            else:
                os.write(self.fd, line)
        except BlockingIOError:
            raise                       # 缓冲满不算故障：句柄保留，下轮重试
        except OSError:
            self.close()                # 设备拔出等导致句柄失效：立即丢弃，下轮 connect() 换新句柄
            raise

    def read_reply(self, timeout=2.0):
        """读取设备串口回包（首个换行结尾的 JSON 行，如 {"cmd":"status"} 的应答）；
        与推送写共用同一 fd，只收设备主动回传的数据，不会读到本机写入的推送内容。"""
        if self.fd is None:
            return b""
        deadline = time.monotonic() + timeout
        buf = b""
        while time.monotonic() < deadline:
            if os.name == "nt" and _PYSERIAL:
                try:
                    waiting = self.fd.in_waiting
                    if waiting:
                        buf += self.fd.read(waiting)
                except BlockingIOError:
                    pass
                except OSError:
                    self.close()        # 句柄失效（设备拔出）：丢弃句柄，回包按超时处理
                    return b""
            else:
                try:
                    buf += os.read(self.fd, 4096)
                except BlockingIOError:
                    pass
                except OSError:
                    self.close()
                    return b""
            if b"\n" in buf:
                line, _, _ = buf.partition(b"\n")
                return line.strip()
            time.sleep(0.05)
        return b""

    def set_backlight(self, on, level=100, timeout=1.5):
        """仅在 push_loop 线程调用：发送 {"cmd":"backlight","on":...,"level":...} 并等待固件 JSON 应答。
        成功返回 (应答dict, "")，失败返回 (None, error_str)；与推送写串行执行（同一线程）。"""
        if not self.connect() or self.fd is None:
            return None, (STATE["serial_error"] or "串口未连接")
        cmd = (json.dumps({"cmd": "backlight", "on": bool(on), "level": int(level)},
                          separators=(",", ":")) + "\n").encode()
        self._rxbuf.clear()
        try:
            self.send(None, cmd)
        except BlockingIOError:
            return None, "串口写缓冲满，请重试"
        except Exception as e:
            return None, f"发送背光命令失败: {e}"

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                self._pump_rx_into()
            except Exception as e:
                self.close()
                return None, f"读取背光应答失败: {e}"
            while b"\n" in self._rxbuf:
                line, _, rest = bytes(self._rxbuf).partition(b"\n")
                self._rxbuf[:] = rest
                line = line.strip()
                if not line.startswith(b"{"):
                    continue
                try:
                    obj = json.loads(line.decode("utf-8", "ignore"))
                except ValueError:
                    continue
                if isinstance(obj, dict) and "backlight" in obj:
                    if bool(obj["backlight"]) == bool(on):
                        return obj, ""
                    return None, "固件回报的背光状态不一致"
            time.sleep(0.01)
        return None, "设备未应答背光命令（请确认固件已升级到 2.3.17+）"

    def _pump_rx_into(self):
        """把当前串口可读字节追加到 self._rxbuf，返回是否读到字节（OSError 由调用方处理）。"""
        if self.fd is None:
            return False
        chunk = b""
        if os.name == "nt" and _PYSERIAL:
            waiting = self.fd.in_waiting
            if waiting:
                chunk = self.fd.read(min(waiting, 8192))
        else:
            try:
                chunk = os.read(self.fd, 8192)
            except BlockingIOError:
                chunk = b""
        if chunk:
            self._rxbuf.extend(chunk)
            return True
        return False

    def capture_screenshot(self, timeout=5.0):
        """仅在 push_loop 线程调用：发送 {"cmd":"screenshot"} 并回读 160×80 RGB565 帧。
        2.3.9+ 固件在 SCREENSHOT:25600\\n + 25600B 后附 \\n<8位CRC32>\\n：校验通过才返回，坏帧立即重发（最多 3 次）；
        旧固件（无 CRC 尾）收满 25,600B 且 120ms 无后续字节时兼容返回。
        只清 Python 缓冲，不调用 reset_input_buffer（避免 Windows PURGE_RXABORT 中止在途 URB 造成丢包错位）。
        与 send() 串行执行（同一线程），返回 (raw_bytes, error_str)。"""
        if not self.connect() or self.fd is None:
            return None, (STATE["serial_error"] or "串口未连接")
        marker = b"SCREENSHOT:25600\n"
        fb_len = 160 * 80 * 2
        deadline = time.monotonic() + timeout
        attempts = 0
        last_err = "设备未回传屏幕像素"

        while attempts < 3 and time.monotonic() < deadline:
            attempts += 1
            self._rxbuf.clear()
            try:
                if os.name == "nt" and _PYSERIAL:
                    self.fd.write(b'{"cmd":"screenshot"}\n')
                    self.fd.flush()
                else:
                    os.write(self.fd, b'{"cmd":"screenshot"}\n')
            except Exception as e:
                self.close()
                return None, f"发送截图命令失败: {e}"

            attempt_deadline = min(deadline, time.monotonic() + 1.8)
            while time.monotonic() < attempt_deadline:
                try:
                    got = self._pump_rx_into()
                except OSError as e:
                    self.close()
                    return None, f"读取屏幕像素失败: {e}"

                pos = self._rxbuf.find(marker)
                if pos >= 0:
                    p_start = pos + len(marker)
                    if len(self._rxbuf) >= p_start + fb_len:
                        p_end = p_start + fb_len
                        grace_end = min(attempt_deadline, time.monotonic() + 0.12)
                        while len(self._rxbuf) < p_end + 10 and time.monotonic() < grace_end:
                            try:
                                self._pump_rx_into()
                            except OSError as e:
                                self.close()
                                return None, f"读取屏幕像素失败: {e}"
                            time.sleep(0.003)
                        tail = bytes(self._rxbuf[p_end:p_end + 10])
                        if len(tail) == 0:
                            fb = bytes(self._rxbuf[p_start:p_end])      # 旧固件无 CRC 尾
                            del self._rxbuf[:p_end]
                            return fb, ""
                        if len(tail) == 10 and tail[:1] == b"\n" and tail[9:] == b"\n":
                            try:
                                want_crc = int(tail[1:9], 16)
                            except ValueError:
                                want_crc = -1
                            got_crc = zlib.crc32(bytes(self._rxbuf[p_start:p_end])) & 0xFFFFFFFF
                            if want_crc == got_crc:
                                fb = bytes(self._rxbuf[p_start:p_end])
                                del self._rxbuf[:p_end + 10]
                                return fb, ""
                            last_err = "屏幕回传 CRC 校验失败（已自动重试）"
                            break
                        last_err = "屏幕回传帧尾异常（已自动重试）"
                        break
                if not got:
                    time.sleep(0.003)
        return None, last_err


def backlight_channel():
    """背光跟随的通道：与固件数据优先级一致——串口开启且在线优先串口；
    串口关闭（或掉线）而蓝牙开启且已连接时走 BLE；通道暂断时仍按开关归属以便给出对应通道错误。"""
    ble_ready = STATE.get("ble_connected") or (BLE_SENDER is not None and BLE_SENDER.is_connected())
    if STATE.get("serial_push") and STATE.get("serial_open"):
        return "serial"
    if STATE.get("ble_push") and ble_ready:
        return "ble"
    if STATE.get("serial_push"):
        return "serial"
    if STATE.get("ble_push"):
        return "ble"
    return ""


def apply_channel(channel, on):
    """主循环安全点执行通道开关的收尾工作：sender 创建/关闭与配置回写。
    开关状态已由 set_channel() 在请求时立即置位，这里失败时回滚该状态，
    保证状态页回显与实际一致。串口开关只控制数据推送，不关闭串口连接。"""
    global SERIAL_SENDER, BLE_SENDER
    try:
        if channel == "serial":
            if SERIAL_SENDER is None:
                SERIAL_SENDER = SerialSender(SERIAL)
            if on:
                BACKLIGHT_SYNC["fd"] = None      # 切回串口后补同步一次期望背光
            _rewrite_conf("SERIAL_PUSH", "1" if on else "0")
        elif channel == "ble":
            if on and BLE_SENDER is None:
                if ble_worker is None:
                    raise RuntimeError(f"蓝牙模块不可用（{BLE_IMPORT_ERROR}）")
                BLE_SENDER = ble_worker.BlePushSender(BLE_DEVICE_ADDR, BLE_ADAPTER)
            elif not on and BLE_SENDER is not None:
                BLE_SENDER.close()
                BLE_SENDER = None
                STATE["ble_address"] = ""       # 通道停用后清掉最近连接地址，避免状态页残留
            if on:
                BACKLIGHT_SYNC["ble_gen"] = None  # 切到蓝牙后按当前会话补同步一次期望背光
            _rewrite_conf("BLE_PUSH", "1" if on else "0")
        STATE["transport"] = _transport_summary(bool(STATE["serial_push"]),
                                                bool(STATE["ble_push"]))
        STATE["push"]["mode"] = STATE["transport"]
        STATE["transport_error"] = ""
        log(f"推送通道 {'启用' if on else '停用'}: {channel}")
        return True
    except Exception as exc:
        STATE[f"{channel}_push"] = not bool(on)   # 回滚请求时立即置位的开关状态
        STATE["transport_error"] = f"{channel}: {exc}"
        log(f"{channel} 通道切换失败（{exc}）")
        return False

# ---------------------------------------------------------------- 数据采集
_prev_cpu = None
def cpu_usage():
    """/proc/stat 两次采样求差，计算 CPU 使用率（idle+iowait 视为空闲）"""
    global _prev_cpu
    cur = list(map(int, read_proc("stat").splitlines()[0].split()[1:]))
    if _prev_cpu is None:
        _prev_cpu = cur
        return 0.0
    d = [c - p for c, p in zip(cur, _prev_cpu)]
    _prev_cpu = cur
    total = sum(d)
    idle = d[3] + d[4]
    return round((1 - idle / total) * 100, 1) if total else 0.0

def cpu_temp():
    """取所有 thermal_zone 中的最高温度（摄氏度），无则返回 None"""
    temps = []
    zdir = os.path.join(HOST_SYS, "class/thermal")
    try:
        for z in os.listdir(zdir):
            if z.startswith("thermal_zone"):
                t = open(os.path.join(zdir, z, "temp")).read().strip()
                if t.isdigit():
                    temps.append(int(t) / 1000)
    except (FileNotFoundError, PermissionError):
        pass
    return round(max(temps)) if temps else None

def mem_pct():
    """(总量-可用)/总量，/proc/meminfo 内核直接给出的数字"""
    info = {}
    for line in read_proc("meminfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            info[k.strip()] = int(v.strip().split()[0])   # 单位 kB
    total = info.get("MemTotal", 0)
    avail = info.get("MemAvailable", 0)
    return round((total - avail) / total * 100, 1) if total else 0

def uptime_s():
    return int(float(read_proc("uptime").split()[0]))

_prev_net = {}
def net_speeds():
    """/proc/net/dev 相邻两次采样差值，汇总所有网卡（排除 lo）"""
    global _prev_net
    rx_sum = tx_sum = 0
    now = time.time()
    for line in read_proc("net/dev").splitlines()[2:]:
        if ":" not in line:
            continue
        name, data = line.split(":", 1)
        name = name.strip()
        if name == "lo":
            continue
        f = data.split()
        rx, tx = int(f[0]), int(f[8])
        prev = _prev_net.get(name)
        if prev:
            dt = now - prev["t"]
            if dt > 0:
                rx_sum += max(0, int((rx - prev["rx"]) / dt))
                tx_sum += max(0, int((tx - prev["tx"]) / dt))
        _prev_net[name] = {"rx": rx, "tx": tx, "t": now}
    return rx_sum, tx_sum

# ---------------------------------------------------------------- Windows（PC 版）采集：ctypes 替代 /proc、/sys
if os.name == "nt":
    import ctypes

    def cpu_usage():
        """GetSystemTimes 双采样差值计算 CPU 使用率。"""
        global _prev_cpu

        class _LI(ctypes.Structure):
            _fields_ = [("LowPart", ctypes.c_ulong), ("HighPart", ctypes.c_long)]

        idle, kernel, user = _LI(), _LI(), _LI()
        if not ctypes.windll.kernel32.GetSystemTimes(
                ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return 0.0
        to64 = lambda v: (v.HighPart << 32) + v.LowPart
        cur = (to64(idle), to64(kernel) + to64(user))
        if _prev_cpu is None:
            _prev_cpu = cur
            return 0.0
        d = [c - p for c, p in zip(cur, _prev_cpu)]
        _prev_cpu = cur
        return round((1 - d[0] / d[1]) * 100, 1) if d[1] else 0.0

    def mem_pct():
        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        m = _MS()
        m.dwLength = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return 0
        return round(m.dwMemoryLoad, 1)

    def uptime_s():
        return int(ctypes.windll.kernel32.GetTickCount64() // 1000)

    def cpu_temp():
        return None                        # Windows 无 /sys/class/thermal

    _PDH_FMT_DOUBLE = 0x00000200
    _PDH_MORE_DATA = 0x800007D2

    class _PDH_FMT_COUNTERVALUE(ctypes.Structure):
        _fields_ = [("CStatus", ctypes.c_ulong), ("doubleValue", ctypes.c_double)]

    class _PDH_FMT_ITEM_W(ctypes.Structure):
        _fields_ = [("szName", ctypes.c_wchar_p), ("value", _PDH_FMT_COUNTERVALUE)]

    _pdh_net = {"ready": False, "query": None, "rx": None, "tx": None}

    def _pdh_net_init():
        from ctypes import windll, byref, POINTER, c_void_p
        pdh = windll.pdh
        pdh.PdhOpenQueryW.argtypes = [ctypes.c_wchar_p, c_void_p, POINTER(c_void_p)]
        pdh.PdhOpenQueryW.restype = ctypes.c_ulong
        pdh.PdhAddEnglishCounterW.argtypes = [c_void_p, ctypes.c_wchar_p, c_void_p, POINTER(c_void_p)]
        pdh.PdhAddEnglishCounterW.restype = ctypes.c_ulong
        pdh.PdhCollectQueryData.argtypes = [c_void_p]
        pdh.PdhCollectQueryData.restype = ctypes.c_ulong
        pdh.PdhGetFormattedCounterArrayW.argtypes = [
            c_void_p, ctypes.c_ulong, POINTER(ctypes.c_ulong), POINTER(ctypes.c_ulong), c_void_p]
        pdh.PdhGetFormattedCounterArrayW.restype = ctypes.c_ulong
        pdh.PdhCloseQuery.argtypes = [c_void_p]
        pdh.PdhCloseQuery.restype = ctypes.c_ulong
        q = c_void_p()
        if pdh.PdhOpenQueryW(None, None, byref(q)) != 0:
            return False
        crx, ctx = c_void_p(), c_void_p()
        if (pdh.PdhAddEnglishCounterW(q, r"\Network Interface(*)\Bytes Received/sec", None, byref(crx)) != 0
                or pdh.PdhAddEnglishCounterW(q, r"\Network Interface(*)\Bytes Sent/sec", None, byref(ctx)) != 0):
            pdh.PdhCloseQuery(q)
            return False
        pdh.PdhCollectQueryData(q)            # 建立基线，下一次采集起得到有效差分速率
        _pdh_net.update({"ready": True, "query": q, "rx": crx, "tx": ctx, "pdh": pdh})
        return True

    def _pdh_read_sum(counter):
        from ctypes import byref, cast, c_byte, POINTER
        pdh = _pdh_net["pdh"]
        buf_size, cnt = ctypes.c_ulong(0), ctypes.c_ulong(0)
        rc = pdh.PdhGetFormattedCounterArrayW(counter, _PDH_FMT_DOUBLE, byref(buf_size), byref(cnt), None)
        if rc != _PDH_MORE_DATA or buf_size.value == 0:
            return 0
        buf = (c_byte * buf_size.value)()
        rc = pdh.PdhGetFormattedCounterArrayW(counter, _PDH_FMT_DOUBLE, byref(buf_size), byref(cnt), buf)
        if rc != 0:
            return 0
        items = cast(buf, POINTER(_PDH_FMT_ITEM_W))
        total = 0.0
        for i in range(cnt.value):
            name = items[i].szName or ""
            low = name.lower()
            if items[i].value.CStatus == 0 and not any(k in low for k in ("loopback", "isatap", "teredo")):
                total += max(0.0, items[i].value.doubleValue)
        return int(round(total))

    def net_speeds():
        """Windows PDH 读取全网卡上下行速率 B/s（排除 loopback/isatap/teredo 虚拟隧道），供 bars/dash 显示。"""
        try:
            if not _pdh_net["ready"] and not _pdh_net_init():
                return 0, 0
            pdh = _pdh_net["pdh"]
            if pdh.PdhCollectQueryData(_pdh_net["query"]) != 0:
                return 0, 0
            return _pdh_read_sum(_pdh_net["rx"]), _pdh_read_sum(_pdh_net["tx"])
        except Exception:
            return 0, 0

def push_payload(rx, tx):
    d = dict(
        ip=lan_ip(), port=5666,
        cpu=cpu_usage(), mem=mem_pct(),
        cputemp=cpu_temp(), uptime=uptime_s(),
        rx=rx, tx=tx, ts=int(time.time()), online=True,
        uiType=UI_TYPE,
        name=DEVICE_NAME,
    )
    colors = UI_COLORS_CFG.get(UI_TYPE)      # 只携带当前布局的覆盖色
    if colors:
        d["colors"] = colors
    return d


# ---------------------------------------------------------------- 背光下发与重连同步
def _process_backlight_request():
    """push_loop 安全点执行一次背光请求：严格走 backlight_channel() 选出的通道，不跨通道借用串口。"""
    global SERIAL_SENDER
    BACKLIGHT_REQ["requested"] = False
    want = bool(BACKLIGHT_REQ["on"])
    lvl = int(BACKLIGHT_REQ.get("level", 100))
    ch = backlight_channel()
    try:
        if ch == "serial":
            if SERIAL_SENDER is None:
                SERIAL_SENDER = SerialSender(SERIAL)
            res, err = SERIAL_SENDER.set_backlight(want, lvl, timeout=2.0)
            if res is not None:
                BACKLIGHT_SYNC["fd"] = SERIAL_SENDER.fd
        elif ch == "ble":
            if BLE_SENDER is None or not BLE_SENDER.is_connected():
                res, err = None, "蓝牙设备未连接（请确认小屏在范围内且蓝牙会话已建立）"
            else:
                try:
                    res = BLE_SENDER.set_backlight(want, lvl, timeout=8.0)
                    err = ""
                except Exception as ble_exc:
                    res, err = None, str(ble_exc)
                if res is not None and not isinstance(res.get("level"), int):
                    res, err = None, "设备未返回有效亮度（请确认固件已升级到 2.3.18+）"
        else:
            res, err = None, "请先开启 USB 串口或蓝牙推送通道（背光跟随当前推送通道）"

        if res is not None:
            STATE["backlight"] = want
            STATE["backlight_level"] = int(res.get("level", lvl))
            if isinstance(res.get("bl_pin"), int):
                STATE["bl_pin"] = res["bl_pin"]
            if ch == "serial":
                BACKLIGHT_SYNC["on"] = want
                BACKLIGHT_SYNC["level"] = STATE["backlight_level"]
            else:
                BACKLIGHT_SYNC["ble_gen"] = BLE_SENDER.generation() if BLE_SENDER is not None else None
            _rewrite_conf("BACKLIGHT", "1" if want else "0")
            _rewrite_conf("BACKLIGHT_LEVEL", str(STATE["backlight_level"]))
            BACKLIGHT_REQ["result"] = True
            BACKLIGHT_REQ["channel"] = ch
            ch_label = "USB 串口" if ch == "serial" else "蓝牙 BLE"
            log(f"屏幕背光已{'开启' if want else '关闭'}（{ch_label}，亮度 {STATE['backlight_level']}%）")
        else:
            BACKLIGHT_REQ["result"] = False
            BACKLIGHT_REQ["error"] = err or "背光设置失败"
            BACKLIGHT_REQ["channel"] = ch
            log(f"屏幕背光设置失败（{ch or '无通道'}）: {BACKLIGHT_REQ['error']}")
    except Exception as exc:
        BACKLIGHT_REQ["result"] = False
        BACKLIGHT_REQ["error"] = str(exc)
        BACKLIGHT_REQ["channel"] = ch
    BACKLIGHT_REQ["event"].set()


def _sync_backlight_state():
    """背光状态补同步：只在当前背光所属通道的连接上执行，BLE 重连建立新会话后同样自动恢复。"""
    global SERIAL_SENDER
    cur_bl = bool(STATE["backlight"])
    cur_lvl = int(STATE.get("backlight_level", 100))
    ch = backlight_channel()
    if ch == "serial":
        if SERIAL_SENDER is not None and SERIAL_SENDER.fd is not None:
            if (BACKLIGHT_SYNC["fd"] is not SERIAL_SENDER.fd
                    or BACKLIGHT_SYNC["on"] != cur_bl or BACKLIGHT_SYNC["level"] != cur_lvl):
                fd_now = SERIAL_SENDER.fd
                try:
                    res, _ = SERIAL_SENDER.set_backlight(cur_bl, cur_lvl, timeout=0.8)
                except Exception:
                    res = None
                # 无论旧固件是否应答都记录本次尝试，避免不支持该命令的固件每轮阻塞
                BACKLIGHT_SYNC["fd"] = fd_now if SERIAL_SENDER.fd is not None else None
                BACKLIGHT_SYNC["on"] = cur_bl
                BACKLIGHT_SYNC["level"] = cur_lvl
                if res is not None:
                    if isinstance(res.get("bl_pin"), int):
                        STATE["bl_pin"] = res["bl_pin"]
                    log(f"已同步屏幕背光状态（USB 串口）: {'开' if cur_bl else '关'} {cur_lvl}%")
        return
    if STATE.get("ble_push"):
        if BLE_SENDER is not None and BLE_SENDER.is_connected():
            gen = BLE_SENDER.generation()
            if BACKLIGHT_SYNC.get("ble_gen") != gen:
                try:
                    res = BLE_SENDER.set_backlight(cur_bl, cur_lvl, timeout=8.0)
                except Exception:
                    res = None
                # 同一会话无论旧固件是否支持都只自动尝试一次，手动设置仍随时可重试
                BACKLIGHT_SYNC["ble_gen"] = gen
                if isinstance(res, dict):
                    if isinstance(res.get("bl_pin"), int):
                        STATE["bl_pin"] = res["bl_pin"]
                    log(f"已同步屏幕背光状态（蓝牙 BLE）: {'开' if cur_bl else '关'} {cur_lvl}%")


# ---------------------------------------------------------------- 主循环
def push_loop():
    """1Hz 推送主循环：NAS 在主线程运行；PC 版（exe）在 daemon 线程运行。
    两通道可同时推送：各通道独立尝试，不通的通道自动跳过并记录自己的错误。"""
    global SERIAL_SENDER, BLE_SENDER
    # 串口连接独立于推送开关；BLE sender 随通道惰性创建。
    if SERIAL_SENDER is None:
        SERIAL_SENDER = SerialSender(SERIAL)
    SERIAL_SENDER.connect()
    if STATE["ble_push"] and BLE_SENDER is None:
        BLE_SENDER = ble_worker.BlePushSender(BLE_DEVICE_ADDR, BLE_ADAPTER)  # 未选定地址时待机（2.2.5 起不自动发现）
    while True:
        # ---- 安全点：消费状态页的通道开关 / 串口变更请求 ----
        if PENDING["serial"] is not None:
            on = PENDING["serial"]
            PENDING["serial"] = None
            apply_channel("serial", on)
        if PENDING["ble"] is not None:
            on = PENDING["ble"]
            PENDING["ble"] = None
            apply_channel("ble", on)
        if REOPEN["requested"]:             # 状态页切换串口后，无论推送开关是否开启都重连
            REOPEN["requested"] = False
            log(f"按状态页请求切换到串口 {SERIAL}")
            try:
                if SERIAL_SENDER is not None: SERIAL_SENDER.close()
            except Exception:
                pass
            SERIAL_SENDER = SerialSender(SERIAL)
            SERIAL_SENDER.connect()
        if BLE_REOPEN["requested"]:         # 状态页切换蓝牙目标设备：重建 BLE 推送线程
            BLE_REOPEN["requested"] = False
            STATE["ble_address"] = ""
            if STATE["ble_push"] and BLE_SENDER is not None:
                log(f"按状态页请求切换蓝牙设备 {BLE_DEVICE_ADDR}，正在重建连接...")
                try:
                    BLE_SENDER.close()
                except Exception:
                    pass
                try:
                    BLE_SENDER = ble_worker.BlePushSender(BLE_DEVICE_ADDR, BLE_ADAPTER)
                except Exception as exc:
                    log(f"蓝牙推送线程重建失败（{exc}）")
                    BLE_SENDER = None

        if SCREENSHOT_REQ["requested"]:
            SCREENSHOT_REQ["requested"] = False
            try:
                if SERIAL_SENDER is None:
                    SERIAL_SENDER = SerialSender(SERIAL)
                raw_fb, err = SERIAL_SENDER.capture_screenshot(timeout=5.0)
                if raw_fb is not None:
                    SCREENSHOT_REQ["result"] = raw_fb
                    log(f"已回读真机屏幕像素（{len(raw_fb)} 字节 RGB565）")
                else:
                    SCREENSHOT_REQ["error"] = err or "屏幕回读失败"
                    log(f"屏幕回读失败: {SCREENSHOT_REQ['error']}")
            except Exception as exc:
                SCREENSHOT_REQ["error"] = str(exc)
            SCREENSHOT_REQ["event"].set()

        if BACKLIGHT_REQ["requested"]:
            _process_backlight_request()

        # 串口按设备配置持续尝试连接；关闭推送只会跳过下方 send()。
        if SERIAL_SENDER is None:
            SERIAL_SENDER = SerialSender(SERIAL)
        try:
            SERIAL_SENDER.connect()
        except Exception as exc:
            STATE["serial_open"] = False
            STATE["serial_error"] = str(exc)

        # 按当前背光所属通道同步（仅新连接/新会话或通道切换补发，不跨通道借用串口）
        _sync_backlight_state()

        # ---- 1Hz 双通道推送：各自独立尝试，互不阻塞 ----
        rx, tx = net_speeds()
        d = push_payload(rx, tx)
        STATE["metrics"] = d
        line = (json.dumps(d, separators=(",", ":")) + "\n").encode()
        now = time.time()
        sent_any = False

        if STATE["serial_push"] and SERIAL_SENDER is not None:
            try:
                SERIAL_SENDER.send(d, line)
                sent_any = True
                STATE["push"]["serial_last_success"] = now
                log(f"TX(serial) -> {line.decode(errors='replace').strip()}")
            except BlockingIOError:
                pass                        # 缓冲满：本轮丢弃，下个周期重试
            except Exception as e:
                STATE["serial_error"] = str(e)
                STATE["push"]["last_error"] = f"串口: {e}"

        if STATE["ble_push"] and BLE_SENDER is not None:
            try:
                BLE_SENDER.send(d, line)        # 非阻塞：内部队列，断线自动重连
                if BLE_SENDER.is_connected():
                    sent_any = True
                    STATE["push"]["ble_last_success"] = now
                    log(f"TX(ble) -> {line.decode(errors='replace').strip()}")
                else:
                    STATE["push"]["last_error"] = "蓝牙: 设备未连接（范围内且处于推送模式？）"
            except Exception as e:
                STATE["push"]["last_error"] = f"蓝牙: {e}"

        if sent_any:
            if FAIL_LOG["n"] > 0:
                log(f"推送恢复成功（此前连续失败 {FAIL_LOG['n']} 次）")
            STATE["tx_total"] += 1
            STATE["tx_last_time"] = now
            STATE["tx_last_line"] = line.decode(errors="replace").strip()
            STATE["tx_ok"] = True
            STATE["push"]["last_success_time"] = now
            FAIL_LOG["n"] = 0
        else:
            STATE["tx_ok"] = False
            enabled = [c for c, f in (("serial", STATE["serial_push"]),
                                      ("ble", STATE["ble_push"])) if f]
            if enabled:
                FAIL_LOG["n"] += 1
                # 断线期间限频记日志：首次 + 每 30 次汇总一次，避免拔线后每秒刷爆日志环与磁盘
                if FAIL_LOG["n"] == 1 or FAIL_LOG["n"] % 30 == 0:
                    log(f"推送失败（{'/'.join(enabled)}，累计{FAIL_LOG['n']}次）")

        STATE["ble_connected"] = bool(BLE_SENDER is not None and BLE_SENDER.is_connected())
        if BLE_SENDER is not None:
            STATE["ble_address"] = BLE_SENDER.address
        # 一路成功不能清除另一通道的错误；状态页展示本轮各启用通道的真实状态。
        channel_errors = []
        if STATE["serial_push"] and not STATE["serial_open"]:
            channel_errors.append("串口: " + (STATE["serial_error"] or "等待设备"))
        if STATE["ble_push"] and not STATE["ble_connected"]:
            channel_errors.append("蓝牙: 设备未连接（自动重连中）")
        STATE["push"]["last_error"] = "；".join(channel_errors)

        time.sleep(PUSH_INTERVAL)

def main():
    global _WINDOW_ACTIVATOR
    if getattr(sys, "frozen", False):
        # PC 版先落盘 UTF-8 日志（>8MB 滚动备份一次），保证端口占用/启动失败也能写进日志
        try:
            log_path = os.path.join(os.path.dirname(sys.executable), "fnfo-pc.log")
            try:
                if os.path.getsize(log_path) > 8 * 1024 * 1024:
                    bak_path = os.path.join(os.path.dirname(sys.executable), "fnfo-pc.prev.log")
                    if os.path.exists(bak_path):
                        os.remove(bak_path)
                    os.replace(log_path, bak_path)
            except OSError:
                pass
            sys.stdout = sys.stderr = open(log_path, "a", encoding="utf-8", buffering=1)
        except Exception:
            pass
        # Windows 单实例：点 X 只是收起到托盘（进程未退出），重复双击应唤醒原窗口而不是再起一套推送/HTTP 服务
        if not _acquire_single_instance_mutex():
            _activate_existing_instance()
            return
    log(f"Fnfo 推送服务已启动  串口通道={'开' if SERIAL_PUSH_ON else '关'}  "
        f"BLE通道={'开' if BLE_PUSH_ON else '关'}  串口={SERIAL}  "
        f"周期={PUSH_INTERVAL}s  主题={THEME}")
    server = start_status_server()
    if getattr(sys, "frozen", False):
        if server is None:
            # 端口被其他程序占用时绝不打开指向别人服务的窗口，也不起后台推送
            log("状态页端口不可用，本次启动退出")
            return
        # PC 版（PyInstaller exe）：日志落盘 → 后台线程推送 → pywebview 原生窗口内嵌状态页；
        # Windows 下点关闭（X）收起到系统托盘（最小化仍到任务栏），后台推送持续运行，托盘菜单「退出 Fnfo」才结束进程。
        # 窗口或托盘起不来时退化为原有关闭即退出 / 纯后台服务（浏览器访问状态页端口）。
        threading.Thread(target=push_loop, daemon=True).start()
        try:
            import webview
            # 默认窗口宽 960：布局缩略图按可用宽度自适应平铺，放不下的自动换行展示
            window = webview.create_window("Fnfo", f"http://127.0.0.1:{STATUS_PORT}/",
                                           width=960, height=760, min_size=(420, 480))
            tray_controller = None
            if os.name == "nt":
                try:
                    from win_tray import TrayController
                    candidate = TrayController(window, log=log, title="Fnfo")
                    if candidate.start():
                        tray_controller = candidate
                        log("系统托盘已启用：点关闭（X）收起到托盘，最小化到任务栏，托盘菜单可恢复窗口或退出")
                    else:
                        log("系统托盘不可用，保持窗口最小化/关闭的原生默认行为")
                except Exception as tray_exc:
                    tray_controller = None
                    log(f"系统托盘初始化异常（{tray_exc}），保持窗口原生行为")

            def _show_existing_window():
                try:
                    if tray_controller is not None:
                        tray_controller.show_window()
                    else:
                        window.show()
                except Exception as exc:
                    log(f"恢复窗口异常：{exc}")
            _WINDOW_ACTIVATOR = _show_existing_window
            try:
                webview.start()
            finally:
                if tray_controller is not None:
                    tray_controller.stop()
            log("窗口已关闭，退出")
            return
        except Exception as exc:
            log(f"原生窗口启动失败（{exc}），退化为后台服务：http://127.0.0.1:{STATUS_PORT}/")
            push_loop()
    else:
        push_loop()


if __name__ == "__main__":
    import signal
    def _on_stop(signum, frame):
        raise SystemExit(0)
    for _sig in ("SIGTERM", "SIGINT"):
        try: signal.signal(getattr(signal, _sig), _on_stop)
        except (AttributeError, ValueError, OSError): pass
    try:
        main()
    except KeyboardInterrupt:
        log("收到中断，退出")
        sys.exit(0)
