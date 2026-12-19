#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ESP32-C3 小屏串口回读当前画布原始像素并保存为 PNG（核对真机实际显示布局用）。

原理：固件 2.3.1+ 支持串口诊断命令 {"cmd":"screenshot"}，返回文本头 "SCREENSHOT:25600\\n"
加 160×80×2 字节小端 RGB565 帧缓冲（与刷屏内容同源的画布像素，不是网页模拟图）。

用法（需本机装有 pyserial：python -m pip install pyserial）：
  python esp32_screen/esp32c3_mini_0.96tft/tools/screen_capture.py COM4
  python esp32_screen/esp32c3_mini_0.96tft/tools/screen_capture.py /dev/ttyACM0 out.png --scale 4

注意：Windows 串口为独占打开。若 exe / bridge 正在推送占用同一 COM 口，直接运行本脚本会提示
串口打不开；此时请改用状态页「真机屏幕画面」卡片的「抓取当前屏幕」按钮（由推送进程代为回读，
不影响推送），或先停止推送程序再抓图。
"""

import argparse
import struct
import sys
import time
import zlib

try:
    import serial
except ImportError:
    print("缺少 pyserial，请先执行: python -m pip install pyserial")
    sys.exit(1)

EXPECTED_LEN = 160 * 80 * 2


def rgb565_to_png_bytes(raw, w=160, h=80, scale=4):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    out_w, out_h = w * scale, h * scale
    rows = bytearray()
    row_bytes = bytearray(out_w * 3)
    for y in range(h):
        base = y * w * 2
        pos = 0
        for x in range(w):
            i = base + x * 2
            c = raw[i] | (raw[i + 1] << 8)
            r5, g6, b5 = (c >> 11) & 0x1F, (c >> 5) & 0x3F, c & 0x1F
            r = (r5 << 3) | (r5 >> 2)
            g = (g6 << 2) | (g6 >> 4)
            b = (b5 << 3) | (b5 >> 2)
            for _ in range(scale):
                row_bytes[pos] = r
                row_bytes[pos + 1] = g
                row_bytes[pos + 2] = b
                pos += 3
        line = b"\x00" + bytes(row_bytes)
        for _ in range(scale):
            rows += line
    ihdr = struct.pack(">IIBBBBB", out_w, out_h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def capture(port, baud=115200, timeout=8.0):
    s = serial.Serial()
    s.port = port
    s.baudrate = baud
    s.timeout = 0.1
    s.dtr = False
    s.rts = False
    try:
        s.open()
    except serial.SerialException as e:
        print(f"打不开串口 {port}: {e}")
        print("提示：若 Fnfo exe / bridge 正在占用该串口，请改用状态页「抓取当前屏幕」按钮，或先停止推送程序。")
        sys.exit(2)
    try:
        s.dtr = False
        s.rts = False
        s.reset_input_buffer()
        s.write(b'{"cmd":"screenshot"}\n')
        s.flush()

        deadline = time.monotonic() + timeout
        buf = bytearray()
        magic = b"SCREENSHOT:"
        while time.monotonic() < deadline:
            chunk = s.read(4096)
            if chunk:
                buf.extend(chunk)
            pos = buf.find(magic)
            if pos < 0:
                continue
            nl = buf.find(b"\n", pos)
            if nl < 0:
                continue
            try:
                n = int(bytes(buf[pos + len(magic):nl]).decode("ascii").strip())
            except ValueError:
                n = 0
            if n != EXPECTED_LEN:
                print(f"回传长度异常：{n}（期望 {EXPECTED_LEN}），固件可能过旧")
                sys.exit(3)
            start = nl + 1
            if len(buf) - start >= n:
                return bytes(buf[start:start + n])
        print(f"回读超时（{timeout:.0f}s 未收满 {EXPECTED_LEN} 字节）")
        print("提示：请确认固件版本 ≥ 2.3.1、USB 串口为数据推送同一端口，且串口监视器已关闭。")
        sys.exit(4)
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="回读 ESP32 真机屏幕 160×80 像素并保存 PNG（需 2.3.1+ 固件）")
    ap.add_argument("port", help="串口名，如 Windows COM4 或 Linux /dev/ttyACM0")
    ap.add_argument("out", nargs="?", default="screen_capture.png", help="输出 PNG 路径（默认 screen_capture.png）")
    ap.add_argument("--scale", type=int, default=4, help="整数放大倍数（默认 4，输出 640×320 像素锐利图）")
    args = ap.parse_args()

    scale = max(1, min(8, args.scale))
    raw = capture(args.port)
    png = rgb565_to_png_bytes(raw, scale=scale)
    with open(args.out, "wb") as f:
        f.write(png)
    print(f"已保存真机像素截图：{args.out}（原始 160×80，放大 {scale} 倍，{len(png)} 字节）")


if __name__ == "__main__":
    main()
