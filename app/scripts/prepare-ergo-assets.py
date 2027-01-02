"""把 ergo 正式外壳的 STL 与无水印干净渲染图同步到官网 app/public。

- STL：从 ergo_preview/stl 原样拷贝（保持贴床打印姿态），不拷贝已淘汰的 1.4mm 补片。
- 图片：选用 working_files/ergo_render_raw 中的纯模型 RGBA 渲染（不带「预研/未试打」图板角标），
  转为 WebP 输出到 app/public/images/ergo，供款式卡、细节画廊、视角对比与 3D 降级图使用。

用法（仓库根目录执行）：
    python app/scripts/prepare-ergo-assets.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
STL_SRC = ROOT / "ergo_preview" / "stl"
RAW_IMG = ROOT / "working_files" / "ergo_render_raw"
STL_DST = ROOT / "app" / "public" / "models" / "ergo"
IMG_DST = ROOT / "app" / "public" / "images" / "ergo"


def copy_stls() -> None:
    dirs = {
        "R1_shanlan": ["base.stl", "shell.stl", "plate.stl"],
        "R2_fangtang": ["base.stl", "shell.stl", "plate.stl", "ring.stl", "bar.stl", "dot.stl"],
        "R3_tingsong": ["base.stl", "shell.stl", "plate.stl", "seal.stl"],
        "baseline_A": ["esp32c3_base.stl", "esp32c3_cover.stl", "display_shim.stl"],
    }
    for sub, files in dirs.items():
        out = STL_DST / sub
        out.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copyfile(STL_SRC / sub / f, out / f)
        print(f"STL {sub}: {len(files)} files")


# (源文件名, 输出名, 最大宽度, 质量)
IMAGES = [
    ("hero_R1_shanlan.png", "r1_hero.webp", 760, 88),
    ("hero_R2_fangtang.png", "r2_hero.webp", 760, 88),
    ("hero_R3_tingsong.png", "r3_hero.webp", 760, 88),
    ("hero_A.png", "a_hero.webp", 760, 88),
    ("eye_250.png", "eye_250.webp", 1280, 86),
    ("eye_300.png", "eye_300.webp", 1280, 86),
    ("R1_side.png", "r1_side.webp", 960, 88),
    ("R2_explode.png", "r2_explode.webp", 960, 88),
    ("R3_seal.png", "r3_seal.webp", 960, 88),
    ("R1_back.png", "r1_back.webp", 960, 88),
    ("R1_wires_xray.png", "r1_wires_xray.webp", 960, 86),
    ("bed_R2_fangtang.png", "bed_r2.webp", 1080, 86),
]


def convert_images() -> None:
    IMG_DST.mkdir(parents=True, exist_ok=True)
    for src_name, dst_name, max_w, quality in IMAGES:
        im = Image.open(RAW_IMG / src_name).convert("RGBA")
        if im.width > max_w:
            h = round(im.height * max_w / im.width)
            im = im.resize((max_w, h), Image.Resampling.LANCZOS)
        im.save(IMG_DST / dst_name, "WEBP", quality=quality, method=6)
        print(f"WEBP {dst_name}: {im.size}, {(IMG_DST / dst_name).stat().st_size // 1024} KB")


if __name__ == "__main__":
    copy_stls()
    convert_images()
