"""导出正式 F_tiga 三件套打印 STL、官网分色预览辅助层与 AMS 多零件参考网格。

用法（Windows 默认 OpenSCAD 路径，其他平台用环境变量 OPENSCAD 指定）：
    python esp32_screen/esp32c3_mini_0.96tft/case/variants/build_f_variant.py

约束：
- stl/ 下严格只有三件打印 STL：esp32c3_base / esp32c3_cover / display_shim（一体前面板，part="all"）。
- render/ 下 red/purple/dot 三个辅助层仅供官网查看器与 assembly.scad 分色叠加显示，不单独打印。
- ams_parts/ 下 body/red/purple/accent 四个网格互不重叠，供 AMS 作为同一对象的多个零件导入；
  顶部保持纯银留白（无额外水晶包）；脚本自检四件体积和等于一体件体积且浮雕不超过 0.6mm。
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import math
import os
import shutil
import struct
import subprocess

HERE = Path(__file__).resolve().parent
VDIR = HERE / "F_tiga"
AMS_PARTS = ("body", "red", "purple", "accent")
RENDER_PARTS = (("red", "red"), ("purple", "purple"), ("dot", "accent"))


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


def stl_stats(path: Path) -> tuple[int, float, list[float], list[float]]:
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    assert 84 + n * 50 == len(data), f"{path.name} 二进制 STL 长度异常"
    vol = 0.0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12f", data, off)
        pts = [vals[3:6], vals[6:9], vals[9:12]]
        for p in pts:
            for k in range(3):
                lo[k] = min(lo[k], p[k])
                hi[k] = max(hi[k], p[k])
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts
        vol += ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)
        off += 50
    vol = abs(vol / 6.0)
    assert math.isfinite(vol) and vol > 0, f"{path.name} 体积异常"
    return n, vol, lo, hi


def main() -> None:
    openscad = find_openscad()
    parts = VDIR / "parts"
    shim_scad = parts / "display_shim.scad"

    jobs: list[tuple[Path, Path, str | None]] = [
        (parts / "esp32c3_base.scad", VDIR / "stl" / "esp32c3_base.stl", None),
        (parts / "esp32c3_cover.scad", VDIR / "stl" / "esp32c3_cover.stl", None),
        (shim_scad, VDIR / "stl" / "display_shim.stl", "all"),
    ]
    for field, part in RENDER_PARTS:
        jobs.append((shim_scad, VDIR / "render" / f"display_shim_{field}.stl", part))
    for part in AMS_PARTS:
        jobs.append((shim_scad, VDIR / "ams_parts" / f"{part}.stl", part))

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(run_export, openscad, scad, out, part) for scad, out, part in jobs]
        for fut in futs:
            fut.result()

    stl_files = sorted(p.name for p in (VDIR / "stl").glob("*.stl"))
    assert stl_files == ["display_shim.stl", "esp32c3_base.stl", "esp32c3_cover.stl"], f"stl/ 打印件数量异常: {stl_files}"
    ams_files = sorted(p.name for p in (VDIR / "ams_parts").glob("*.stl"))
    assert ams_files == ["accent.stl", "body.stl", "purple.stl", "red.stl"], f"ams_parts/ 文件异常: {ams_files}"
    render_files = sorted(p.name for p in (VDIR / "render").glob("*.stl"))
    assert render_files == ["display_shim_dot.stl", "display_shim_purple.stl", "display_shim_red.stl"], f"render/ 辅助层异常: {render_files}"

    n_all, v_all, lo_all, hi_all = stl_stats(VDIR / "stl" / "display_shim.stl")
    vols = [stl_stats(VDIR / "ams_parts" / f"{p}.stl")[1] for p in AMS_PARTS]
    v_sum = sum(vols)
    diff_pct = abs(v_all - v_sum) / v_all * 100.0
    assert math.isfinite(diff_pct) and diff_pct < 0.01, f"四件体积和不守恒: {v_all} vs {v_sum} ({diff_pct}%)"

    _, v_accent, lo_acc, hi_acc = stl_stats(VDIR / "ams_parts" / "accent.stl")
    _, _, lo_body, _ = stl_stats(VDIR / "ams_parts" / "body.stl")
    assert abs(lo_all[2] + 0.6) < 0.01 and abs(lo_body[2] + 0.6) < 0.01, "整体/body 浮雕应不超过 0.6mm（顶部无水晶包）"
    assert hi_acc[1] < 12.8 and abs((hi_acc[0] - lo_acc[0]) - 2.1) < 0.02 and v_accent < 4.0, "accent 分件应只包含下方 ⌀2.1mm 蓝点"

    print(f"自检通过：stl/ 严格三件；一体件 {n_all} 面 / {v_all:.3f} mm³，AMS 四件体积和差 {diff_pct:.5f}%，顶部纯银无水晶包且 accent 仅蓝点")


if __name__ == "__main__":
    main()
