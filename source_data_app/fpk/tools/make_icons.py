#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 fpk 应用图标 ICON_256.PNG / ICON.PNG（64x64），并同步 app/ui/images 副本。

零第三方依赖（zlib + struct 手写 PNG）。文字由 stamp_ip_text.ps1 用系统字体
（GDI+）渲染——不用手绘字形，保证是标准字；文字戳印这一步需在 Windows 上执行。
其余为 Fluent 风格设计（256 坐标系，3x 超采样渲染）：
  - 圆角方形图标（四角透明），对角青蓝渐变底 #0E7C8C -> #106EBC，顶部高光
  - 白色面板（垂直渐变）带柔和投影 = 小屏正面，内嵌深色 OLED 屏（垂直渐变）
  - 面板下方 6 条竖向透气孔
  - 屏内「IP」（青色 #2ED3EE，系统字体实色文字，无辉光）
"""

import os
import shutil
import struct
import subprocess
import tempfile
import zlib

SIZE = 256
SS = 3
S = SIZE * SS  # 768 超采样画布

R_TILE = 57            # 图标圆角半径（256 空间）
FACE = (24, 24, 232, 232, 44)    # 白色面板（小屏正面）x0,y0,x1,y1,r
SCREEN = (44, 44, 212, 162, 18)  # OLED 屏
VENT_COLOR = (17, 45, 69)  # #112D45
VENTS = [(64, 183, 72, 211, 4), (88, 183, 96, 211, 4), (112, 183, 120, 211, 4),
         (136, 183, 144, 211, 4), (160, 183, 168, 211, 4), (184, 183, 192, 211, 4)]  # 竖向透气孔（居中聚拢）

TEAL0 = (14, 124, 140)
TEAL1 = (16, 110, 188)
CARD0 = (255, 255, 255)
CARD1 = (221, 241, 250)
SCR0 = (12, 26, 41)
SCR1 = (18, 48, 73)
SHADOW = (6, 42, 58)

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "esp32-oled-bridge")

canvas = [bytearray(4 * S) for _ in range(S)]


def ss(v):
    return int(round(v * SS))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def mix(c0, c1, t):
    t = clamp(t, 0.0, 1.0)
    return (int(c0[0] + (c1[0] - c0[0]) * t),
            int(c0[1] + (c1[1] - c0[1]) * t),
            int(c0[2] + (c1[2] - c0[2]) * t))


def rr_cov(px, py, box):
    """圆角矩形 SDF 覆盖率（SS 空间坐标，约 1SS 像素抗锯齿）。"""
    x0, y0, x1, y1, r = box
    cxm = (x0 + x1) / 2.0
    cym = (y0 + y1) / 2.0
    hw = (x1 - x0) / 2.0 - r
    hh = (y1 - y0) / 2.0 - r
    qx = max(abs(px - cxm) - hw, 0.0)
    qy = max(abs(py - cym) - hh, 0.0)
    d = (qx * qx + qy * qy) ** 0.5 + min(max(qx, qy), 0.0) - r
    return clamp(0.5 - d, 0.0, 1.0)


def blend_px(img, x, y, r, g, b, a):
    """ premultiplied over：src 先预乘再叠到 dst。"""
    row = img[y]
    i = 4 * x
    ia = 255 - a
    row[i] = min(255, (r * a + 127) // 255 + (row[i] * ia) // 255)
    row[i + 1] = min(255, (g * a + 127) // 255 + (row[i + 1] * ia) // 255)
    row[i + 2] = min(255, (b * a + 127) // 255 + (row[i + 2] * ia) // 255)
    row[i + 3] = min(255, a + (row[i + 3] * ia) // 255)


def paint(img, x0, y0, x1, y1, shader):
    """shader(px, py) -> (r, g, b, a)（直色 + alpha），按覆盖率混合。"""
    for y in range(max(0, y0), min(S, y1)):
        for x in range(max(0, x0), min(S, x1)):
            c = shader(x + 0.5, y + 0.5)
            if c is None:
                continue
            blend_px(img, x, y, c[0], c[1], c[2], c[3])


def make_layer():
    return [bytearray(4 * S) for _ in range(S)]


def composite(img, layer, x0, y0, x1, y1):
    for y in range(max(0, y0), min(S, y1)):
        drow = img[y]
        srow = layer[y]
        for x in range(max(0, x0), min(S, x1)):
            i = 4 * x
            sa = srow[i + 3]
            if sa == 0:
                continue
            ia = 255 - sa
            drow[i] = min(255, srow[i] + (drow[i] * ia) // 255)
            drow[i + 1] = min(255, srow[i + 1] + (drow[i + 1] * ia) // 255)
            drow[i + 2] = min(255, srow[i + 2] + (drow[i + 2] * ia) // 255)
            drow[i + 3] = min(255, sa + (drow[i + 3] * ia) // 255)


def blur(img, x0, y0, x1, y1, r, passes=2):
    """区域盒式模糊（滑动窗口，可迭代多次近似高斯）。"""
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(S, x1)
    y1 = min(S, y1)
    w = 2 * r + 1
    for _ in range(passes):
        # 水平
        tmp = [bytearray(4 * (x1 - x0)) for _ in range(y1 - y0)]
        for yi in range(y1 - y0):
            row = img[y0 + yi]
            trow = tmp[yi]
            s0 = s1 = s2 = s3 = 0
            for i in range(x0, min(x0 + w, x1)):
                s0 += row[4 * i]
                s1 += row[4 * i + 1]
                s2 += row[4 * i + 2]
                s3 += row[4 * i + 3]
            for x in range(x0, x1):
                j = 4 * (x - x0)
                trow[j] = s0 // w
                trow[j + 1] = s1 // w
                trow[j + 2] = s2 // w
                trow[j + 3] = s3 // w
                out_i = x - r
                in_i = x + r + 1
                if x0 <= out_i < x1:
                    s0 -= row[4 * out_i]
                    s1 -= row[4 * out_i + 1]
                    s2 -= row[4 * out_i + 2]
                    s3 -= row[4 * out_i + 3]
                if x0 <= in_i < x1:
                    s0 += row[4 * in_i]
                    s1 += row[4 * in_i + 1]
                    s2 += row[4 * in_i + 2]
                    s3 += row[4 * in_i + 3]
        for yi in range(y1 - y0):
            img[y0 + yi][4 * x0:4 * x1] = tmp[yi]
        # 垂直
        tmp = [bytearray(4 * (y1 - y0)) for _ in range(x1 - x0)]
        for xi in range(x1 - x0):
            x = x0 + xi
            tcol = tmp[xi]
            s0 = s1 = s2 = s3 = 0
            for y in range(y0, min(y0 + w, y1)):
                s0 += img[y][4 * x]
                s1 += img[y][4 * x + 1]
                s2 += img[y][4 * x + 2]
                s3 += img[y][4 * x + 3]
            for y in range(y0, y1):
                j = 4 * (y - y0)
                tcol[j] = s0 // w
                tcol[j + 1] = s1 // w
                tcol[j + 2] = s2 // w
                tcol[j + 3] = s3 // w
                out_y = y - r
                in_y = y + r + 1
                if y0 <= out_y < y1:
                    s0 -= img[out_y][4 * x]
                    s1 -= img[out_y][4 * x + 1]
                    s2 -= img[out_y][4 * x + 2]
                    s3 -= img[out_y][4 * x + 3]
                if y0 <= in_y < y1:
                    s0 += img[in_y][4 * x]
                    s1 += img[in_y][4 * x + 1]
                    s2 += img[in_y][4 * x + 2]
                    s3 += img[in_y][4 * x + 3]
        for xi in range(x1 - x0):
            x = x0 + xi
            tcol = tmp[xi]
            for yi in range(y1 - y0):
                img[y0 + yi][4 * x:4 * x + 4] = tcol[4 * yi:4 * yi + 4]


def tile_shader(px, py):
    cov = rr_cov(px, py, (0, 0, ss(256), ss(256), ss(R_TILE)))
    if cov <= 0:
        return None
    t = (px + py) / (2.0 * S)
    r, g, b = mix(TEAL0, TEAL1, t)
    return (r, g, b, int(255 * cov))


def sheen_shader(py):
    if py >= ss(84):
        return None
    a = int(255 * 0.3 * (1.0 - py / ss(84)))
    if a <= 0:
        return None
    return (255, 255, 255, a)


def vgrad_shader(box, c0, c1):
    x0, y0, x1, y1, r = box
    ys, ye = ss(y0), ss(y1)
    xs, xe = ss(x0), ss(x1)

    def shader(px, py):
        cov = rr_cov(px, py, (xs, ys, xe, ye, ss(r)))
        if cov <= 0:
            return None
        t = (py - ys) / float(ye - ys)
        r_, g_, b_ = mix(c0, c1, t)
        return (r_, g_, b_, int(255 * cov))
    return shader


# 文字交给 GDI+（stamp_ip_text.ps1）用系统字体渲染，避免手绘字形。
# 超采样画布以 BGRA 原始位图文件与 PowerShell 交换，写回后继续降采样。
def stamp_text_with_font():
    d = tempfile.mkdtemp(prefix="icon-stamp-")
    try:
        raw = os.path.join(d, "canvas.bgra")
        with open(raw, "wb") as f:
            for row in canvas:
                buf = bytearray(4 * S)
                for x in range(S):
                    i = 4 * x
                    buf[i] = row[i + 2]         # B
                    buf[i + 1] = row[i + 1]     # G
                    buf[i + 2] = row[i]         # R
                    buf[i + 3] = row[i + 3]     # A
                f.write(buf)
        ps1 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stamp_ip_text.ps1")
        subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", ps1, "-Raw", raw], check=True)
        with open(raw, "rb") as f:
            out = f.read()
        o = 0
        for row in canvas:
            for x in range(S):
                i = 4 * x
                row[i] = out[o + 2]         # R
                row[i + 1] = out[o + 1]     # G
                row[i + 2] = out[o]         # B
                row[i + 3] = out[o + 3]     # A
                o += 4
    finally:
        shutil.rmtree(d, ignore_errors=True)


def render():
    ss_tile = (0, 0, ss(256), ss(256), ss(R_TILE))
    # 1. 青蓝渐变圆角底
    paint(canvas, 0, 0, S, S, tile_shader)
    # 2. 顶部高光（裁剪进圆角）
    paint(canvas, 0, 0, S, ss(84),
          lambda px, py: sheen_shader(py) if rr_cov(px, py, ss_tile) > 0.5 else None)
    # 3. 白色面板投影（偏移 + 模糊）
    layer = make_layer()
    fx, fy, fx2, fy2, fr = FRONT
    paint(layer, ss(fx), ss(fy) + ss(14), ss(fx2), ss(fy2) + ss(14),
          lambda px, py: (SHADOW[0], SHADOW[1], SHADOW[2], int(89 * rr_cov(px, py, (ss(fx), ss(fy) + ss(14), ss(fx2), ss(fy2) + ss(14), ss(fr)))))
          if rr_cov(px, py, (ss(fx), ss(fy) + ss(14), ss(fx2), ss(fy2) + ss(14), ss(fr))) > 0 else None)
    blur(layer, ss(fx) - ss(40), ss(fy) - ss(20), ss(fx2) + ss(40), ss(fy2) + ss(56), ss(12), 2)
    composite(canvas, layer, 0, 0, S, S)
    # 4. 白色面板（白色渐变）
    paint(canvas, ss(fx), ss(fy), ss(fx2), ss(fy2), vgrad_shader(FRONT, CARD0, CARD1))
    # 6. OLED 屏（深色渐变）
    sx, sy, sx2, sy2, sr = SCREEN
    paint(canvas, ss(sx), ss(sy), ss(sx2), ss(sy2), vgrad_shader(SCREEN, SCR0, SCR1))
    # 6.5 竖向透气孔
    for vbox in VENTS:
        paint(canvas, ss(vbox[0]), ss(vbox[1]), ss(vbox[2]), ss(vbox[3]),
              lambda px, py, b=vbox: (VENT_COLOR[0], VENT_COLOR[1], VENT_COLOR[2], int(255 * rr_cov(px, py, (ss(b[0]), ss(b[1]), ss(b[2]), ss(b[3]), ss(b[4])))))
              if rr_cov(px, py, (ss(b[0]), ss(b[1]), ss(b[2]), ss(b[3]), ss(b[4]))) > 0 else None)


def downsample(src, factor):
    """alpha 预乘的 box 降采样，圆角边缘干净。"""
    n = len(src) // factor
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
                out[y][o] = min(255, r // a)
                out[y][o + 1] = min(255, g // a)
                out[y][o + 2] = min(255, b // a)
                out[y][o + 3] = min(255, a // (factor * factor))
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
    stamp_text_with_font()
    os.makedirs(OUT_DIR, exist_ok=True)
    img256 = downsample(canvas, SS)
    img64 = downsample(img256, 4)
    write_png(os.path.join(OUT_DIR, "ICON_256.PNG"), SIZE, SIZE, img256)
    write_png(os.path.join(OUT_DIR, "ICON.PNG"), 64, 64, img64)
    ui_img = os.path.join(OUT_DIR, "app", "ui", "images")
    os.makedirs(ui_img, exist_ok=True)
    write_png(os.path.join(ui_img, "icon_64.png"), 64, 64, img64)
    write_png(os.path.join(ui_img, "icon_256.png"), SIZE, SIZE, img256)
    print("icons written to %s (含 app/ui/images/)" % os.path.normpath(OUT_DIR))


if __name__ == "__main__":
    main()
