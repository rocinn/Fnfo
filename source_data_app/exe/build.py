#!/usr/bin/env python3
"""Build a versioned native Windows Fnfo executable (local or exe-v* CI tag)."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def normalize_version(value):
    version = value.strip()
    for prefix in ("exe-v", "v"):
        if version.startswith(prefix):
            version = version[len(prefix):]
            break
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("版本必须为 x.y.z，例如 1.0.0 或 exe-v1.0.0")
    return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="x.y.z、v<x.y.z> 或 exe-v<x.y.z>")
    args = parser.parse_args()
    version = normalize_version(args.version)
    if os.name != "nt":
        raise SystemExit("Windows EXE 必须在 Windows runner / Windows 本机构建")
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("请使用 Python 3.12 x64，并先安装 source_data_app/exe/requirements.lock")

    staging = ROOT / "build" / f"pc-v{version}"
    staging.mkdir(parents=True, exist_ok=True)
    version_file = staging / "pc_version.txt"
    version_file.write_text(version + "\n", encoding="ascii")

    dist = ROOT / "dist" / f"exe-v{version}"
    work = ROOT / "build" / f"pyinstaller-v{version}"
    env = os.environ.copy()
    env["FNFO_VERSION"] = version
    env["FNFO_PC_VERSION_FILE"] = str(version_file)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--distpath", str(dist), "--workpath", str(work),
        str(Path(__file__).resolve().parent / "fnfo-pc.spec"),
    ], cwd=ROOT, env=env, check=True)

    artifact = dist / f"fnfo-pc-v{version}.exe"
    if not artifact.is_file() or artifact.stat().st_size < 1_000_000:
        raise SystemExit(f"EXE 产物缺失或异常：{artifact}")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    checksum_file = dist / f"fnfo-pc-v{version}-SHA256SUMS.txt"
    checksum_file.write_bytes(f"{digest}  {artifact.name}\n".encode("ascii"))
    print(f"EXE_OK {artifact} ({artifact.stat().st_size} bytes)")
    print(f"SHA256 {digest}")


if __name__ == "__main__":
    main()
