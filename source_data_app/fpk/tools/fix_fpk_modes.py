#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修正 fnpack 在 Windows 上打包丢失的可执行位。

fnpack 在 Windows 上生成的 .fpk 内所有文件均为 666 / 目录 777，cmd/ 下的
生命周期脚本没有可执行位，可能导致应用在 fnOS 上无法启动。本脚本把
.fpk（外层 tar.gz）以及其中 app.tgz（内层）的权限规范化：
  - cmd/ 下脚本、*.sh、*.py  -> 755
  - 其余文件                 -> 644
  - 目录                     -> 755

用法：python fix_fpk_modes.py [xxx.fpk]    # 缺省取当前目录唯一的 *.fpk
"""

import glob
import gzip
import io
import os
import sys
import tarfile

EXEC_SUFFIXES = (".sh", ".py")


def wanted_mode(name, isdir):
    if isdir:
        return 0o755
    base = os.path.basename(name)
    if name.startswith("cmd/") or base.endswith(EXEC_SUFFIXES):
        return 0o755
    return 0o644


def read_tar_members(data, gzipped):
    """读出 (tarinfo, bytes) 列表。"""
    buf = io.BytesIO(gzip.decompress(data) if gzipped else data)
    with tarfile.open(fileobj=buf, mode="r:") as src:
        return [(m, src.extractfile(m).read() if m.isfile() else None)
                for m in src.getmembers()]


def write_tar_bytes(entries, gzipped):
    """entries: [(tarinfo, bytes|None)]，写回 tar（可选 gzip）。
    注意：不能让 tarfile 以 w:gz 直写 fileobj——tarfile 不会关闭自己创建的
    GzipFile 包装，gzip 尾部不会落盘。先写纯 tar 再显式 compress 才完整。"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as out:
        for m, content in entries:
            m.mode = wanted_mode(m.name, m.isdir())
            m.uid = m.gid = 0
            m.uname = m.gname = ""
            if m.isfile():
                m.size = len(content)   # app.tgz 重打包后长度会变，必须同步
                out.addfile(m, io.BytesIO(content))
            else:
                out.addfile(m)
    data = buf.getvalue()
    return gzip.compress(data, 6) if gzipped else data


def main():
    args = sys.argv[1:]
    if args:
        fpk = args[0]
    else:
        candidates = glob.glob("*.fpk")
        if len(candidates) != 1:
            print(f"错误：当前目录下 *.fpk 数量不是 1 个（{candidates}），请显式指定文件")
            sys.exit(1)
        fpk = candidates[0]

    with open(fpk, "rb") as f:
        data = f.read()

    outer = read_tar_members(data, gzipped=True)
    fixed = []
    for m, content in outer:
        if m.isfile() and m.name == "app.tgz":
            content = write_tar_bytes(read_tar_members(content, gzipped=True), gzipped=True)
        fixed.append((m, content))
    result = write_tar_bytes(fixed, gzipped=True)

    tmp = fpk + ".tmp"
    with open(tmp, "wb") as f:
        f.write(result)
    os.replace(tmp, fpk)
    print(f"OK: 已修正可执行位 -> {fpk}")


if __name__ == "__main__":
    main()
