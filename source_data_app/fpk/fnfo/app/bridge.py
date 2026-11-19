#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESP32 OLED 状态屏桥接（fnOS fpk 应用版，零第三方依赖）

与仓库根目录的 fnos_bridge.py 功能一致：
  - CPU / 内存 / 温度 / 运行时间 / 网速 全部直读 /proc、/sys，不依赖 fnOS API
  - 每 1 秒把一行 JSON 写到 USB 串口，ESP32 收到后刷新 OLED
  - 串口不存在 / 中途断开时自动等待重连，进程永不退出

与 fnos_bridge.py 的差异：
  - 串口用标准库 termios 实现（fpk 内无需 pip 安装 pyserial）
  - SERIAL_DEV / PUSH_INTERVAL / UI_TYPE 由 cmd/main 从应用配置（应用设置向导）注入
  - 日志直接打印到 stdout，由 cmd/main 重定向到 var/bridge.log
  - 内嵌一个状态页 HTTP 服务（默认 8964 端口）：桌面图标点开即可看到
    串口打开状态、推送统计、最近发送内容和日志尾部，并可切换数据界面（uiType）

推送 JSON 中的 uiType 字段决定 ESP32 的数据显示界面：
default 经典三段式（缺省）/ card 分区卡片式；
字段缺失或非法时 ESP32 按 default 处理，旧固件直接忽略该字段。
"""

import glob
import json
import os
import re
import socket
import sys
import termios
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UI_TYPES = ("default", "card")

SERIAL        = os.environ.get("SERIAL_DEV", "/dev/ttyACM0")
PUSH_INTERVAL = float(os.environ.get("PUSH_INTERVAL", "1"))
STATUS_PORT   = int(os.environ.get("STATUS_PORT", "8964"))
VERSION       = os.environ.get("BRIDGE_VERSION", "dev")   # cmd/main 从 manifest 注入
CONF_FILE     = os.environ.get("BRIDGE_CONF", "")          # cmd/main 注入，状态页改 uiType 后回写持久化
UI_TYPE       = os.environ.get("UI_TYPE", "default").strip().lower()   # ESP32 数据界面样式
if UI_TYPE not in UI_TYPES:
    UI_TYPE = "default"
HOST_PROC     = "/proc"
HOST_SYS      = "/sys"

# ---------------------------------------------------------------- 运行状态（状态页用）
STATE = {
    "serial_dev": SERIAL,
    "serial_open": False,
    "serial_error": "",
    "started_at": time.time(),
    "tx_total": 0,
    "tx_last_time": None,
    "tx_last_line": "",
    "tx_ok": False,          # 最近一轮是否成功写串口
}
LOG_RING = deque(maxlen=200)
LOG_LOCK = threading.Lock()

# ---------------------------------------------------------------- 日志
def log(m):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {m}"
    print(line, flush=True)
    with LOG_LOCK:
        LOG_RING.append(line)

# ---------------------------------------------------------------- 状态页
STATUS_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ESP32 状态屏 Bridge</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; height: 100vh; overflow: hidden; display: flex; flex-direction: column;
         font-family: system-ui, "Microsoft YaHei", sans-serif;
         background: #0b1220; color: #e2e8f0; }
  header { padding: 20px 24px 8px; display: flex; align-items: center; gap: 12px; }
  h1 { font-size: 20px; margin: 0; }
  .badge { font-size: 13px; padding: 3px 12px; border-radius: 999px;
           background: #1e293b; color: #94a3b8; }
  .badge.ok   { background: #052e1a; color: #34d399; }
  .badge.wait { background: #3b2f06; color: #fbbf24; }
  main { padding: 8px 28px 32px; flex: 1; min-height: 0; overflow: hidden;
         display: flex; flex-direction: column; }
  main > .cards, main > .card, main > h2 { flex: 0 0 auto; }   /* 只有日志区可被压缩 */
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
           gap: 14px; margin-bottom: 14px; }
  .card { background: #111c2e; border: 1px solid #24344d; border-radius: 10px;
          padding: 14px 18px; }
  .card .k { font-size: 12px; color: #7c8ba1; margin-bottom: 6px; }
  .card .v { font-size: 17px; font-weight: 600; }
  .card .v.ok   { color: #34d399; }
  .card .v.wait { color: #fbbf24; }
  .card .v.err  { color: #f87171; }
  .card .sub { font-size: 12px; color: #7c8ba1; margin-top: 4px;
               word-break: break-all; }
  .sel { width: 100%; padding: 6px 10px; border-radius: 8px; background: #0d1626;
         color: #e2e8f0; border: 1px solid #24344d; font-size: 14px; box-sizing: border-box; }
  .sel:focus { outline: 1px solid #3b82f6; }
  .btn { padding: 6px 14px; border-radius: 8px; background: #1e293b; color: #e2e8f0;
         border: 1px solid #24344d; font-size: 14px; cursor: pointer; white-space: nowrap; }
  .btn:hover { background: #273549; }
  .btn:disabled { opacity: .5; cursor: default; }
  .setrow { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 10px; }
  .setitem { flex: 1 1 240px; }
  h2 { font-size: 14px; color: #7c8ba1; margin: 18px 0 8px; font-weight: 600; }
  pre, code { font-family: Consolas, Menlo, monospace; }
  #logs { background: #0d1626; border: 1px solid #24344d; border-radius: 8px;
          padding: 10px 14px; font-size: 12px; line-height: 1.7; color: #94a3b8;
          flex: 1; min-height: 0; overflow-y: auto; white-space: pre-wrap; }
  footer { text-align: center; color: #475569; font-size: 12px; padding: 8px 0 24px; }
</style>
</head>
<body>
<header>
  <h1>ESP32 状态屏 Bridge</h1>
  <span class="badge" id="badge">加载中…</span>
</header>
<main>
  <div class="cards">
    <div class="card"><div class="k">串口设备</div>
      <div class="v" id="c_serial">-</div><div class="sub" id="c_serial_sub"></div></div>
    <div class="card"><div class="k">串口状态</div>
      <div class="v" id="c_open">-</div><div class="sub" id="c_open_sub"></div></div>
    <div class="card"><div class="k">数据推送</div>
      <div class="v" id="c_tx">-</div><div class="sub" id="c_tx_sub"></div></div>
    <div class="card"><div class="k">进程已运行</div>
      <div class="v" id="c_up">-</div><div class="sub" id="c_up_sub"></div></div>
  </div>
  <div class="card" style="margin-bottom:16px">
    <div class="k">设备设置（选择即生效并保存，重启后保留）</div>
    <div class="setrow">
      <div class="setitem"><div class="k">串口设备</div>
        <div style="display:flex;gap:8px">
          <select id="ser_sel" class="sel"></select>
          <button id="ser_refresh" class="btn" type="button" title="重新检测串口设备（如刚插入的设备）">刷新</button>
        </div></div>
      <div class="setitem"><div class="k">数据界面（uiType）</div><select id="ui_sel" class="sel">
        <option value="default">经典布局（IP 大字居中）</option>
        <option value="card">分区卡片布局</option>
      </select></div>
    </div>
    <div class="sub">串口下拉列出当前检测到的设备，点右侧「刷新」可重新检测（例如刚插入的设备）；切换串口自动重新打开，设备不存在时自动等待重连；配置保存于 bridge.conf，重启后保留</div>
  </div>
  <h2>运行日志（最近 60 条，最新在最上；每 10 条记 1 条 TX 内容）</h2>
  <div id="logs">-</div>
</main>
<footer>v<span id="f_ver">-</span> · 推送周期 <span id="f_iv">1</span>s · 数据界面 <span id="f_ui">-</span> · 状态页端口 <span id="f_port">-</span></footer>
<script>
function fmtUp(s) {
  if (s < 60) return s + " 秒";
  if (s < 3600) return Math.floor(s/60) + " 分 " + (s%60) + " 秒";
  return Math.floor(s/86400) + " 天 " + Math.floor(s%86400/3600) + " 时 "
       + Math.floor(s%3600/60) + " 分";
}
function esc(t) {
  return (t || "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
}
function refresh(force) {
  return fetch("/api/status").then(r => r.json()).then(s => {
    const badge = document.getElementById("badge");
    if (s.serial_open) { badge.textContent = "运行中 · 正在推送"; badge.className = "badge ok"; }
    else { badge.textContent = "运行中 · 等待串口"; badge.className = "badge wait"; }

    document.getElementById("c_serial").textContent = s.serial_dev;
    document.getElementById("c_serial_sub").textContent =
        "发送周期 " + s.push_interval + "s";

    const open = document.getElementById("c_open");
    if (s.serial_open) { open.textContent = "已打开"; open.className = "v ok"; }
    else { open.textContent = "等待设备"; open.className = "v wait"; }
    document.getElementById("c_open_sub").textContent =
        s.serial_error ? "错误：" + s.serial_error : "串口不可用时自动重连";

    const tx = document.getElementById("c_tx");
    if (s.tx_last_time) {
      const age = Math.max(0, Math.round(s.now - s.tx_last_time));
      tx.textContent = "累计 " + s.tx_total + " 行";
      tx.className = age <= 5 ? "v ok" : "v wait";
      document.getElementById("c_tx_sub").textContent = "最近发送：" + age + " 秒前";
    } else {
      tx.textContent = "尚未发送"; tx.className = "v wait";
      document.getElementById("c_tx_sub").textContent = "";
    }

    document.getElementById("c_up").textContent = fmtUp(s.process_uptime);
    document.getElementById("c_up_sub").textContent =
        new Date(s.started_at * 1000).toLocaleString();

    document.getElementById("logs").textContent =
        (s.logs || []).slice().reverse().join("\\n") || "（暂无）";
    document.getElementById("f_ver").textContent = s.version;
    document.getElementById("f_iv").textContent = s.push_interval;
    document.getElementById("f_ui").textContent = s.ui_type;
    document.getElementById("f_port").textContent = s.status_port;
    const sel = document.getElementById("ui_sel");
    if (sel && !sel.matches(":focus")) sel.value = s.ui_type;
    const serSel = document.getElementById("ser_sel");
    if (serSel && (force || !serSel.matches(":focus"))) {
      const ports = (s.serial_ports || []).slice();
      if (ports.indexOf(s.serial_dev) < 0) ports.unshift(s.serial_dev);
      const opts = ports.map(p => `<option value="${esc(p)}">${esc(p)}</option>`).join("");
      if (serSel.innerHTML !== opts) serSel.innerHTML = opts;
      serSel.value = s.serial_dev;
    }
  }).catch(() => {
    const badge = document.getElementById("badge");
    badge.textContent = "无法获取状态"; badge.className = "badge";
  });
}
refresh();
setInterval(refresh, 2000);
document.getElementById("ui_sel").onchange = function () {
  fetch("/api/ui_type", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ui_type: this.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) alert("设置失败，请查看日志");
    refresh();
  }).catch(() => { alert("设置失败：无法连接"); });
};
document.getElementById("ser_sel").onchange = function () {
  fetch("/api/serial_dev", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ serial_dev: this.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) alert("串口设置失败，请查看日志");
    refresh();
  }).catch(() => { alert("设置失败：无法连接"); });
};
document.getElementById("ser_refresh").onclick = function () {
  const btn = this;
  btn.disabled = true;
  refresh(true).finally(() => { btn.disabled = false; });
};
</script>
</body>
</html>
"""

