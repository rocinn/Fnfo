"""导出正式 E_eva 三件套打印 STL、官网分色预览辅助层与 AMS 四色分件参考网格（纯配色齐平嵌件版）。

用法（Windows 默认 OpenSCAD 路径，其他平台用环境变量 OPENSCAD 指定）：
    python esp32_screen/esp32c3_mini_0.96tft/case/variants/build_e_variant.py

约束：
- stl/ 下严格只有三件打印 STL：esp32c3_base / esp32c3_cover / display_shim（一体前面板，part="all"）。
- render/ 下 trim/signal/core 三个文件仅供官网查看器与 assembly.scad 分色叠加显示，不是额外打印件。
- ams_parts/ 下 body/trim/core/signal 四个网格互不重叠（对应紫/翠绿/浅灰/暖橙），供普通 4 槽 AMS 作为同一对象
  的多个零件导入；脚本自检四件体积和等于 stl/display_shim.stl 一体件体积（误差 <0.01%）。
"""
from pathlib import Path
import math
import os
import shutil
import struct
import subprocess

HERE = Path(__file__).resolve().parent
VDIR = HERE / "E_eva"
COLOR_PARTS = ("body", "trim", "core", "signal")


def find_openscad() -> str:
    env = os.environ.get("OPENSCAD")
    if env:
        return env
    found = shutil.which("openscad")
    if found:
        return found
    win_default = Path(r"C:\Program Files\OpenSCAD\openscad.exe")
    if win_default.exists():
        return str(win_default)
    raise SystemExit("未找到 OpenSCAD，请设置环境变量 OPENSCAD")


def run_export(openscad: str, scad: Path, out: Path, part: str | None = None) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [openscad, "--export-format", "binstl", "-o", str(out)]
    if part is not None:
        cmd.append(f'-Dpart="{part}"')
    cmd.append(str(scad))
    print(f"导出 {out.relative_to(VDIR)}", flush=True)
    subprocess.run(cmd, check=True)


def stl_volume(path: Path) -> tuple[int, float]:
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    assert 84 + n * 50 == len(data), f"{path.name} 二进制 STL 长度异常"
    vol = 0.0
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12f", data, off)
        ax, ay, az = vals[3], vals[4], vals[5]
        bx, by, bz = vals[6], vals[7], vals[8]
        cx, cy, cz = vals[9], vals[10], vals[11]
        cx_y_cz = by * cz - bz * cy
        cx_z_cx = bz * cx - bx * cz
        cx_x_cy = bx * cy - by * cx
        vol += ax * cx_y_cz + ay * cx_z_cx + az * cx_x_cy
        off += 50
    vol /= 6.0
    return n, abs(vol)


def main() -> None:
    openscad = find_openscad()
    parts = VDIR / "parts"

    for name in ("esp32c3_base", "esp32c3_cover"):
        run_export(openscad, parts / f"{name}.scad", VDIR / "stl" / f"{name}.stl")
    run_export(openscad, parts / "display_shim.scad", VDIR / "stl" / "display_shim.stl", "all")

    # 官网分色叠加预览辅助层（trim=翠绿四块，signal=暖橙对角两点，core=浅灰两侧条；均不单独打印）
    for part in ("trim", "signal", "core"):
        run_export(openscad, parts / "display_shim.scad", VDIR / "render" / f"display_shim_{part}.stl", part)

    # AMS 四色多零件导入参考（互不重叠）
    for part in COLOR_PARTS:
        run_export(openscad, parts / "display_shim.scad", VDIR / "ams_parts" / f"{part}.stl", part)

    stl_files = sorted(p.name for p in (VDIR / "stl").glob("*.stl"))
    assert stl_files == ["display_shim.stl", "esp32c3_base.stl", "esp32c3_cover.stl"], f"stl/ 打印件数量异常: {stl_files}"
    ams_files = sorted(p.name for p in (VDIR / "ams_parts").glob("*.stl"))
    assert ams_files == sorted(f"{p}.stl" for p in COLOR_PARTS), f"ams_parts/ 文件集异常: {ams_files}"

    n_all, v_all = stl_volume(VDIR / "stl" / "display_shim.stl")
    vols = [stl_volume(VDIR / "ams_parts" / f"{p}.stl")[1] for p in COLOR_PARTS]
    v_sum = sum(vols)
    diff_pct = abs(v_all - v_sum) / v_all * 100.0
    assert math.isfinite(diff_pct) and diff_pct < 0.01, f"四件体积和不守恒: {v_all} vs {v_sum} ({diff_pct}%)"
    print(f"自检通过：stl/ 严格三件；一体件 {n_all} 面 / {v_all:.3f} mm³，AMS 四件体积和差 {diff_pct:.5f}%")


if __name__ == "__main__":
    main()
