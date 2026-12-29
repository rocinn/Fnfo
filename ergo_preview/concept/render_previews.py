#!/usr/bin/env python3
"""生成人体工学斜屏预研的高清预览图板（R1~R4 外观、配色、人体工学对比、结构与打印装配）。

自包含流程：
  1. 内置 Python HTTP 服务（根目录 ergo_preview/，不暴露仓库其他目录）
  2. 启动无头 Chrome（SwiftShader WebGL），CDP 驱动 ergo_preview/index.html 中的 ErgoAPI 输出 3D 渲染原图
     （部分标注引线使用 ErgoAPI.projectPoints 返回的真实 3D 投影坐标）
  3. matplotlib 绘制等比例侧视视线几何图与入射角柱状图
  4. PIL 排版输出 7 张成品 PNG 到 ergo_preview/renders/（原始渲染缓存于 working_files/ergo_render_raw/）

依赖：Pillow、matplotlib、numpy、websockets，以及本机 Chrome（环境变量 CHROME 可指定路径）。
用法：python ergo_preview/concept/render_previews.py
"""
from __future__ import annotations

import asyncio
import base64
import functools
import io
import json
import math
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Arc, FancyBboxPatch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ERG_DIR = REPO / "ergo_preview"
RAW_DIR = REPO / "working_files" / "ergo_render_raw"
OUT_DIR = ERG_DIR / "renders"

sys.path.insert(0, str(HERE))
from design_spec import mat_place_panel, build_variants_spec  # noqa: E402

VERIFY = json.loads((REPO / "working_files/ergo_check/verify_report.json").read_text(encoding="utf-8"))
SLICE = json.loads((ERG_DIR / "slice-report.json").read_text(encoding="utf-8"))

CHROME = os.environ.get("CHROME") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# ---------- 字体 ----------
FONT_CANDIDATES_REG = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
FONT_CANDIDATES_BOLD = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"]
_font_cache = {}


def F(size: int, bold: bool = False):
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    cands = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    p = next((c for c in cands if Path(c).exists()), None)
    f = ImageFont.truetype(p, size) if p else ImageFont.load_default(size)
    _font_cache[key] = f
    return f


# ---------- 配色常量（与网页一致） ----------
PAPER = (246, 245, 240)
CARD = (255, 255, 255)
INK = (34, 37, 42)
MUTED = (108, 111, 120)
LINE = (229, 226, 217)
ACCENT = (200, 90, 59)
ACCENT_SOFT = (252, 234, 228)
GREEN = (30, 142, 90)
GREEN_SOFT = (229, 245, 236)
BLUE = (47, 111, 237)
BLUE_SOFT = (231, 240, 255)
AMBER_SOFT = (253, 242, 220)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class MiniCDP:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 1
        self.pending = {}
        self.events = []
        self.reader = None

    async def start(self):
        self.reader = asyncio.create_task(self._loop())

    async def _loop(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            if "id" in msg:
                fut = self.pending.pop(msg["id"], None)
                if fut and not fut.done():
                    fut.set_result(msg)
            else:
                self.events.append(msg)

    async def send(self, method, params=None, timeout=60):
        mid = self.next_id
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout)
        if "error" in res:
            raise RuntimeError(f"CDP {method}: {res['error']}")
        return res.get("result", {})

    async def eval(self, expr, await_promise=False, timeout=60):
        r = await self.send("Runtime.evaluate", {
            "expression": expr, "returnByValue": True, "awaitPromise": await_promise,
        }, timeout=timeout)
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS exception: {r['exceptionDetails']}\nExpr: {expr[:300]}")
        return r.get("result", {}).get("value")

    async def wait_js(self, expr, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if await self.eval(expr):
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.15)
        raise TimeoutError(expr)


import websockets  # noqa: E402


