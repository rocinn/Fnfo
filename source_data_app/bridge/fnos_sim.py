#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fnOS 模拟器 —— 在电脑上模拟 NAS 串口推送，测试 ESP32 OLED 显示

不依赖 NAS：任意电脑装好 pyserial，把已烧录的 ESP32 插到电脑 USB 口即可：
  python fnos_sim.py COM5           # Windows
  python3 fnos_sim.py /dev/ttyACM0  # Linux / macOS

行为与 fnos_bridge.py 同构：每 1 秒推送一行 JSON（字段一致），
其中 ts 用本机当前时间，cpu/mem/cputemp/rx/tx/uptime 做随机演化，
方便逐行核对屏幕上各布局内容的刷新。

第二个参数可指定 uiType（default / card / bars / dash / eva / d1 / d2 / tiga），或填 cycle 每 8 秒轮播，
验证 ESP32 动态切换数据显示界面：
  python fnos_sim.py COM5 cycle
Ctrl+C 停止后，屏幕应在 3 秒内显示"NAS离线，重连中..."（超时逻辑验证）。
"""

import json, random, socket, sys, time

DEVICE_NAME = (socket.gethostname() or "NAS").strip()[:20] or "NAS"   # 模拟推送实时本机主机名

import serial
from serial.tools import list_ports

BAUD = 115200
INTERVAL = 1.0
UI_TYPES = ["default", "card", "bars", "dash", "eva", "d1", "d2", "tiga"]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def walk(v, lo, hi, step):
    return clamp(v + random.uniform(-step, step), lo, hi)


def main():
    if len(sys.argv) < 2:
        print("用法: python fnos_sim.py <串口> [uiType] [colorsJSON]   例如 COM5 或 /dev/ttyACM0")
        print("uiType: default / card / bars / dash / eva / d1 / d2 / tiga，或 cycle 每 8 秒轮播八种界面（eva 需 2.3.9+，d1/d2 需 2.3.10+，tiga 需 2.3.15+）")
        print('colorsJSON: 可选，该布局的配色覆盖，如 \'{"head":"#FF8800"}\'（固件 2.3.5+ 生效）')
        ports = list(list_ports.comports())
        print("当前可用串口:")
        for p in ports:
            print(f"  {p.device}    {p.description}")
        if not ports:
            print("  （没找到任何串口，检查 USB 线是否数据线、驱动是否装好）")
        sys.exit(1)

    port = sys.argv[1]
    colors_arg = sys.argv[3] if len(sys.argv) > 3 else ""
    colors = None
    if colors_arg:
        try:
            colors = json.loads(colors_arg)
            if not isinstance(colors, dict):
                raise ValueError
        except ValueError:
            print("colorsJSON 解析失败：必须是 JSON 对象，如 '{\"head\":\"#FF8800\"}'")
            sys.exit(2)
    try:
        ser = serial.Serial(port, BAUD, timeout=1, write_timeout=2)
    except serial.SerialException as e:
        print(f"打不开串口 {port}: {e}")
        print("提示: 设备名/COM 号可能不对，或被 Arduino IDE 串口监视器等其他程序占用。")
        sys.exit(1)

    print(f"已打开 {ser.name}，每 {INTERVAL:g}s 推送一行模拟 JSON，Ctrl+C 退出")
    print("等待板子复位启动（打开串口会使 ESP32-C3 复位一次）...")
    time.sleep(2.5)
    ser.reset_input_buffer()
    st = dict(cpu=12.0, mem=35.0, temp=45, up=830000, rx=800000.0, tx=300000.0)
    ui_arg = sys.argv[2] if len(sys.argv) > 2 else "default"
    cycle = ui_arg == "cycle"
    ui_type = "default" if cycle else ui_arg
    n = 0
    try:
        while True:
            st["cpu"] = round(walk(st["cpu"], 0, 95, 10), 1)
            st["mem"] = round(walk(st["mem"], 8, 90, 3), 1)
            st["temp"] = round(walk(st["temp"], 38, 68, 2))
            st["up"] += int(INTERVAL)
            st["rx"] = clamp(st["rx"] * random.uniform(0.3, 1.8), 500, 3500000)
            st["tx"] = clamp(st["tx"] * random.uniform(0.3, 1.8), 500, 3500000)
            if cycle:
                ui_type = UI_TYPES[(n // 8) % len(UI_TYPES)]
            line = json.dumps(dict(
                ip="192.168.5.135", port=5666,
                cpu=st["cpu"], mem=st["mem"], cputemp=st["temp"],
                uptime=st["up"], rx=int(st["rx"]), tx=int(st["tx"]),
                ts=int(time.time()), online=True, uiType=ui_type,
                name=DEVICE_NAME, colors=colors,
            ), separators=(",", ":"))
            try:
                ser.write((line + "\n").encode())
            except serial.SerialTimeoutException:
                print("\n串口写入超时：板子没在收数据（可能正在复位/程序未运行），2 秒后重试...", flush=True)
                time.sleep(2)
                continue
            except serial.SerialException as e:
                print(f"\n串口写入失败（{e}），退出。屏幕应显示离线提示。")
                sys.exit(1)
            n += 1
            print(f"[{n:4d}] TX -> {line}", flush=True)
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n已停止。屏幕应在 3 秒内显示'NAS离线，重连中...'")


if __name__ == "__main__":
    main()
