"""Build isolated D-concept preview meshes with OpenSCAD.

This script only writes into d_tv_preview/; official case variants are untouched.
"""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCAD = HERE / "D_display_shim_concept.scad"
OUT = ROOT / "stl"
OPENSCAD = Path(r"C:\Program Files\OpenSCAD\openscad.exe")

JOBS = [
    ("D_body_relief.stl", {"part": "body", "antenna_mode": 0, "cbore": 0}),
    ("D_body_relief_cb.stl", {"part": "body", "antenna_mode": 0, "cbore": 1}),
    ("D_body_ears.stl", {"part": "body", "antenna_mode": 1, "cbore": 0}),
    ("D_body_ears_cb.stl", {"part": "body", "antenna_mode": 1, "cbore": 1}),
    ("D_trim.stl", {"part": "trim", "antenna_mode": 0, "cbore": 0}),
    ("D_print_relief_concept.stl", {"part": "all", "antenna_mode": 0, "cbore": 0}),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, params in JOBS:
        cmd = [str(OPENSCAD), "--export-format", "binstl", "-o", str(OUT / name)]
        for k, v in params.items():
            value = f'"{v}"' if isinstance(v, str) else str(v)
            cmd.append(f"-D{k}={value}")
        cmd.append(str(SCAD))
        print("Running", " ".join(cmd))
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