def panel_world_pt(alpha, y_wc, z_wc, local_xyz):
    m = mat_place_panel(alpha, y_wc, z_wc)
    v = m @ np.array([local_xyz[0], local_xyz[1], local_xyz[2], 1.0])
    return [float(v[0]), float(v[1]), float(v[2])]


def build_jobs() -> tuple[list[dict], dict]:
    specs = build_variants_spec()
    jobs = []
    anchors = {}  # name -> { tag: (raw_img_pixel_x, raw_img_pixel_y) } 需要后算的我们记录世界点

    def add(name, opts, w, h, points=None):
        full = {"width": w, "height": h, "anno": False, "transparentBg": True, **opts}
        jobs.append({"name": name, "opts": full, "points": points or {}})

    ui_by = {"R1_shanlan": "dash", "R2_fangtang": "bars", "R3_tingsong": "default", "R4_weicang": "dash"}

    # 总览 5 张 hero（透明底）
    add("hero_A", {"variant": "baseline_A", "view": "iso", "uiType": "card"}, 900, 820)
    for k in ["R1_shanlan", "R2_fangtang", "R3_tingsong", "R4_weicang"]:
        add(f"hero_{k}", {"variant": k, "view": "iso", "uiType": ui_by[k]}, 900, 820)

    # 人眼视角对比（两张不同距离）
    add("eye_300", {"variant": "R1_shanlan", "view": "eye", "eyeCompare": True, "eyeL": 300, "eyeH": 430,
                    "uiType": "dash", "transparentBg": False}, 1280, 860)
    add("eye_250", {"variant": "R2_fangtang", "view": "eye", "eyeCompare": True, "eyeL": 250, "eyeH": 430,
                    "uiType": "bars", "transparentBg": False}, 1280, 860)

    # 侧视轮廓（A 与 R1 单独透明侧影）
    add("side_A", {"variant": "baseline_A", "view": "side", "uiType": "card"}, 760, 680)
    add("side_R1", {"variant": "R1_shanlan", "view": "side", "uiType": "dash"}, 760, 680)

    # R1 详情小图
    add("R1_side", {"variant": "R1_shanlan", "view": "side", "uiType": "dash"}, 780, 700)
    add("R1_back", {"variant": "R1_shanlan", "view": "back", "wires": True, "uiType": "dash"}, 780, 700)
    add("R1_explode", {"variant": "R1_shanlan", "view": "iso", "explode": 0.85, "hardware": True, "uiType": "dash"}, 880, 940)
    add("R1_grille", {"variant": "R1_shanlan", "view": "front", "camPos": [30, 88, 24], "camTgt": [2, 24, 7], "fov": 25, "uiType": "dash"}, 780, 700)

    # R2 详情小图
    add("R2_front", {"variant": "R2_fangtang", "view": "front", "uiType": "bars"}, 780, 700)
    add("R2_side", {"variant": "R2_fangtang", "view": "side", "uiType": "bars"}, 780, 700)
    add("R2_explode", {"variant": "R2_fangtang", "view": "iso", "explode": 0.85, "uiType": "bars"}, 880, 940)
    add("R2_macro", {"variant": "R2_fangtang", "view": "front", "camPos": [34, 96, 55], "camTgt": [2, 8, 25], "fov": 24, "uiType": "bars"}, 780, 700)

    # R3 详情小图（含方印精确位置特写）
    sp3 = specs["R3_tingsong"]
    seal_pos = panel_world_pt(sp3["alpha"], sp3["y_wc"], sp3["z_wc"], [32.0, 6.2, -2.0])
    win_pos = panel_world_pt(sp3["alpha"], sp3["y_wc"], sp3["z_wc"], [20.0, 22.0, -2.0])
    tgt3 = [seal_pos[i] * 0.76 + win_pos[i] * 0.24 for i in range(3)]
    add("R3_front", {"variant": "R3_tingsong", "view": "front", "uiType": "default"}, 780, 700)
    add("R3_side", {"variant": "R3_tingsong", "view": "side", "uiType": "default"}, 780, 700)
    add("R3_seal", {"variant": "R3_tingsong", "view": "front", "schemeIdx": 0,
                    "camPos": [tgt3[0] + 14, tgt3[1] + 56, tgt3[2] + 28], "camTgt": tgt3, "fov": 25}, 780, 700)
    add("R3_explode", {"variant": "R3_tingsong", "view": "iso", "explode": 0.85, "uiType": "default"}, 880, 940)

    # R4 详情小图 + 三档角度
    add("R4_front", {"variant": "R4_weicang", "view": "front", "uiType": "dash"}, 780, 700)
    add("R4_knob", {"variant": "R4_weicang", "view": "iso", "camPos": [96, 6, 38], "camTgt": [27.5, -17.0, 17.4], "fov": 26}, 780, 700)
    add("R4_explode", {"variant": "R4_weicang", "view": "iso", "explode": 0.85, "hardware": True, "uiType": "dash"}, 880, 940)
    add("R4_wires", {"variant": "R4_weicang", "view": "iso", "xray": True, "wires": True, "hardware": True,
                     "camPos": [-94, -108, 104], "camTgt": [0, -2, 26], "fov": 28, "transparentBg": False, "uiType": "dash"}, 900, 760)
    for a in (18, 28, 38):
        add(f"R4_ang{a}", {"variant": "R4_weicang", "view": "side", "angle": a, "uiType": "dash"}, 760, 680)

    # 配色方案整组 iso 图
    scheme_counts = {"R1_shanlan": 4, "R2_fangtang": 4, "R3_tingsong": 3, "R4_weicang": 3}
    for k, n in scheme_counts.items():
        for si in range(n):
            add(f"{k}_s{si}", {"variant": k, "view": "iso", "schemeIdx": si, "uiType": ui_by[k]}, 760, 700)

    # 结构图：内托板单件背面（新 vs A 原内侧面板）+ 四款打印摆盘
    add("plate_new_only", {"variant": "R1_shanlan", "onlyPart": "plate", "view": "iso",
                           "camPos": [30, -50, 44], "camTgt": [0, 12, 24], "fov": 26}, 1000, 860)
    add("plate_A_only", {"variant": "baseline_A", "onlyPart": "shim", "view": "iso",
                         "camPos": [46, -42, 52], "camTgt": [0, 20, 22], "fov": 26}, 1000, 860)
    add("R1_wires_xray", {"variant": "R1_shanlan", "view": "iso", "xray": True, "wires": True, "hardware": True,
                          "camPos": [-96, -104, 108], "camTgt": [0, 0, 25], "fov": 28, "transparentBg": False}, 980, 860)
    for k in ["R1_shanlan", "R2_fangtang", "R3_tingsong", "R4_weicang"]:
        add(f"bed_{k}", {"printBed": k, "view": "iso", "transparentBg": True}, 900, 680)

    # 要投影引线锚点的图：额外记录其 3D 世界点
    # R1 主图/爆炸图世界点按 root 在原点（未爆炸点直接给近似贴合点，引线指到部位附近即可）
    add("R1_callout_iso", {"variant": "R1_shanlan", "view": "iso", "uiType": "dash"}, 1100, 980, points={
        "win": [-6, 6, 34], "grille": [4, 27.35, 4.8], "base_side": [-22, 18, 4.0],
    })

    return jobs, anchors


