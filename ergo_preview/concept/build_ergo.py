#!/usr/bin/env python3
"""导出人体工学斜屏预研（R1~R4）全部 STL 与校验用装配态 STL（仅预研，不写正式 case/variants）。

用法：
    python ergo_preview/concept/build_ergo.py
环境变量 OPENSCAD 可指定 openscad.exe 路径。
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PARTS_DIR = REPO / "ergo_preview" / "concept" / "parts"
STL_ROOT = REPO / "ergo_preview" / "stl"
WORK_WORLD = REPO / "working_files" / "ergo_check" / "world_stl"
OPENSCAD = os.environ.get("OPENSCAD") or (
    r"C:\Program Files\OpenSCAD\openscad.exe" if Path(r"C:\Program Files\OpenSCAD\openscad.exe").exists() else "openscad"
)

# 每款：主目录、打印零件 part 名、装配坐标校验 part 名
VARIANTS = {
    "R1_shanlan": {
        "scad": "r1_shanlan.scad",
        "print_parts": ["base", "shell", "plate"],
        "world_parts": ["base", "shell", "plate"],
        "extra": [],
    },
    "R2_fangtang": {
        "scad": "r2_fangtang.scad",
        "print_parts": ["base", "shell", "plate", "ring", "bar", "dot"],
        "world_parts": ["base", "shell", "plate", "ring", "bar", "dot"],
        "extra": [],
    },
    "R3_tingsong": {
        "scad": "r3_tingsong.scad",
        "print_parts": ["base", "shell", "plate", "seal"],
        "world_parts": ["base", "shell", "plate", "seal"],
        "extra": [],
    },
    "R4_weicang": {
        "scad": "r4_weicang.scad",
        "print_parts": ["base", "body", "plate", "knob"],
        "world_parts": ["base", "body", "plate", "knob_r", "knob_l"],
        "extra": ["angle_sweep"],
    },
}


def run_openscad(scad_path: Path, out_stl: Path, defines: dict[str, object]) -> tuple[str, float, str]:
    out_stl.parent.mkdir(parents=True, exist_ok=True)
    cmd = [OPENSCAD, "--export-format", "binstl", "-o", str(out_stl)]
    for k, v in defines.items():
        val = f'"{v}"' if isinstance(v, str) else str(v)
        cmd += ["-D", f"{k}={val}"]
    cmd.append(str(scad_path))
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(scad_path.parent), capture_output=True, text=True, timeout=300)
    dt = time.time() - t0
    log = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0 or not out_stl.exists() or out_stl.stat().st_size < 100:
        raise RuntimeError(f"OpenSCAD 导出失败 {out_stl.name}: rc={p.returncode}\n{log}")
    warns = [ln for ln in log.splitlines() if "WARNING" in ln or "ERROR" in ln]
    return str(out_stl.relative_to(REPO)), round(dt, 2), "\n".join(warns)


def main() -> int:
    jobs = []
    # 共享 Super Mini 转换补片（用 R1 的 spacer part 导出一次）
    jobs.append((PARTS_DIR / VARIANTS["R1_shanlan"]["scad"],
                 STL_ROOT / "shared" / "supermini_spacer_1p4mm.stl", {"part": "spacer"}, "shared"))

    for key, spec in VARIANTS.items():
        scad = PARTS_DIR / spec["scad"]
        for pp in spec["print_parts"]:
            jobs.append((scad, STL_ROOT / key / f"{pp}.stl", {"part": pp}, f"{key}:{pp}"))
        wdir = WORK_WORLD / key
        for wp in spec["world_parts"]:
            part_expr = f"{wp}_world" if key != "R4_weicang" or wp != "base" else "base_world"
            jobs.append((scad, wdir / f"{wp}_world.stl", {"part": part_expr}, f"{key}:world:{wp}"))
        jobs.append((scad, wdir / "plate_local.stl", {"part": "plate_local"}, f"{key}:plate_local"))
        if key == "R4_weicang":
            # 额外导出 18°~38° 行程检查姿态下的 body/plate 世界坐标网格
            for ang in [18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38]:
                jobs.append((scad, WORK_WORLD / key / f"body_a{ang}.stl",
                             {"part": "body_at_angle", "angle_view": ang}, f"R4:body@{ang}"))

    print(f"共 {len(jobs)} 个 OpenSCAD 导出任务，8 核并发 6 线程...")
    t0 = time.time()
    warns_all = []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(run_openscad, s, o, d): tag for (s, o, d, tag) in jobs}
        for fut in cf.as_completed(futs):
            tag = futs[fut]
            path, dt, warns = fut.result()
            print(f"  [{dt:5.2f}s] {tag} -> {path}", flush=True)
            if warns:
                warns_all.append((tag, warns))
    print(f"全部导出完成，用时 {time.time() - t0:.1f}s")
    if warns_all:
        print("OpenSCAD 警告汇总：")
        for tag, w in warns_all:
            print(f"  {tag}: {w[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
