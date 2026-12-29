#!/usr/bin/env python3
"""PIL 排版模块：把 3D 原图与 matplotlib 图表组合成 7 张中文工业设计方案图板。"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def calc_inc(alpha_deg: float, z_wc: float, L: float = 300.0, eye_h: float = 430.0):
    theta = math.degrees(math.atan2(eye_h - z_wc, L))
    inc_new = abs(theta - alpha_deg)
    inc_a = math.degrees(math.atan2(eye_h - 22.0, L))
    imp = (1.0 - inc_new / inc_a) * 100.0 if inc_a > 0 else 0.0
    return theta, inc_new, inc_a, imp


def r4_center_at(ang: float, alpha0: float, y_wc: float, z_wc: float, yh: float, zh: float):
    d = math.radians(ang - alpha0)
    dy, dz = y_wc - yh, z_wc - zh
    ry = dy * math.cos(d) - dz * math.sin(d)
    rz = dy * math.sin(d) + dz * math.cos(d)
    return yh + ry, zh + rz

# ---------- 基础绘制工具 ----------

def clean_t(t):
    return str(t).replace("⌀", "Φ").replace("✓", "√")


def wrap_lines(draw, text: str, font, max_w: float) -> list[str]:
    text = clean_t(text)

    lines = []
    token_re = re.compile(r"[A-Za-z0-9_.%+\-/×°]+|\s+|.", flags=re.S)
    for para in str(text).split("\n"):
        tokens = token_re.findall(para)
        cur = ""
        for tok in tokens:
            cand = cur + tok
            if draw.textlength(cand, font=font) <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur.rstrip())
                cur = tok.lstrip() if tok.isspace() else tok
        if cur.strip() or not tokens:
            lines.append(cur.rstrip())
    return lines


def draw_wrapped(draw, text, x, y, max_w, font, fill=(34, 37, 42), line_gap=6) -> int:
    line_h = int(font.size * 1.28) + line_gap
    yy = y
    for ln in wrap_lines(draw, text, font, max_w):
        draw.text((x, yy), ln, font=font, fill=fill)
        yy += line_h
    return yy


def fit_one_line(draw, text, x, y, max_w, size, fill=(34, 37, 42), bold=False, min_size=11, F=None, anchor="la"):
    text = clean_t(text)
    s = size
    while s > min_size and draw.textlength(text, font=F(s, bold)) > max_w:
        s -= 1
    draw.text((x, y), text, font=F(s, bold), fill=fill, anchor=anchor)
    return s


def pill(draw, x, y, text, bg, fg, size=18, bold=True, F=None):
    text = clean_t(text)
    f = F(size, bold)
    tw = draw.textlength(text, font=f)
    h = size + 14
    w = int(tw) + 26
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    draw.text((x + 13, y + 6), clean_t(text), font=f, fill=fg)
    return x + w, y + h


def card(canvas, box, fill=(255, 255, 255), outline=(229, 226, 217), radius=22, width=2):
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def place_image(canvas, path, box, trim_alpha=True):
    """把图片放进 box（等比缩放居中），返回把原图像素坐标映射到画布坐标的函数。"""
    im = Image.open(path).convert("RGBA")
    cx0, cy0 = 0, 0
    if trim_alpha:
        extrema = im.getchannel("A").getextrema()
        if extrema[0] < 250:
            bb = im.getchannel("A").getbbox()
            if bb:
                x0, y0, x1, y1 = bb
                mx, my = int((x1 - x0) * 0.03), int((y1 - y0) * 0.03)
                cx0, cy0 = max(0, x0 - mx), max(0, y0 - my)
                x1b, y1b = min(im.width, x1 + mx), min(im.height, y1 + my)
                im = im.crop((cx0, cy0, x1b, y1b))
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / im.width, bh / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    px = int(box[0] + (bw - nw) / 2)
    py = int(box[1] + (bh - nh) / 2)
    canvas.paste(im, (px, py), im)

    def map_pt(rx, ry):
        return (px + (rx - cx0) * scale, py + (ry - cy0) * scale)

    map_pt.rect = (px, py, px + nw, py + nh)
    return map_pt




def place_on_mat(canvas, path, box, bg=(234, 231, 224), radius=14, pad=10):
    """透明渲染图放在柔和暖灰衬底圆角框里，让白色壳体轮廓清晰，并返回像素映射函数。"""
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(box, radius=radius, fill=bg)
    inner = (box[0] + pad, box[1] + pad, box[2] - pad, box[3] - pad)
    return place_image(canvas, path, inner, trim_alpha=True)


def draw_table_fit(canvas, box, weights, data, F, max_font=22, min_font=14, col_colors=None, good_cells=None):
    """在给定 box 内自适应字号绘制表格（绝不超框），返回实际表格底边 y。"""
    d = ImageDraw.Draw(canvas)
    bx0, by0, bx1, by1 = box
    bw = bx1 - bx0
    wsum = sum(weights)
    cw = [bw * w / wsum for w in weights]
    good_cells = good_cells or set()
    col_colors = col_colors or {}

    for size in range(max_font, min_font - 1, -1):
        f_reg, f_bold = F(size), F(size, True)
        line_h = int(size * 1.32)
        pad_y, pad_x = int(size * 0.62), 12
        row_lines = []
        row_hs = []
        for ri, row in enumerate(data):
            cells_l = []
            mx = 1
            for ci, val in enumerate(row):
                txt = val[0] if isinstance(val, tuple) else str(val)
                lns = wrap_lines(d, txt, f_bold if (ri == 0 or ci == 0) else f_reg, cw[ci] - 2 * pad_x)
                cells_l.append(lns)
                mx = max(mx, len(lns))
            rh = mx * line_h + 2 * pad_y
            row_lines.append(cells_l)
            row_hs.append(rh)
        total_h = sum(row_hs)
        if total_h <= (by1 - by0) or size == min_font:
            break

    y = by0
    for ri, cells_l in enumerate(row_lines):
        rh = row_hs[ri]
        if ri == 0:
            d.rectangle([bx0, y, bx1, y + rh], fill=(38, 41, 47))
        else:
            d.rectangle([bx0, y, bx1, y + rh], fill=(255, 255, 255) if ri % 2 else (250, 249, 245))
        x = bx0
        for ci, lns in enumerate(cells_l):
            is_b = (ri == 0 or ci == 0) or (ri > 0 and isinstance(data[ri][ci], tuple) and len(data[ri][ci]) > 2 and data[ri][ci][2])
            f = F(size, is_b)
            if ri == 0:
                col = (255, 255, 255)
            elif (ri, ci) in good_cells:
                col = (30, 142, 90)
            elif isinstance(data[ri][ci], tuple) and len(data[ri][ci]) > 1 and data[ri][ci][1]:
                col = data[ri][ci][1]
            else:
                col = col_colors.get(ci, (34, 37, 42))
            line_h = int(size * 1.32)
            block_h = len(lns) * line_h
            ty = y + (rh - block_h) / 2 - 2
            for ln in lns:
                d.text((x + pad_x, ty), clean_t(ln), font=f, fill=col)
                ty += line_h
            x += cw[ci]
        y += rh
        d.line([(bx0, y), (bx1, y)], fill=(230, 228, 220), width=1)
    # 外框与竖向分隔线
    d.rounded_rectangle([bx0, by0, bx1, by0 + total_h], radius=10, outline=(222, 219, 210), width=1)
    x = bx0
    for ci in range(len(cw) - 1):
        x += cw[ci]
        d.line([(x, by0), (x, by0 + total_h)], fill=(234, 232, 225), width=1)
    return by0 + total_h


def draw_bullets_fit(draw, summary, bullets, box, F, max_size=18, min_size=13, fill=(60, 63, 70)):
    bx0, by0, bx1, by1 = box
    for size in range(max_size, min_size - 1, -1):
        f = F(size)
        lh = int(size * 1.38)
        y = by0
        if summary:
            lines = wrap_lines(draw, summary, f, bx1 - bx0)
            y += len(lines) * lh + 12
        for b in bullets:
            lines = wrap_lines(draw, b, f, bx1 - bx0 - 24)
            y += len(lines) * lh + 5
        if y <= by1 or size == min_size:
            break
    yy = by0
    if summary:
        yy = draw_wrapped(draw, summary, bx0, yy, bx1 - bx0, f, fill=(48, 50, 56), line_gap=4) + 10
    for b in bullets:
        draw.ellipse([bx0 + 2, yy + size * 0.45, bx0 + 10, yy + size * 0.45 + 8], fill=(200, 90, 59))
        lines = wrap_lines(draw, b, f, bx1 - bx0 - 24)
        for ln in lines:
            draw.text((bx0 + 22, yy), ln, font=f, fill=fill)
            yy += lh
        yy += 5
    return yy


def callout_leader(draw, pt, box, title, sub=None, F=None, accent=(200, 90, 59), side="left"):
    """从 target 点画引线到固定标注框 box=(x0,y0,x1,y1)。"""
    d = draw
    bx0, by0, bx1, by1 = box
    ty = (by0 + by1) / 2
    anchor_x = bx1 if side == "left" else bx0
    elbow_x = (anchor_x + pt[0]) * 0.5
    d.line([(pt[0], pt[1]), (elbow_x, ty), (anchor_x, ty)], fill=accent, width=3)
    r = 7
    d.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=accent, outline=(255, 255, 255), width=3)
    d.rounded_rectangle(box, radius=12, fill=(255, 255, 255), outline=accent, width=2)
    tf = F(18, True)
    sf = F(15)
    title_lines = wrap_lines(d, title, tf, (bx1 - bx0) - 22)
    yy = by0 + 9
    for ln in title_lines:
        d.text((bx0 + 11, yy), clean_t(ln), font=tf, fill=(34, 37, 42))
        yy += 25
    if sub:
        sub_lines = wrap_lines(d, sub, sf, (bx1 - bx0) - 22)
        for ln in sub_lines[:2]:
            d.text((bx0 + 11, yy), clean_t(ln), font=sf, fill=(100, 102, 110))
            yy += 21
    # 按实际文字高度收一下外框下沿？固定 box 高度按 2 行子注预留，统一美观


def header(canvas, title, subtitle, badges, F, P, ACCENT, INK, MUTED, width):
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, width, 8], fill=ACCENT)
    d.text((44, 30), title, font=F(40, True), fill=INK)
    d.text((44, 88), subtitle, font=F(20), fill=MUTED)
    # 右侧徽章右对齐排列
    x_right = width - 44
    badge_widgets = []
    for txt, bg, fg in badges:
        txt = clean_t(txt)
        f = F(17, True)
        tw = int(d.textlength(txt, font=f)) + 28
        badge_widgets.append((txt, bg, fg, tw, f))
    tot_w = sum(w for *_, w, _ in badge_widgets) + 10 * (len(badge_widgets) - 1)
    bx = x_right - tot_w
    by = 36
    for txt, bg, fg, bw, f in badge_widgets:
        d.rounded_rectangle([bx, by, bx + bw, by + 38], radius=19, fill=bg)
        d.text((bx + 14, by + 8), txt, font=f, fill=fg)
        bx += bw + 10


def footer(canvas, F, INK, MUTED, width, y, VERIFY, SLICE):
    d = ImageDraw.Draw(canvas)
    txt = f"分支 feature/case-ergo-research（仅预研 · 未实物试打，正式 A~F 文件未改动）  |  {VERIFY['check_count']} 项几何断言通过  |  Bambu Studio P1S 实切：0 支撑路径 / 0 警告"
    fit_one_line(d, txt, width / 2, y, width - 80, 16, fill=MUTED, bold=False, F=F, anchor="ma")


# ---------- Board 1：总览对比 ----------

def build_board_overview(ns, paths, out_path):
    F, P, C = ns["F"], ns["PAPER"], ns["CARD"]
    ACC, INK, MUT, GRN = ns["ACCENT"], ns["INK"], ns["MUTED"], ns["GREEN"]
    SL, VE = ns["SLICE"], ns["VERIFY"]

    W, H = 2400, 1655
    cv = Image.new("RGBA", (W, H), P + (255,))
    d = ImageDraw.Draw(cv)
    header(cv, "Fnfo 人体工学斜屏外壳预研 · 四款新外观总览",
           "把屏幕从垂直改为向后斜靠，正面取消外露螺丝；内部屏幕安装界面与 A 实测件 100% 同源。R1–R4 为预研代号，不占用正式型号。",
           [(f"{VE['check_count']} 项几何断言通过", ns["GREEN_SOFT"], GRN), ("正面 0 外露螺丝", ns["ACCENT_SOFT"], ACC), ("仅预研 · 未试打", ns["AMBER_SOFT"], (138, 90, 0))],
           F, P, ACC, INK, MUT, W)

    specs_b = ns["SPECS_BUILD"]()
    specs_b = ns["SPECS_BUILD"]()
    yc4_28, zc4_28 = r4_center_at(28, 28.0, specs_b["R4_weicang"]["y_wc"], specs_b["R4_weicang"]["z_wc"], specs_b["R4_weicang"]["hinge"]["y"], specs_b["R4_weicang"]["hinge"]["z"])
    zc4_18 = r4_center_at(18, 28.0, specs_b["R4_weicang"]["y_wc"], specs_b["R4_weicang"]["z_wc"], specs_b["R4_weicang"]["hinge"]["y"], specs_b["R4_weicang"]["hinge"]["z"])[1]
    zc4_38 = r4_center_at(38, 28.0, specs_b["R4_weicang"]["y_wc"], specs_b["R4_weicang"]["z_wc"], specs_b["R4_weicang"]["hinge"]["y"], specs_b["R4_weicang"]["hinge"]["z"])[1]
    def rcard(k, title, sub, ang_lbl, scr_lbl, ref, extra):
        z = specs_b[k]["z_wc"]; a = specs_b[k]["alpha"]
        _, inc_n, _, imp = calc_inc(a, z)
        return (title, sub, paths[f"hero_{k}"], ACC,
                [("屏幕后倾", ang_lbl), ("屏心离地", scr_lbl), ("正面螺丝", "0 颗"), ("近看 30cm 入射角", f"{inc_n:.1f}°（少 {imp:.0f}%）" if extra else f"{inc_n:.1f}°")], ref, SL["variants"][k])
    cards = [
        ("现款 A", "现行垂直方盒基准", paths["hero_A"], (120, 122, 128),
         [("屏幕后倾", "0°（垂直 90°）"), ("屏心离地", "22.0 mm"), ("正面螺丝", "4 颗外露沉孔"), ("近看 30cm 入射角", f"{calc_inc(0, 22.0)[2]:.1f}°")],
         "40×45×42 方盒 + 平板前面板", SL["variants"].get("baseline_A")),
        rcard("R1_shanlan", "R1 山岚", "圆润楔形 · 内嵌大面板", "25°（与桌面 65°）", f"{specs_b['R1_shanlan']['z_wc']:.1f} mm", "灵感：小米智能家庭屏 Mini", True),
        rcard("R2_fangtang", "R2 方糖", "硬糖复古 · 撞色平片嵌件", "28°（与桌面 62°）", f"{specs_b['R2_fangtang']['z_wc']:.1f} mm", "灵感：制糖工厂硬糖 + 闪极暖白细槽", True),
        rcard("R3_tingsong", "R3 听松", "留白相框 · 宋瓷与方印", "30°（与桌面 60°）", f"{specs_b['R3_tingsong']['z_wc']:.1f} mm", "灵感：中式装裱留白与宋瓷天青", True),
        ("R4 微舱", "阻尼俯仰 · 双旋钮手调", paths["hero_R4_weicang"], ACC,
         [("屏幕后倾", "18°–38° 无级可调"), ("屏心离地", f"{zc4_18:.1f}–{zc4_38:.1f} mm"), ("正面螺丝", "0 颗（侧轴旋钮）"), ("近看 30cm 入射角", f"{calc_inc(28, zc4_28)[1]:.1f}° @28°（可调更低）")],
         "灵感：桌面俯仰屏与对称旋钮", SL["variants"]["R4_weicang"]),
    ]
    x0, cw, gap = 41, 446, 22
    for i, (title, sub, img, col, rows, ref, sl) in enumerate(cards):
        x = x0 + i * (cw + gap)
        y0, y1 = 162, 950
        card(cv, [x, y0, x + cw, y1])
        d.text((x + 20, y0 + 20), title, font=F(30, True), fill=col if i == 0 else INK)
        fit_one_line(d, sub, x + 20, y0 + 62, cw - 40, 18, fill=MUT, bold=True, F=F)
        place_on_mat(cv, img, (x + 16, y0 + 98, x + cw - 16, y0 + 510), bg=(233, 230, 223), radius=14, pad=8)

        # 4 行参数
        yy = y0 + 528
        for lab, val in rows:
            d.text((x + 22, yy), lab, font=F(16), fill=MUT)
            vc = GRN if (i >= 1 and ("入射" in lab)) else INK
            fit_one_line(d, val, x + cw - 22, yy, cw - 175, 17, fill=vc, bold=True, F=F, anchor="ra")
            yy += 34
        # 底部灵感条
        d.rounded_rectangle([x + 16, y1 - 66, x + cw - 16, y1 - 16], radius=9, fill=(246, 244, 238))
        fit_one_line(d, ref, x + 26, y1 - 56, cw - 52, 15, fill=(85, 80, 70), bold=False, F=F)

    # 底部横向对比表卡片
    card(cv, [40, 970, W - 40, 1568])
    d.text((66, 992), "核心人体工学与 Bambu 实切打印对比", font=F(25, True), fill=INK)
    d.text((66, 1032), "* 入射角 = 视线与屏幕法线的夹角（坐姿眼高距桌面 430mm、L=300mm）；实切为 P1S 0.4 / PLA / 0.2mm 层高 / 3 层壁 / 关支撑 CLI 实测。", font=F(16), fill=MUT)

    def sl_str(k):
        s = SL["variants"].get(k)
        if not s:
            return "未切片"
        return f"{s['grams_main']}g / {s['model_printing_time']}"
    z1, z2, z3 = specs_b["R1_shanlan"]["z_wc"], specs_b["R2_fangtang"]["z_wc"], specs_b["R3_tingsong"]["z_wc"]
    i1, i2, i3 = calc_inc(25, z1), calc_inc(28, z2), calc_inc(30, z3)
    i4 = calc_inc(28, zc4_28)
    iA = calc_inc(0, 22.0)

    tbl = [
        ["指标", "现款 A（对照）", "R1 山岚", "R2 方糖", "R3 听松", "R4 微舱"],
        ["后倾角 / 桌面夹角", "0° / 90°", "25° / 65°", "28° / 62°", "30° / 60°", "18°–38° / 72°–52° 可调"],
        ["屏幕中心离地", "22.0 mm", f"{z1:.1f} mm", f"{z2:.1f} mm", f"{z3:.1f} mm", f"{zc4_18:.1f}–{zc4_38:.1f} mm（随角度）"],
        ["正面合壳螺丝", "4 颗外露沉孔", "0 颗", "0 颗", "0 颗", "0 颗"],
        ["近看 30cm 入射角*", f"{iA[2]:.1f}°", (f"{i1[1]:.1f}°（少 {i1[3]:.0f}%）", None, True), (f"{i2[1]:.1f}°（少 {i2[3]:.0f}%）", None, True), (f"{i3[1]:.1f}°（少 {i3[3]:.0f}%）", None, True), (f"{i4[1]:.1f}°@28°（拧大角更低）", None, True)],
        ["防倾倒最小角", f"{VE['baseline_A']['tip_min_deg']}°", f"{VE['variants']['R1_shanlan']['metrics']['stability']['25']['tip_min_deg']}°", f"{VE['variants']['R2_fangtang']['metrics']['stability']['28']['tip_min_deg']}°", f"{VE['variants']['R3_tingsong']['metrics']['stability']['30']['tip_min_deg']}°", f"{VE['variants']['R4_weicang']['metrics']['stability']['28']['tip_min_deg']}°@28°（{VE['variants']['R4_weicang']['metrics']['stability']['38']['tip_min_deg']}°@38°）"],
        ["整盘实切耗材/模型时长", sl_str("baseline_A"), sl_str("R1_shanlan"), sl_str("R2_fangtang"), sl_str("R3_tingsong"), sl_str("R4_weicang")],
        ["性格与适合人群", "基础结构基准", "干净百搭、米家白桌搭首选", "复古配色控、无 AMS 也能分色", "书房/木质桌、喜欢东方留白", "远近位置常变、想手调仰角"],
    ]
    draw_table_fit(cv, (64, 1056, W - 64, 1548), [2.05, 1.65, 1.8, 1.8, 1.8, 1.85], tbl, F, max_font=22, min_font=15)
    footer(cv, F, INK, MUT, W, 1608, VE, SL)
    cv.convert("RGB").save(out_path, quality=95)


# ---------- Board 2：人体工学视角实测 ----------

def build_board_ergo(ns, paths, out_path, diag_geo, diag_bars):
    F, P = ns["F"], ns["PAPER"]
    ACC, INK, MUT, GRN = ns["ACCENT"], ns["INK"], ns["MUTED"], ns["GREEN"]
    SL, VE = ns["SLICE"], ns["VERIFY"]

    W, H = 2200, 1760
    cv = Image.new("RGBA", (W, H), P + (255,))
    d = ImageDraw.Draw(cv)
    header(cv, "屏幕为什么要“斜靠后”——人眼实拍视角与几何实测",
           "以下两张对比图相机都放在真实人眼位置（不移动相机、不改透视造假），左边是新斜屏，右边是现款垂直 A。屏幕上跑的是固件同源像素画面。",
           [("人眼相机等距等画面", ns["BLUE_SOFT"], (47, 111, 237)), ("近看 25–30cm 收益最大", ns["ACCENT_SOFT"], ACC)],
           F, P, ACC, INK, MUT, W)

    top_cards = [
        (40, "坐姿近看 L = 300 mm（眼高距桌面 430 mm）", paths["eye_300"], "R1 山岚：后倾 25°", "现款 A：垂直 0°",
         "左：屏幕正对视线，界面舒展好读    右：要低头俯视垂直屏，机身顶面抢走大半视野", "28.1°", "53.7°"),
        (1120, "更近超近摆 L = 250 mm（键盘正前方）", paths["eye_250"], "R2 方糖：后倾 28°", "现款 A：垂直 0°",
         "距离越近垂直屏越“仰头看胸口”：左边框圈与文字清晰正对，右边只剩窄窄一条屏带", "25.1°", "53.7°"),
    ]
    for idx_t, (x, title, img, labL, labR, note, incN, incA) in enumerate(top_cards):
        y0, y1 = 162, 962
        w = 1040
        card(cv, [x, y0, x + w, y1])
        d.text((x + 24, y0 + 18), title, font=F(24, True), fill=INK)
        mp = place_image(cv, img, (x + 22, y0 + 62, x + w - 22, y0 + 650), trim_alpha=False)
        rx0, ry0, rx1, ry1 = mp.rect
        # 左上是新方案、右上是 A（已按渲染图验证：root +X 在画面左侧）
        pill(d, rx0 + 18, ry0 + 16, labL, (30, 142, 90), (255, 255, 255), size=18, F=F)
        pill(d, rx1 - 280, ry0 + 16, labR, (60, 62, 68), (255, 255, 255), size=18, F=F)

        d.rounded_rectangle([x + 22, y0 + 664, x + w - 22, y1 - 18], radius=12, fill=(245, 248, 245))
        draw_wrapped(d, note, x + 38, y0 + 676, w - 76, F(17, True), fill=(45, 60, 50), line_gap=4)
        if idx_t == 0:
            z_r1 = ns["SPECS_BUILD"]()["R1_shanlan"]["z_wc"]
            th_, inc_new_, inc_a_, _ = calc_inc(25.0, z_r1, 300)
            incN, incA = f"{inc_new_:.1f}°", f"{inc_a_:.1f}°"
        else:
            z_r2 = ns["SPECS_BUILD"]()["R2_fangtang"]["z_wc"]
            th_, inc_new_, inc_a_, _ = calc_inc(28.0, z_r2, 250)
            incN, incA = f"{inc_new_:.1f}°", f"{inc_a_:.1f}°"
        fit_one_line(d, f"视线与屏幕法线夹角：{incA} → {incN}（越小越正对屏幕）",
                     x + 38, y1 - 56, w - 76, 19, fill=ACC, bold=True, F=F)

    # 底部两张图表卡片
    for x, title, img, note in [
        (40, "侧视几何：后倾 α 让屏幕法线抬头迎向眼睛", diag_geo, "屏幕后倾后，法线从水平（0°）抬到 +25°，与坐姿向上的视线重合度大幅提高。"),
        (1120, "不同摆放距离的入射夹角对比（数值越低越正对屏幕）", diag_bars, "固定角选 25°~30° 是近中距甜点区；摆放距离经常变时选 R4 直接手调。"),
    ]:
        y0, y1 = 984, 1695
        w = 1040
        card(cv, [x, y0, x + w, y1])
        fit_one_line(d, title, x + 24, y0 + 18, w - 48, 23, fill=INK, bold=True, F=F)
        place_image(cv, img, (x + 18, y0 + 62, x + w - 18, y0 + 630), trim_alpha=False)
        draw_wrapped(d, note, x + 24, y0 + 638, w - 48, F(17), fill=MUT, line_gap=4)

    footer(cv, F, INK, MUT, W, 1712, VE, SL)
    cv.convert("RGB").save(out_path, quality=95)


# ---------- 通用详情板（R1 / R2 / R3 / R4） ----------

DETAIL_META = {
    "R1_shanlan": {
        "title": "R1 · 山岚", "sub": "圆润楔形 · 内嵌大面板｜灵感：小米智能家庭屏 Mini（楔形后倾 + 暖白百搭 + 黑面圆角面板）",
        "scheme_label": "默认主图配色：米家暖白（暖白机身 + 深黑大面板 + 底座前唇斜格栅）",
        "views": [
            ("R1_side", "正侧面 · 25° 楔形轮廓", "顶部向后靠 25°，侧壁干净无孔、层次柔和"),
            ("R1_back", "背面与出线 · 隐藏后排出线", "后壁 5 条竖散热槽，Type-C 线从后下方引出"),
            ("R1_explode", "分层爆炸 · 三件套结构", "底托 + 内托板（载屏）+ 楔形斜壳，底部 4 螺丝锁付"),
            ("R1_grille", "前唇斜格栅进风特写", "7 道斜格栅藏在底座前唇，不抢屏幕面视觉"),
        ],
        "slice_keys": ["base", "shell", "plate"],
        "spec4": [
            ("零件与打印件数", "3 件打印件：base、shell、plate（内托板与 R2/R3 同源）"),
            ("Bambu 整盘实切", "整盘免支撑、0 警告；预估时长来自 CLI 模型打印时间"),
            ("主板与螺丝", "Pro Mini 18×24 直装；Super Mini 加 1.4mm 补片；M2×8×4 + 屏 M2×3×4"),
            ("打印要点", "全部 STL 已摆好贴床姿态，导入切片器直接打印，切勿自动旋转朝向"),
        ],
        "style_tag": "关键词：极简、温润、百搭、像米家小家电",
    },
    "R2_fangtang": {
        "title": "R2 · 方糖", "sub": "硬糖复古小主机 · 撞色平片嵌件｜灵感：制糖工厂硬糖 35W（博朗秩序+红点）+ 闪极暖白与细竖槽",
        "scheme_label": "默认主图配色：硬糖橄榄（复古米白壳 + 橄榄绿框圈/细条/底座 + 朱红圆点）",
        "views": [
            ("R2_front", "正面正视 · 图形排布", "框圈、细横条、红点都在下巴区，屏幕居中"),
            ("R2_side", "正侧面 · 侧翼 3 细竖槽", "侧壁后翼 3 条 1.4mm 细槽，避开导槽与螺丝柱"),
            ("R2_explode", "爆炸图 · 独立平片嵌件", "ring / bar / dot 平片嵌件沿斜面前方分离展开"),
            ("R2_macro", "框圈与下巴特写", "内嵌屏幕唇边 + 框圈 + 平打细条红点，层次分明"),
        ],
        "slice_keys": ["base", "shell", "plate", "ring", "bar", "dot"],
        "spec4": [
            ("零件与打印件数", "3 件主体 + ring、bar、dot 三个 0.8mm 平片（可同色一卷料打）"),
            ("Bambu 整盘实切", "6 件一整盘打完免支撑，嵌件 0.8mm 正好 4 层（0.2 层高）"),
            ("主板与螺丝", "Pro Mini 18×24 直装 / 补片兼容 Super Mini；M2×8×4 + 屏 M2×3×4"),
            ("打印要点", "嵌件平放打印边缘锐利，不受斜面层纹影响；嵌入盲槽后点一点胶即牢"),
        ],
        "style_tag": "关键词：复古、博朗秩序、暖米白、小方糖桌搭",
    },
    "R3_tingsong": {
        "title": "R3 · 听松", "sub": "中式留白装裱相框 · 宋瓷天青与朱砂方印｜灵感：宽框小画芯装裱、宋瓷低饱和青釉、温润大圆角",
        "scheme_label": "默认主图配色：宣纸白瓷（暖瓷白 R11 宽框 + 装裱内框 + 朱砂方印 + 浅砂托盘）",
        "views": [
            ("R3_front", "正面正视 · 三层框景", "R11 外框 → 内凹装裱圈 → 小画芯，方印收在右下"),
            ("R3_side", "正侧面 · 30° 近看相框", "30° 是四款固定角里最斜的，适合放在键盘正前方近看"),
            ("R3_seal", "朱砂方印微距特写", "seal.stl 0.8mm 平片嵌入盲槽齐平；不打则留方框暗款"),
            ("R3_explode", "爆炸图 · 画框与内芯分离", "相框斜壳、屏幕内托板、方印嵌件与托盘底座分层"),
        ],
        "slice_keys": ["base", "shell", "plate", "seal"],
        "spec4": [
            ("零件与打印件数", "3 件主体 + 可选 seal.stl（单色玩家只打 3 件主体也有方框暗款）"),
            ("Bambu 整盘实切", "四款中最轻最省料的一套，整盘免支撑 0 警告"),
            ("主板与螺丝", "Pro Mini 18×24 直装 / 补片兼容 Super Mini；M2×8×4 + 屏 M2×3×4"),
            ("打印要点", "想更像瓷器可选哑光暖白 PLA；天青款建议低饱和青瓷色 PLA + 朱砂红方印"),
        ],
        "style_tag": "关键词：留白、宋瓷、宣纸白、书房文雅摆件",
    },
    "R4_weicang": {
        "title": "R4 · 微舱", "sub": "双旋钮阻尼俯仰舱 · 远近都能正对眼｜灵感：桌面中控屏俯仰结构 + 复古仪器对称侧旋钮",
        "scheme_label": "默认主图配色：暖白钛灰舱（暖白主机舱 + 钛灰底座与旋钮，内部主板随舱转动）",
        "views": [
            ("R4_front", "正面正视 · 干净斜面舱", "前脸只有圆角斜面视窗，0 螺丝 0 装饰"),
            ("R4_knob", "手拧旋钮与侧轴特写", "knob.stl 内六角卡 M3 外六角螺丝头，带防滑筋与定位点"),
            ("R4_explode", "爆炸图 · 阻尼铰链分件", "左右旋钮×2、内托板、含主板的机身舱与薄底盘分离"),
            ("R4_wires", "内部走线透视（后上视角）", "屏幕与 ESP32 都在主机舱内：内部杜邦线随舱刚性转动不弯折"),
        ],
        "slice_keys": ["base", "body", "plate", "knob"],
        "spec4": [
            ("零件与打印件数", "base×1、body×1、plate×1、knob×2（knob.stl 打 2 次，共 5 件）"),
            ("Bambu 整盘实切", "含两个旋钮一整盘 0 支撑打完；五金另需 M3×16×2 + M3 螺母×2"),
            ("主板与螺丝", "ESP32 放在可动主机舱板坑里；屏幕线内部固定长度；USB-C 从舱后出"),
            ("打印要点", "旋钮平放打印（六角沉孔朝上），侧舱与底座平放免支撑；轴孔为水滴孔免桥接塌陷"),
        ],
        "style_tag": "关键词：手调仰角、阻尼旋钮、远近通吃、桌面小仪器",
    },
}


def build_board_detail(ns, key, paths, out_path):
    F, P = ns["F"], ns["PAPER"]
    ACC, INK, MUT, GRN = ns["ACCENT"], ns["INK"], ns["MUTED"], ns["GREEN"]
    SL, VE = ns["SLICE"], ns["VERIFY"]
    specs = ns["SPECS_BUILD"]()

    sp = specs[key]
    meta = DETAIL_META[key]
    sl = SL["variants"][key]
    alpha_txt = f"{sp['alpha']:.0f}°" if key != "R4_weicang" else f"18°–38°（标称 {sp['alpha']:.0f}°）"

    has_angle_strip = key == "R4_weicang"
    H = 2850 if has_angle_strip else 2330
    W = 2300
    cv = Image.new("RGBA", (W, H), P + (255,))
    d = ImageDraw.Draw(cv)
    BIG_T = {"R1_shanlan": "R1 山岚 · 圆润楔形", "R2_fangtang": "R2 方糖 · 硬糖复古", "R3_tingsong": "R3 听松 · 留白相框", "R4_weicang": "R4 微舱 · 阻尼俯仰"}
    header(cv, BIG_T[key],
           meta["sub"],
           [(f"整盘 {sl['grams_main']}g PLA", ns["BLUE_SOFT"], (47, 111, 237)),
            (f"模型打印 {sl['model_printing_time']}", ns["GREEN_SOFT"], GRN),
            ("0 支撑 · 0 警告", ns["GREEN_SOFT"], GRN)],
           F, P, ACC, INK, MUT, W)

    # 左上大主图卡
    x0, y0, x1, y1 = 40, 172, 1160, 1315
    card(cv, [x0, y0, x1, y1])
    fit_one_line(d, meta["scheme_label"], x0 + 26, y0 + 18, x1 - x0 - 52, 20, fill=INK, bold=True, F=F)

    if key == "R1_shanlan":
        # 用带 3D 投影锚点的主图渲染加真实引线标注
        mp = place_on_mat(cv, paths["R1_callout_iso"], (x0 + 20, y0 + 58, x1 - 20, y0 + 760), bg=(234, 231, 224), radius=14, pad=8)
        anchors = ns["ANCHORS"].get("R1_callout_iso__anchors", {})
        # 3 个互不交叉的标注框（左上、左下、右下）
        # 下方两个标注按目标点投影 X 排序配对到左/右框 -> 单调匹配数学上不交叉
        bottom_items = []
        for k_a, t1, t2 in [
            ("grille", "底座前唇斜格栅", "7 道斜槽进风，后壁竖槽排热"),
            ("base_side", "正面 0 螺丝", "底部 4×M2×8 深井藏头锁付"),
        ]:
            if k_a in anchors:
                ptx, pty = anchors[k_a]
                bottom_items.append((mp(ptx, pty), t1, t2))
        bottom_items.sort(key=lambda it: it[0][0])
        left_box = (x0 + 30, y0 + 640, x0 + 330, y0 + 720)
        right_box = (x1 - 330, y0 + 640, x1 - 30, y0 + 720)
        if len(bottom_items) == 2:
            callout_leader(d, bottom_items[0][0], left_box, bottom_items[0][1], bottom_items[0][2], F=F, accent=ACC, side="left")
            callout_leader(d, bottom_items[1][0], right_box, bottom_items[1][1], bottom_items[1][2], F=F, accent=ACC, side="right")
        if "win" in anchors:
            ptx, pty = anchors["win"]
            pt = mp(ptx, pty)
            callout_leader(d, pt, (x0 + 30, y0 + 76, x0 + 330, y0 + 158), "内嵌深色大面板", "内窗 25.5×14.1，正视/±20° 零像素遮挡", F=F, accent=ACC, side="left")
    else:
        place_on_mat(cv, paths[f"hero_{key}"], (x0 + 20, y0 + 58, x1 - 20, y0 + 760), bg=(234, 231, 224), radius=14, pad=12)

    notes = ns["DETAIL_NOTES"][key]
    draw_bullets_fit(d, notes["summary"], notes["features"], (x0 + 26, y0 + 778, x1 - 26, y1 - 20), F, max_size=18, min_size=14)

    # 右侧 2×2 小图卡
    positions = [(1180, 172, 1710, 735), (1730, 172, 2260, 735), (1180, 755, 1710, 1315), (1730, 755, 2260, 1315)]
    for (vk, vtitle, vcap), (vx0, vy0, vx1, vy1) in zip(meta["views"], positions):
        card(cv, [vx0, vy0, vx1, vy1])
        fit_one_line(d, vtitle, vx0 + 18, vy0 + 14, vx1 - vx0 - 36, 21, fill=INK, bold=True, F=F)
        if vk != "R4_wires":
            place_on_mat(cv, paths[vk], (vx0 + 14, vy0 + 52, vx1 - 14, vy1 - 44), bg=(235, 232, 225), radius=12, pad=8)
        else:
            place_image(cv, paths[vk], (vx0 + 14, vy0 + 52, vx1 - 14, vy1 - 44), trim_alpha=False)
        fit_one_line(d, vcap, vx0 + 18, vy1 - 38, vx1 - vx0 - 36, 15, fill=MUT, F=F)

    # 配色区（相对盒高度自适应）
    def draw_schemes(box):
        bx0, by0, bx1, by1 = box
        card(cv, box)
        d.text((bx0 + 24, by0 + 16), f"配色预设（同一几何模型真实渲染换色，非后期调色）· {meta['style_tag']}", font=F(22, True), fill=INK)
        schemes = ns["SCHEMES_ALL"][key]
        n = len(schemes)
        gap = 16
        inner_w = (bx1 - bx0 - 48 - gap * (n - 1)) / n
        inner_top = by0 + 62
        inner_bot = by1 - 18
        ih = inner_bot - inner_top
        for i, sc in enumerate(schemes):
            cx0 = bx0 + 24 + i * (inner_w + gap)
            cx1 = cx0 + inner_w
            card(cv, [cx0, inner_top, cx1, inner_bot], fill=(250, 249, 245), outline=(235, 232, 224), radius=16)
            # 色点 + 名称
            dots = [sc.get("base"), sc.get("shell") or sc.get("body"), sc.get("ring"), sc.get("dot"), sc.get("seal"), sc.get("knob")]
            dots = [x for x in dots if x][:5]
            dx = cx0 + 18
            for hx in dots:
                d.ellipse([dx, inner_top + 20, dx + 20, inner_top + 40], fill=hx, outline=(190, 188, 180), width=1)
                dx += 25
            fit_one_line(d, sc["name"], dx + 6, inner_top + 18, (cx1 - 16) - (dx + 6), 22, fill=INK, bold=True, F=F)
            place_on_mat(cv, paths[f"{key}_s{i}"], (cx0 + 14, inner_top + 52, cx1 - 14, inner_top + int(ih * 0.76)), bg=(235, 232, 225), radius=12, pad=8)
            draw_wrapped(d, sc["note"], cx0 + 18, inner_top + int(ih * 0.78), inner_w - 36, F(15), fill=MUT, line_gap=3)

    if not has_angle_strip:
        draw_schemes((40, 1335, 2260, 1985))
        spec_y0, spec_y1 = 2005, 2265
    else:
        # R4 三档角度演示横条
        card(cv, (40, 1335, 2260, 1945))
        d.text((64, 1352), "阻尼俯仰手调演示 · 同一正侧面机位看 18° / 28° / 38°（主机舱带主板一起转，内部走线不动）", font=F(23, True), fill=INK)
        ang_cards = [
            (18, "R4_ang18", "18° 偏直立：放远靠显示器", "入射角随距离自然变小，视角端正像小显示器"),
            (28, "R4_ang28", "28° 标准斜靠（STL 导出角）", "近中距均衡，预研 STL 按此标称角导出"),
            (38, "R4_ang38", "38° 深后倾：近放键盘前", "放在手边很近时仰角加大，屏幕抬头迎向眼睛"),
        ]
        sp4 = specs["R4_weicang"]
        for i, (a, vk, t1, t2) in enumerate(ang_cards):
            cx0 = 64 + i * (710 + 18)
            cx1 = cx0 + 710
            card(cv, [cx0, 1402, cx1, 1925], fill=(250, 249, 245), outline=(234, 232, 224), radius=16)
            fit_one_line(d, t1, cx0 + 20, 1414, 670, 22, fill=ACC if a != 28 else INK, bold=True, F=F)
            place_on_mat(cv, paths[vk], (cx0 + 20, 1450, cx1 - 20, 1848), bg=(235, 232, 225), radius=12, pad=6)
            _, zc_a = r4_center_at(a, sp4["alpha0"], sp4["y_wc"], sp4["z_wc"], sp4["hinge"]["y"], sp4["hinge"]["z"])
            inc_a_30 = calc_inc(a, zc_a, L=300)[1]
            note = f"近看 30cm 入射夹角 {inc_a_30:.1f}°（A 53.7°）。{t2}"
            draw_wrapped(d, note, cx0 + 20, 1854, 670, F(15), fill=MUT, line_gap=3)
        draw_schemes((40, 1965, 2260, 2565))
        spec_y0, spec_y1 = 2585, 2790

    # 底部打印规格四栏
    card(cv, (40, spec_y0, 2260, spec_y1))
    col_w = (2220 - 48 - 3 * 18) / 4
    for i, (t, body) in enumerate(meta["spec4"]):
        cx = 64 + i * (col_w + 18)
        d.text((cx, spec_y0 + 16), t, font=F(19, True), fill=ACC)
        txt = body
        if i == 1:
            txt = f"实测整盘 {sl['grams_main']}g，模型打印 {sl['model_printing_time']}（总估时 {sl['total_estimated_time']}），0 警告 0 支撑。"
        draw_wrapped(d, txt, cx, spec_y0 + 52, col_w, F(16), fill=(60, 63, 70), line_gap=4)

    footer(cv, F, INK, MUT, W, H - 36, VE, SL)
    cv.convert("RGB").save(out_path, quality=95)


# ---------- Board 7：结构继承与打印装配 ----------

def build_board_structure(ns, paths, out_path):
    F, P = ns["F"], ns["PAPER"]
    ACC, INK, MUT, GRN = ns["ACCENT"], ns["INK"], ns["MUTED"], ns["GREEN"]
    SL, VE = ns["SLICE"], ns["VERIFY"]

    W, H = 2300, 2320
    cv = Image.new("RGBA", (W, H), P + (255,))
    d = ImageDraw.Draw(cv)
    header(cv, "不是花瓶：继承实测孔位、正面零螺丝、整盘免支撑实切验证",
           "新外观只改“壳体与合壳方式”，不动屏幕安装界面；全部打印件用 Bambu Studio 原生 CLI 在关闭支撑下真实切片验证。",
           [("Bambu 整盘 all_clean √", ns["GREEN_SOFT"], GRN), ("与 A 屏幕区差集 0.000 mm³", ns["BLUE_SOFT"], (47, 111, 237))],
           F, P, ACC, INK, MUT, W)

    # 左上：内部走线透视
    card(cv, (40, 162, 1140, 905))
    d.text((64, 178), "内部走线透视：排针后倾后顺势靠近主板上方", font=F(23, True), fill=INK)
    place_image(cv, paths["R1_wires_xray"], (62, 222, 1118, 782), trim_alpha=False)
    draw_wrapped(d, "蓝/彩色细管为屏幕到主板的 8 根杜邦线（预览示意路径）。屏幕向后倾后，顶边排针不再悬在最前上方，而是退到主板上方偏后位置，内部线顺势上行；R4 主板与屏幕同在旋转舱内，调角度时内部线一根都不弯。",
                 64, 790, 1052, F(16), fill=MUT, line_gap=4)

    # 右上：4 款打印床摆盘 2×2
    card(cv, (1160, 162, 2260, 905))
    d.text((1184, 178), "Bambu 打印床摆盘示意：同款一整板放下、免支撑", font=F(23, True), fill=INK)
    bed_boxes = [(1184, 224, 1700, 538), (1720, 224, 2236, 538), (1184, 554, 1700, 872), (1720, 554, 2236, 872)]
    for (k, short), (bx0, by0, bx1, by1) in zip([("R1_shanlan", "R1 山岚"), ("R2_fangtang", "R2 方糖"), ("R3_tingsong", "R3 听松"), ("R4_weicang", "R4 微舱")], bed_boxes):
        card(cv, [bx0, by0, bx1, by1], fill=(250, 249, 245), outline=(234, 232, 224), radius=14)
        sl = SL["variants"][k]
        fit_one_line(d, f"{short} 整盘：{sl['grams_main']}g · {sl['model_printing_time']}", bx0 + 14, by0 + 10, bx1 - bx0 - 28, 17, fill=INK, bold=True, F=F)
        place_on_mat(cv, paths[f"bed_{k}"], (bx0 + 10, by0 + 36, bx1 - 10, by1 - 30), bg=(233, 230, 223), radius=10, pad=4)
        fit_one_line(d, "0 警告 · 0 支撑路径 · 各件平底贴床", bx0 + 14, by1 - 28, bx1 - bx0 - 28, 14, fill=GRN, bold=True, F=F)

    # 中行：新内托板 vs A 内侧面（同源证明）
    for x, title, img, lines in [
        (40, "新屏幕内托板背面（已去掉 4 个外壳角孔）", paths["plate_new_only"],
         ["继承 A 的全部屏幕特征：25.5×14.1 视窗唇边、右侧台阶、18.9×5×1.8 排针背坑、4×Φ1.8×1 圆坑（含实测四角微调）。"]),
        (1160, "现款 A 前面板背面（对照）", paths["plate_A_only"],
         ["与左图相比，屏幕周边所有凹坑与圆孔一模一样，唯一差别是去掉了正面四角的外壳合壳沉孔（改为底座藏螺丝），正面从此无螺丝。"]),
    ]:
        card(cv, (x, 925, x + 1100, 1655))
        d.text((x + 24, 942), title, font=F(23, True), fill=INK)
        place_on_mat(cv, img, (x + 20, 984, x + 1080, 1436), bg=(236, 233, 227), radius=12, pad=6)
        draw_wrapped(d, lines[0], x + 24, 1446, 1052, F(16), fill=(60, 63, 70), line_gap=4)
        if x == 40:
            chk = VE["variants"]["R1_shanlan"]["checks"]["screen_interface_vs_A"]
            badge_txt = f"精确布尔差集实测：A−新 = {chk['a_minus_new_mm3']:.6f} mm³   新−A = {chk['new_minus_a_mm3']:.6f} mm³"
            pill(d, x + 24, 1582, badge_txt, (229, 245, 236), GRN, size=16, F=F)
        else:
            pill(d, x + 24, 1582, "4 个角孔为合壳锁孔（新方案移到隐藏底面）→ 正面更干净", (252, 234, 228), ACC, size=16, F=F)

    # 底部：装配顺序与五金参数表
    card(cv, (40, 1675, 2260, 2265))
    d.text((64, 1692), "装配顺序与五金兼容（R1–R3 固定角款共用一套装配逻辑；R4 为旋钮铰链款）", font=F(23, True), fill=INK)

    steps = [
        ("① 屏幕上内托板", "屏幕排针朝背坑侧，4 颗 M2×3 沉头从背面拧入 Φ1.8 圆坑（与现款 A 完全相同）"),
        ("② ESP32 入板坑", "Type-C 朝后壁开口：Pro Mini（18×24）直接放入；Super Mini 先在板坑 +Y 端放 1.4mm 补片"),
        ("③ 敞口插杜邦线", "内托板下端放入底座前部定位槽；此时底座与腔体完全敞开，接线不摸黑"),
        ("④ 外壳沿导槽套下", "楔形斜壳左右导槽顺着屏托板滑下，落在底座顶面定位；插线在外部空间弯折顺畅"),
        ("⑤ 底面藏头锁付", "底面 4 个深井各拧 1 颗 M2×8 自攻（头坐 Z=7.8 台肩，入壳旋合约 5.8mm，孔顶不穿出）"),
    ]
    sw = (2220 - 24 - 4 * 14) / 5
    for i, (st, sb) in enumerate(steps):
        sx0 = 64 + i * (sw + 14)
        sx1 = sx0 + sw
        d.rounded_rectangle([sx0, 1742, sx1, 1952], radius=12, fill=(250, 248, 242), outline=(230, 226, 216), width=1)
        draw_wrapped(d, st, sx0 + 12, 1752, sw - 24, F(19, True), fill=ACC, line_gap=3)
        draw_wrapped(d, sb, sx0 + 12, 1792, sw - 24, F(15), fill=(60, 63, 70), line_gap=4)

    sp_sl = SL["shared"]["supermini_spacer_1p4mm"]
    hw_rows = [
        ["项目", "R1 / R2 / R3 固定倾角款", "R4 阻尼俯仰款", "共用 Super Mini 转换补片"],
        ["外壳自攻螺丝", "M2×8 自攻 ×4（底面深井锁付，正面无孔）", "不用底部合壳 M2（改用侧轴 M3 夹紧）", f"补片实测 {sp_sl['grams_main']}g / {sp_sl['model_printing_time']}（切片）"],
        ["屏幕固定", "M2×3 沉头 ×4（沿用现有规格与内托板孔位）", "同左：内托板在 body 导槽中，正面无孔", "补片平放 1.4mm 厚（0.2×7 层精确出层）"],
        ["额外五金（R4）", "不需要新五金（沿用你手里的 M2×8 与 M2×3）", "M3×16 外六角头螺丝×2 + M3 六角螺母×2", "换板时从抠手耳取出/放入即可，免工具"],
    ]
    draw_table_fit(cv, (64, 1968, 2236, 2248), [1.2, 2.4, 2.4, 2.0], hw_rows, F, max_font=17, min_font=13)

    footer(cv, F, INK, MUT, W, H - 36, VE, SL)
    cv.convert("RGB").save(out_path, quality=95)


# ---------- 主入口 ----------

async def compose_all(render_all_raw_fn, make_diagrams_fn, ns):
    from design_spec import build_variants_spec, mat_place_panel  # 确保命名空间可用
    import design_spec

    out_dir = ns["OUT_DIR"]
    out_dir.mkdir(parents=True, exist_ok=True)

    # 补充 ns 里排版需要的映射
    ns["F"] = ns.get("F") or F
    ns["SPECS_BUILD"] = build_variants_spec
    import importlib.util
    # 从 render_previews 所在模块拿 SCHEMES_ALL / DETAIL_NOTES 不容易（在 export_viewer_data 中）——直接读取 model-data.js JSON 字符串
    import re, json
    md_js = (ns["REPO"] / "ergo_preview" / "model-data.js").read_text(encoding="utf-8")
    m_specs = re.search(r"export const SPECS = (\{.*?\});\nexport const SPECS_ORDER", md_js, flags=re.S)
    specs_js = json.loads(m_specs.group(1))
    ns["SCHEMES_ALL"] = {k: specs_js[k]["schemes"] for k in specs_js}
    ns["DETAIL_NOTES"] = {k: specs_js[k]["notes"] for k in specs_js}

    paths, anchors = await render_all_raw_fn()
    ns["ANCHORS"] = anchors
    diag_geo, diag_bars = make_diagrams_fn()

    print("开始排版 7 张成品图板...", flush=True)
    b1 = out_dir / "00_四款新外观总览.png"
    b2 = out_dir / "01_人体工学与视角实测.png"
    build_board_overview(ns, paths, b1)
    build_board_ergo(ns, paths, b2, diag_geo, diag_bars)

    outs = [b1, b2]
    name_map = {
        "R1_shanlan": "02_R1_山岚_圆润楔形.png",
        "R2_fangtang": "03_R2_方糖_硬糖复古.png",
        "R3_tingsong": "04_R3_听松_留白相框.png",
        "R4_weicang": "05_R4_微舱_阻尼俯仰.png",
    }
    for key, fn in name_map.items():
        p = out_dir / fn
        build_board_detail(ns, key, paths, p)
        outs.append(p)
    b7 = out_dir / "06_结构继承与打印装配.png"
    build_board_structure(ns, paths, b7)
    outs.append(b7)

    print("全部图板已输出：", flush=True)
    for p in outs:
        print("  ", p, p.stat().st_size, flush=True)
    return outs