async def render_all_raw():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    class QuietHandler(SimpleHTTPRequestHandler):
        extensions_map = {
            **SimpleHTTPRequestHandler.extensions_map,
            ".js": "text/javascript; charset=utf-8",
            ".mjs": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".stl": "model/stl",
            ".json": "application/json; charset=utf-8",
        }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ERG_DIR), **kwargs)

        def log_message(self, fmt, *args):
            pass

    http_port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", http_port), QuietHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    cdp_port = free_port()
    tmp = Path(tempfile.mkdtemp(prefix="ergo_render_chrome_"))
    chrome = subprocess.Popen([
        CHROME, "--headless=new", f"--remote-debugging-port={cdp_port}",
        f"--user-data-dir={tmp / 'profile'}", "--no-first-run", "--no-default-browser-check",
        "--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu-sandbox", "--enable-webgl",
        "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        "--window-size=1400,1100", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = cdp = None
    rendered = {}
    try:
        targets = None
        end = time.time() + 25
        while time.time() < end:
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2).read())
                if targets:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        target = next(x for x in targets if x.get("type") == "page")
        ws = await websockets.connect(target["webSocketDebuggerUrl"], max_size=256 * 1024 * 1024)
        cdp = MiniCDP(ws)
        await cdp.start()
        await cdp.send("Page.enable")
        await cdp.send("Runtime.enable")
        await cdp.send("Page.navigate", {"url": f"http://127.0.0.1:{http_port}/"})
        await cdp.wait_js("window.ErgoReady === true || !!window.ErgoLoadError", 90)
        err = await cdp.eval("window.ErgoLoadError || null")
        if err:
            raise RuntimeError(f"工作台加载失败: {err}")

        jobs, _ = build_jobs()
        t0 = time.time()
        for i, job in enumerate(jobs, 1):
            name = job["name"]
            opts = job["opts"]
            expr = f"window.ErgoAPI.setScene({json.dumps(opts)}).then(() => window.ErgoAPI.toDataURL())"
            data_url = await cdp.eval(expr, await_promise=True, timeout=90)
            raw = base64.b64decode(data_url.split(",", 1)[1])
            p = RAW_DIR / f"{name}.png"
            p.write_bytes(raw)
            rendered[name] = p

            if job["points"]:
                keys = list(job["points"].keys())
                pts = [job["points"][k] for k in keys]
                px = await cdp.eval(f"window.ErgoAPI.projectPoints({json.dumps(pts)})")
                rendered[name + "__anchors"] = {k: (px[j][0], px[j][1]) for j, k in enumerate(keys)}
            if i % 10 == 0 or i == len(jobs):
                print(f"  3D 渲染 {i}/{len(jobs)}（用时 {time.time() - t0:.1f}s）", flush=True)

        # 记录投影锚点到 json 供后续排版读取
        meta = {k: v for k, v in rendered.items() if isinstance(v, dict)}
        (RAW_DIR / "anchors.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return {k: v for k, v in rendered.items() if not isinstance(v, dict)}, meta
    finally:
        if ws:
            await ws.close()
        if cdp and cdp.reader:
            cdp.reader.cancel()
        # Windows 下直接 terminate 进程树
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(chrome.pid)], capture_output=True, timeout=10)
        except Exception:
            chrome.kill()
        httpd.shutdown()
        httpd.server_close()


