#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 fpk 应用图标 ICON_256.PNG / ICON.PNG（64x64）。

零第三方依赖（zlib + struct 手写 PNG）。设计：
  - 圆角方形图标（四角透明），纯黑背景
  - 中间一块青蓝描边的圆角 OLED 屏
  - 屏内横向单行文字 "fnOS IP"（fnOS 白色、IP 青色，3x7 像素字体）
"""

import os
import struct
import zlib

SIZE = 256
R_ICON = 56          # 图标圆角半径
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "esp32-oled-bridge")

# 3x7 像素字体（横向单行 "fnOS IP"）
FONT3X7 = {
    "f": ["011", "100", "111", "100", "100", "100", "100"],
    "n": ["101", "111", "101", "101", "101", "101", "101"],
    "O": ["111", "101", "101", "101", "101", "101", "111"],
    "S": ["111", "100", "100", "111", "001", "001", "111"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "P": ["111", "101", "101", "111", "100", "100", "100"],
}

BLACK  = (0, 0, 0)          # 图标纯黑背景
BEZEL  = (56, 189, 248)     # 屏幕边框青蓝
SCREEN = (4, 12, 24)        # OLED 屏底色（近黑，与背景区分）
CYAN   = (34, 211, 238)     # IP 大字
WHITE  = (241, 245, 249)    # fnOS 字样

img = [bytearray(4 * SIZE) for _ in range(SIZE)]   # RGBA，初始全透明

def px(x, y, c, a=255):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        i = 4 * x
        img[y][i]     = c[0]
        img[y][i + 1] = c[1]
        img[y][i + 2] = c[2]
        img[y][i + 3] = a

def in_rounded(x, y, x0, y0, x1, y1, r):
    """点是否在圆角矩形内。"""
    if x < x0 or x >= x1 or y < y0 or y >= y1:
        return False
    cx = min(max(x, x0 + r), x1 - 1 - r)
    cy = min(max(y, y0 + r), y1 - 1 - r)
    dx, dy = x - cx, y - cy
    return dx * dx + dy * dy <= r * r

def fill_rounded(x0, y0, x1, y1, r, c, a=255):
    for y in range(max(0, y0), min(SIZE, y1)):
        for x in range(max(0, x0), min(SIZE, x1)):
            if in_rounded(x, y, x0, y0, x1, y1, r):
                px(x, y, c, a)

def fill(x0, y0, x1, y1, c, a=255):
    for y in range(max(0, y0), min(SIZE, y1)):
        for x in range(max(0, x0), min(SIZE, x1)):
            px(x, y, c, a)

def text_width(text, scale):
    w = 0
    for ch in text:
        w += (2 if ch == " " else 4) * scale
    return max(0, w - scale)          # 末字符不含尾随间隔

def draw_text(text, x, y, font, scale, c):
    for ch in text:
        if ch == " ":
            x += 2 * scale
            continue
        rows = font.get(ch)
        if rows:
            for ry, row in enumerate(rows):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        fill(x + rx * scale, y + ry * scale,
                             x + (rx + 1) * scale, y + (ry + 1) * scale, c)
        x += 4 * scale

def render():
    # 圆角方形纯黑底
    fill_rounded(0, 0, SIZE, SIZE, R_ICON, BLACK)

    # 圆角 OLED 屏（横置 128x64 比例），青蓝描边
    sx0, sy0, sx1, sy1 = 24, 64, 232, 192
    fill_rounded(sx0, sy0, sx1, sy1, 12, BEZEL)
    fill_rounded(sx0 + 6, sy0 + 6, sx1 - 6, sy1 - 6, 8, SCREEN)

    # 横向单行文字：fnOS（白） + IP（青），屏内上下居中
    scale = 6
    gap = 3 * scale
    w_fnos = text_width("fnOS", scale)
    w_ip = text_width("IP", scale)
    x = (SIZE - (w_fnos + gap + w_ip)) // 2
    y = (sy0 + sy1) // 2 - (7 * scale) // 2
    draw_text("fnOS", x, y, FONT3X7, scale, WHITE)
    draw_text("IP", x + w_fnos + gap, y, FONT3X7, scale, CYAN)

def downsample(src, factor):
    """alpha 预乘的 box 降采样，256 → 64，圆角边缘干净。"""
    n = SIZE // factor
    out = [bytearray(4 * n) for _ in range(n)]
    for y in range(n):
        for x in range(n):
            r = g = b = a = 0
            for dy in range(factor):
                row = src[y * factor + dy]
                base = 4 * x * factor
                for dx in range(factor):
                    i = base + 4 * dx
                    pa = row[i + 3]
                    r += row[i] * pa
                    g += row[i + 1] * pa
                    b += row[i + 2] * pa
                    a += pa
            o = 4 * x
            if a == 0:
                out[y][o + 3] = 0
            else:
                out[y][o]     = r // a
                out[y][o + 1] = g // a
                out[y][o + 2] = b // a
                out[y][o + 3] = a // (factor * factor)
    return out

def write_png(path, w, h, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)

def main():
    render()
    os.makedirs(OUT_DIR, exist_ok=True)
    write_png(os.path.join(OUT_DIR, "ICON_256.PNG"), SIZE, SIZE, img)
    write_png(os.path.join(OUT_DIR, "ICON.PNG"), 64, 64, downsample(img, 4))
    ui_img = os.path.join(OUT_DIR, "app", "ui", "images")
    os.makedirs(ui_img, exist_ok=True)
    write_png(os.path.join(ui_img, "icon_64.png"), 64, 64, downsample(img, 4))
    write_png(os.path.join(ui_img, "icon_256.png"), SIZE, SIZE, img)
    print(f"icons written to {os.path.normpath(OUT_DIR)} (含 app/ui/images/)")

if __name__ == "__main__":
    main()
