"""导出 E 紫绿撞色纯配色前面板与 A 继承底座/上盖 STL（只写入 eva_preview/，不改动正式 variants）。

用法：
    python eva_preview/concept/build_eva_concept.py
    python eva_preview/concept/verify_eva.py
环境变量 OPENSCAD 可指定 OpenSCAD 可执行文件路径。
"""
from pathlib import Path
import os
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STL_OUT = ROOT / "stl"
PARTS_SCAD = HERE / "parts"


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
    export(openscad, PARTS_SCAD / "esp32c3_base.scad", STL_OUT / "esp32c3_base.stl")
    export(openscad, PARTS_SCAD / "esp32c3_cover.scad", STL_OUT / "esp32c3_cover.stl")
    export(openscad, PARTS_SCAD / "display_shim.scad", STL_OUT / "display_shim.stl", {"part": "all"})
    for part in ("body", "trim", "core", "signal"):
        export(openscad, PARTS_SCAD / "display_shim.scad", STL_OUT / "parts" / f"{part}.stl", {"part": part})
    print("全部 STL 导出完成。")


if __name__ == "__main__":
    main()