# ---------- matplotlib 精确几何图与柱状图 ----------
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def make_ergo_diagrams() -> tuple[Path, Path]:
    specs = build_variants_spec()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 图 A：侧视等比例视线几何图（角度严格按真实数值绘制，人眼沿真实视线方向取射线距离）
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 5.6), dpi=110)
    eye_h, L_real = 430.0, 300.0
    panels = [
        ("现款 A：垂直屏 α = 0°", 0.0, 22.0, "#c94b40", True),
        ("R1 山岚：后倾 α = 25°", 25.0, specs["R1_shanlan"]["z_wc"], "#1e8e5a", False),
    ]
    for ax, (title, alpha, zc, col, is_a) in zip(axes, panels):
        th = alpha * math.pi / 180.0
        Ls = 34.0
        ux, uz = -math.sin(th), math.cos(th)   # 上屏方向：向后（左 -x）倾
        sx, sz = 0.0, zc
        bx, bz = sx - Ls / 2 * ux, sz - Ls / 2 * uz
        tx, tz = sx + Ls / 2 * ux, sz + Ls / 2 * uz

        ax.axhline(0, color="#8b877d", lw=2.2)
        ax.fill_between([-90, 190], -8, 0, color="#ebe8e1", zorder=0)
        if is_a:
            body_poly = Polygon([(-30, 0), (13, 0), (13, 44), (-30, 44)], closed=True,
                                facecolor="#f0eee7", edgecolor="#b8b4a8", lw=1.5, zorder=1)
            ax.add_patch(body_poly)
        else:
            slope = -math.tan(th)  # dx/dz 沿斜面
            x_at_base = bx + (10.0 - bz) * slope
            x_at_top = tx + (50.0 - tz) * slope
            body_poly = Polygon([(-27, 0), (x_at_base, 0), (x_at_top, 50), (-27, 40)], closed=True,
                                facecolor="#f3f1ea", edgecolor="#b8b4a8", lw=1.5, zorder=1)
            ax.add_patch(body_poly)
            ax.add_patch(Polygon([(-29, 0), (30, 0), (30, 10), (-29, 10)], closed=True,
                                 facecolor="#dfdcd3", edgecolor="#b8b4a8", lw=1.1, zorder=2))

        # 屏幕面线段
        ax.plot([bx, tx], [bz, tz], color=col, lw=7, solid_capstyle="round", zorder=4)

        # 屏幕法线箭头
        nx, nz = math.cos(th), math.sin(th)
        ax.annotate("", xy=(sx + 48 * nx, sz + 48 * nz), xytext=(sx, sz),
                    arrowprops=dict(arrowstyle="->", lw=2.4, color="#c85a3b"), zorder=5)
        # 法线标签放在法线下方，远离上方视线与角度弧
        ax.text(sx + 56 * nx, sz + 56 * nz - 8, f"法线 α={alpha:.0f}°", fontsize=9.5, color="#c85a3b",
                fontweight="bold", ha="center", va="top", zorder=8,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))

        # 人眼位置：沿真实视线方向 (L, H-zc) 取固定图上长度 155mm（等比例 -> 角度与真机完全一致）
        vx, vz = L_real, (eye_h - zc)
        vlen = math.hypot(vx, vz)
        R_draw = 155.0
        ex, ez = sx + R_draw * vx / vlen, sz + R_draw * vz / vlen
        theta_eye = math.degrees(math.atan2(vz, vx))
        inc = abs(theta_eye - alpha)
        inc_A = math.degrees(math.atan2(eye_h - 22.0, L_real))

        ax.plot([ex, sx], [ez, sz], color="#2f6fed", lw=2.2, ls="--", zorder=5)
        ax.scatter([ex], [ez], s=130, facecolor="#e7f0ff", edgecolor="#2f6fed", lw=2.4, zorder=7)
        ax.scatter([ex], [ez], s=24, color="#2f6fed", zorder=8)
        # 人眼标签放在眼点正上方，简短不跨框
        ax.text(ex, ez + 12, f"人眼方向 θ={theta_eye:.1f}°", fontsize=9.5, color="#2f6fed", fontweight="bold",
                ha="center", va="bottom", zorder=8,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))

        # 水平参考虚线
        ax.plot([sx, sx + 66], [sz, sz], color="#aaa59b", lw=1.2, ls=":", zorder=3)

        # 夹角圆弧（从法线角度 alpha 到视线角度 theta_eye）
        r_arc = 34.0
        arc = Arc((sx, sz), 2 * r_arc, 2 * r_arc, angle=0, theta1=alpha, theta2=theta_eye, color="#c85a3b", lw=2.2, zorder=6)
        ax.add_patch(arc)
        mid_a = math.radians((alpha + theta_eye) / 2)
        rr = r_arc + 23
        ax.text(sx + rr * math.cos(mid_a), sz + rr * math.sin(mid_a), f"{inc:.1f}°", fontsize=12.5,
                color="#c85a3b", fontweight="bold", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#f0c5bc", lw=1), zorder=9)

        # 左上角总结框：位置固定在最高处，不与眼标签（y≈165~180）重叠
        ax.text(-48, 224, f"入射夹角 {inc:.1f}°" + ("" if is_a else f"（A 为 {inc_A:.1f}°）"),
                fontsize=11.5, color=col, fontweight="bold", ha="left", va="center",
                bbox=dict(boxstyle="round,pad=0.4", fc="white", ec=col, lw=1.3), zorder=10)
        ax.text(-48, -20, f"屏心离地 Z={zc:.1f}mm  |  L={L_real:.0f}mm、眼高 H={eye_h:.0f}mm（角度按真实值等比绘制）",
                fontsize=8.5, color="#666", ha="left")

        ax.set_title(title, fontsize=12.5, fontweight="bold", color="#22252a", pad=8)
        ax.set_xlim(-60, 196)
        ax.set_ylim(-28, 250)
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")

    plt.tight_layout(pad=1.2)
    p1 = RAW_DIR / "ergo_side_geometry.png"
    fig.savefig(p1, dpi=110, facecolor="white")
    plt.close(fig)

    # 图 B：5 个距离档位入射夹角分组柱状图（注意 L_mm 是毫米，刻度换算为 cm）
    dists_mm = [r["L_mm"] for r in VERIFY["variants"]["R1_shanlan"]["metrics"]["ergo_view_table_Heye430"]]
    series = [
        ("现款 A（0°）", [r["inc_A_deg"] for r in VERIFY["variants"]["R1_shanlan"]["metrics"]["ergo_view_table_Heye430"]], "#8a8f99"),
        ("R1 山岚（25°）", [r["inc_new_deg"] for r in VERIFY["variants"]["R1_shanlan"]["metrics"]["ergo_view_table_Heye430"]], "#3b82c4"),
        ("R2 方糖（28°）", [r["inc_new_deg"] for r in VERIFY["variants"]["R2_fangtang"]["metrics"]["ergo_view_table_Heye430"]], "#7a8b58"),
        ("R3 听松（30°）", [r["inc_new_deg"] for r in VERIFY["variants"]["R3_tingsong"]["metrics"]["ergo_view_table_Heye430"]], "#c85a3b"),
    ]
    fig, ax = plt.subplots(figsize=(10.4, 5.6), dpi=110)
    x = np.arange(len(dists_mm))
    w = 0.19
    for i, (lab, vals, c) in enumerate(series):
        bars = ax.bar(x + (i - 1.5) * w, vals, w * 0.92, label=lab, color=c, zorder=3)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.9, f"{v:.1f}", ha="center", va="bottom",
                    fontsize=8.8, fontweight="bold", color=c)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{d / 10:.0f} cm" for d in dists_mm], fontsize=11, fontweight="bold")
    ax.set_xlabel("屏幕中心到人眼的水平距离 L（坐姿眼高距桌面 430 mm）", fontsize=10.5, color="#444")
    ax.set_ylabel("视线与屏幕法线夹角（°，越小越正对屏幕）", fontsize=10.5, color="#444")
    ax.set_ylim(0, 70)
    ax.grid(axis="y", color="#e8e6e0", lw=1, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", frameon=False, fontsize=9.5, ncol=2)
    ax.set_title("不同摆放距离下的屏幕入射夹角对比（越小越不容易偏色/发灰）", fontsize=12.5, fontweight="bold", pad=10)
    plt.tight_layout(pad=1.1)
    p2 = RAW_DIR / "ergo_incidence_bars.png"
    fig.savefig(p2, dpi=110, facecolor="white")
    plt.close(fig)
    return p1, p2


if __name__ == "__main__":
    # 允许只跑 raw 渲染测试或完整流程（完整流程在下方导入 compose_all）
    from render_boards import compose_all  # noqa: E402
    asyncio.run(compose_all(render_all_raw, make_ergo_diagrams, globals()))
