# -*- mode: python ; coding: utf-8 -*-
# 通用 Windows 构建：FNFO_VERSION 决定文件名，FNFO_PC_VERSION_FILE 写入运行时版本。
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = Path(SPECPATH).resolve().parents[1]
APP = ROOT / 'source_data_app' / 'fpk' / 'fnfo' / 'app'
VERSION = os.environ['FNFO_VERSION']
VERSION_FILE = os.environ['FNFO_PC_VERSION_FILE']

datas = [(str(APP / 'esp_prov'), 'esp_prov'), (VERSION_FILE, '.')]
binaries = []
hiddenimports = ['win_tray'] + collect_submodules('google.protobuf') + collect_submodules('winrt')
for package in ('webview', 'cryptography'):
    collected = collect_all(package)
    datas += collected[0]
    binaries += collected[1]
    hiddenimports += collected[2]

a = Analysis(
    [str(APP / 'bridge.py')],
    pathex=[str(APP)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=f'fnfo-pc-v{VERSION}',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(ROOT / 'source_data_app' / 'exe' / 'fnfo.ico')],
)