def detect_ports():
    """列出串口设备：/dev/ttyACM*、/dev/ttyUSB*，以及不与二者重复的 /dev/serial/by-id/*。
    by-id 下的符号链接通常指向同一个 tty 设备（如 ESP32 的 USB JTAG/Serial 调试单元
    会同时枚举出 /dev/ttyACM0 和一条很长的 by-id 路径），同设备时只保留短路径。"""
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
        "started_at": STATE["started_at"],
        "process_uptime": int(now - STATE["started_at"]),
        "version": VERSION,
        "push_interval": PUSH_INTERVAL,
        "status_port": STATUS_PORT,
        "ui_type": UI_TYPE,
        "serial_ports": detect_ports(),
        "now": now,
        "logs": logs[-60:],
    }

class StatusHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = STATUS_PAGE.encode("utf-8")
            ctype = "text/html; charset=utf-8"
        elif self.path == "/api/status":
            body = json.dumps(snapshot(), ensure_ascii=False).encode("utf-8")
            ctype = "application/json; charset=utf-8"
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path == "/api/ui_type":
            key, val = "ui_type", "ui_type"
        elif self.path == "/api/serial_dev":
            key, val = "serial_dev", "serial_dev"
        else:
            self.send_response(404)
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, TypeError, json.JSONDecodeError):
            body = {}
        if not isinstance(body, dict):
            body = {}
        ok = set_ui_type(body.get(val, "")) if key == "ui_type" \
            else set_serial_dev(body.get(val, ""))
        payload = json.dumps({"ok": ok, key: body.get(val, "")}).encode("utf-8")
        self.send_response(200 if ok else 400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        pass               # 访问日志不进 bridge.log

def _rewrite_conf(key, value):
    """回写 bridge.conf 中某个 KEY= 行（不存在则追加）；失败仅记日志，不影响本次切换。"""
    if not CONF_FILE:
        return
    try:
        lines = []
        replaced = False
        if os.path.exists(CONF_FILE):
            with open(CONF_FILE, encoding="utf-8") as f:
                for line in f:
                    if line.startswith(key + "="):
                        lines.append(f"{key}={value}\n")
                        replaced = True
                    else:
                        lines.append(line)
        if not replaced:
            lines.append(f"{key}={value}\n")
        tmp = CONF_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(lines)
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


# 状态页请求切换串口时置位，由主循环安全地关闭旧 fd 并按新设备重开
REOPEN = {"requested": False}


def set_serial_dev(dev):
    """状态页切换串口设备：校验 /dev/ 路径，回写配置，并请求主循环重开串口。"""
    global SERIAL
    dev = (dev or "").strip()
    if not re.fullmatch(r"/dev/[A-Za-z0-9_./+-]+", dev):
        return False
    if dev == SERIAL:
        return True
    SERIAL = dev
    STATE["serial_dev"] = dev
    _rewrite_conf("SERIAL_DEV", dev)
    REOPEN["requested"] = True
    log(f"串口设备已切换为: {dev}，正在重新打开...")
    return True


def start_status_server():
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", STATUS_PORT), StatusHandler)
    except OSError as e:
        log(f"状态页启动失败（端口 {STATUS_PORT} 被占用？{e}），串口推送不受影响")
        return
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    log(f"状态页已启动: http://<NAS-IP>:{STATUS_PORT}/")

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

# ---------------------------------------------------------------- 串口：循环等待，绝不退出
def open_serial():
    """打开串口并配置为 115200 原始模式，失败则每 2 秒重试（设备未插/权限问题都不退出）。"""
    while True:
        try:
            fd = os.open(SERIAL, os.O_RDWR | getattr(os, "O_NOCTTY", 0)
                         | getattr(os, "O_NONBLOCK", 0))
            try:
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
            except termios.error:
                pass          # 个别驱动不支持完整 termios 属性，USB CDC 下不影响写入
            STATE["serial_open"] = True
            STATE["serial_error"] = ""
            log(f"串口已打开: {SERIAL}")
            return fd
        except OSError as e:
            STATE["serial_open"] = False
            STATE["serial_error"] = str(e)
            log(f"串口 {SERIAL} 暂不可用（{e}），2秒后重试...")
            time.sleep(2)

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

# ---------------------------------------------------------------- 主循环
def main():
    log(f"启动 ESP32 OLED bridge (fpk)  串口={SERIAL}  周期={PUSH_INTERVAL}s")
    start_status_server()
    fd = open_serial()
    round_no = 0
    while True:
        if REOPEN["requested"]:             # 状态页切换了串口设备：关旧 fd，按新设备重开
            REOPEN["requested"] = False
            log(f"按状态页请求切换到串口 {SERIAL}")
            try:
                os.close(fd)
            except OSError:
                pass
            STATE["serial_open"] = False
            fd = open_serial()
        round_no += 1
        try:
            rx, tx = net_speeds()
            d = dict(
                ip=lan_ip(), port=5666,
                cpu=cpu_usage(), mem=mem_pct(),
                cputemp=cpu_temp(), uptime=uptime_s(),
                rx=rx, tx=tx, ts=int(time.time()), online=True,
                uiType=UI_TYPE,
            )
            line = (json.dumps(d, separators=(",", ":")) + "\n").encode()
            try:
                os.write(fd, line)
                STATE["tx_total"] += 1
                STATE["tx_last_time"] = time.time()
                STATE["tx_last_line"] = line.decode(errors="replace").strip()
                STATE["tx_ok"] = True
            except BlockingIOError:
                pass          # 设备暂时写不进（缓冲满），本轮丢弃，下个周期重试
            if round_no % 10 == 1:          # 每10条记一次日志，避免日志膨胀
                log(f"TX -> {STATE['tx_last_line']}")
        except OSError as e:                # 串口被拔 / 写入失败：关闭重开
            STATE["tx_ok"] = False
            log(f"串口写入失败（{e}），重新打开串口...")
            try:
                os.close(fd)
            except OSError:
                pass
            fd = open_serial()
        except Exception as e:
            log(f"出错: {type(e).__name__}: {e}")
        time.sleep(PUSH_INTERVAL)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("收到中断，退出")
        sys.exit(0)
