#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fnOS -> ESP32 OLED 桥接脚本（USB 串口版 / 本机数据直读版）

运行在 fnOS（Debian）主机上：
  - CPU / 内存 / 温度 / 运行时间 / 网速 全部直接读取 /proc、/sys，不依赖 fnOS API，无需登录
  - 每 1 秒把一行 JSON 写到 USB 串口（/dev/ttyACM0，ESP32-C3 原生 USB CDC），ESP32 收到后刷新 OLED
  - 串口不存在/中途断开时自动等待重连，进程永不退出
  - 日志同时输出到控制台和日志文件

用法:
  SERIAL_DEV=/dev/ttyACM0 LOG_FILE=~/fnos-bridge/bridge.log UI_TYPE=bars \
      python3 -u fnos_bridge.py

UI_TYPE 决定 ESP32 的数据显示界面：default（缺省，经典三段式，IP 大字居中）/
card（分区卡片式，蓝顶 IP + CPU/内存分区 + 深色页脚）/
bars（进度条卡片：CPU/内存进度条 + 温度/网速 + 设备名页脚）/
dash（深色仪表盘：设备名 + 时钟 + 双进度条 + 网速/IP，无「在线」字样）/
eva（E 型号唯一参考数据屏，需 fnfo20 2.3.9+ 固件，旧固件回退 card）/
d1（D1 蓝青复古电视 OSD 屏）/ d2（D2 品牌粉信号电平台），均需 fnfo20 2.3.10+ 固件，旧固件回退 card；
tiga（F 光之色带平直光条屏：红/蓝紫 19 段拉直光带由中心向两侧展开、无蓝点，需 fnfo20 2.3.15+ 固件，旧固件回退 card）；
非法值按 default 处理。
配合 systemd 常驻见方案文档。
"""

import json, os, re, socket, time
import serial

UI_TYPES  = ("default", "card", "bars", "dash", "eva", "d1", "d2", "tiga")
UI_TYPE   = os.environ.get("UI_TYPE", "default").strip().lower()
if UI_TYPE not in UI_TYPES:
    UI_TYPE = "default"

SERIAL    = os.environ.get("SERIAL_DEV", "/dev/ttyACM0")
LOG_FILE  = os.environ.get("LOG_FILE",
                           os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "bridge.log"))
HOST_PROC = "/proc"
HOST_SYS  = "/sys"
PUSH_INTERVAL = 1.0          # 推送周期（秒）
DEVICE_NAME = (socket.gethostname() or "NAS").strip()[:20] or "NAS"   # 屏幕页脚左侧显示

# ---------------------------------------------------------------- 日志
def log(m):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {m}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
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

# ---------------------------------------------------------------- 串口：循环等待，绝不退出
def open_serial():
    while True:
        try:
            s = serial.Serial(SERIAL, 115200, timeout=1)
            log(f"串口已打开: {s.name}")
            return s
        except serial.SerialException as e:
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
    except FileNotFoundError:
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
    log(f"启动 fnOS OLED bridge  串口={SERIAL}  日志={LOG_FILE}")
    ser = open_serial()
    round_no = 0
    while True:
        round_no += 1
        try:
            rx, tx = net_speeds()
            d = dict(
                ip=lan_ip(), port=5666,
                cpu=cpu_usage(), mem=mem_pct(),
                cputemp=cpu_temp(), uptime=uptime_s(),
                rx=rx, tx=tx, ts=int(time.time()), online=True,
                uiType=UI_TYPE,
                name=DEVICE_NAME,
            )
            line = json.dumps(d, separators=(",", ":"))
            ser.write((line + "\n").encode())
            if round_no % 10 == 1:          # 每10条记一次日志，避免日志膨胀
                log(f"TX -> {line}")
        except serial.SerialException as e:
            log(f"串口写入失败（{e}），重新打开串口...")
            try:
                ser.close()
            except Exception:
                pass
            ser = open_serial()
        except Exception as e:
            log(f"出错: {type(e).__name__}: {e}")
        time.sleep(PUSH_INTERVAL)

if __name__ == "__main__":
    main()
