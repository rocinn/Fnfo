"""导出 F-01 光之色带概念外壳 STL（只写入 tiga_preview/，不改动正式 variants 与固件）。

用法：
    python tiga_preview/concept/build_tiga_concept.py
环境变量 OPENSCAD 可指定 OpenSCAD 可执行文件路径。
"""
from pathlib import Path
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent
STL_OUT = ROOT / "stl"
PARTS_SCAD = HERE / "parts"
A_VARIANT = REPO / "esp32_screen" / "esp32c3_mini_0.96tft" / "case" / "variants" / "A_shape_only" / "stl"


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


def export(openscad: str, scad: Path, out: Path, params: dict[str, object] | None = None) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [openscad, "--export-format", "binstl", "-o", str(out)]
    for k, v in (params or {}).items():
        value = f'"{v}"' if isinstance(v, str) else str(v)
        cmd.append(f"-D{k}={value}")
    cmd.append(str(scad))
    print("导出", out.relative_to(ROOT), flush=True)
    subprocess.run(cmd, check=True)


def main() -> None:
    openscad = find_openscad()
    for name in ("esp32c3_base", "esp32c3_cover", "display_shim"):
        shutil.copy2(A_VARIANT / f"{name}.stl", STL_OUT / f"a_{name}.stl")

    shim_scad = PARTS_SCAD / "display_shim.scad"
    jobs = [
        (PARTS_SCAD / "esp32c3_base.scad", STL_OUT / "esp32c3_base.stl", None),
        (PARTS_SCAD / "esp32c3_cover.scad", STL_OUT / "esp32c3_cover.stl", None),
        (shim_scad, STL_OUT / "display_shim.stl", {"part": "all"}),
    ]
    for part in ("body", "red", "purple", "accent"):
        jobs.append((shim_scad, STL_OUT / "parts" / f"{part}.stl", {"part": part}))
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(export, openscad, scad, out, params) for scad, out, params in jobs]
        for fut in futs:
            fut.result()
    print("全部 STL 导出完成（一体三件套 + 常规四色分件）。")


if __name__ == "__main__":
    main()
