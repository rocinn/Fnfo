"""导出正式 D1_tv / D2_tv 三件套二进制 STL，以及官网分色预览辅助层。

用法（Windows 默认 OpenSCAD 路径，其他平台用环境变量 OPENSCAD 指定）：
    python esp32_screen/esp32c3_mini_0.96tft/case/variants/build_d_variants.py

stl/ 下每版严格只有三件打印 STL；render/display_shim_trim.stl 只供三维查看器分色预览。
"""
from pathlib import Path
import os
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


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


def run_export(openscad: str, scad: Path, out: Path, part: str = "all") -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        openscad, "--export-format", "binstl",
        "-o", str(out), f'-Dpart="{part}"', str(scad),
    ]
    subprocess.run(cmd, check=True)


def main() -> None:
    openscad = find_openscad()
    for dirname in ("D1_tv", "D2_tv"):
        vdir = HERE / dirname
        for part in ("esp32c3_base", "esp32c3_cover", "display_shim"):
            run_export(openscad, vdir / "parts" / f"{part}.scad", vdir / "stl" / f"{part}.stl")
        run_export(
            openscad,
            vdir / "parts" / "display_shim.scad",
            vdir / "render" / "display_shim_trim.stl",
            part="trim",
        )
        print(f"已导出 {dirname}")


if __name__ == "__main__":
    main()
