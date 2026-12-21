#!/usr/bin/env python3
"""校验固件 fnfo20.ino 的 UI_COLOR_KEYS 与官网 tftSim.ts 的 UI_COLOR_DEFAULTS 完全一致。
用法: python source_data_app/fpk/tools/check_ui_colors.py  （退出码 0=一致，1=漂移）"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TS = ROOT / "app" / "src" / "lib" / "tftSim.ts"
INO = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "fnfo20.ino"

def ts_defaults():
    src = TS.read_text(encoding="utf-8")
    m = re.search(r"export const UI_COLOR_DEFAULTS[^=]*=\s*\{(.*?)\n\}", src, re.S)
    if not m:
        raise SystemExit("tftSim.ts 未找到 UI_COLOR_DEFAULTS")
    out = {}
    for layout, block in re.findall(r"(\w+):\s*\{([^}]*)\}", m.group(1)):
        out[layout] = {k: "#" + v.upper() for k, v in re.findall(r"(\w+):\s*'#([0-9A-Fa-f]{6})'", block)}
    return out

def ino_keys():
    src = INO.read_text(encoding="utf-8")
    m = re.search(r"UI_COLOR_KEYS\[\]\s*=\s*\{(.*?)\};", src, re.S)
    if not m:
        raise SystemExit("fnfo20.ino 未找到 UI_COLOR_KEYS")
    out = {}
    for layout, key, r, g, b in re.findall(
            r'\{"(\w+)",\s*"(\w+)",\s*&\w+,\s*COL565\((\d+),\s*(\d+),\s*(\d+)\)\}', m.group(1)):
        out.setdefault(layout, {})[key] = "#%02X%02X%02X" % (int(r), int(g), int(b))
    return out

ts, ino = ts_defaults(), ino_keys()
if ts == ino:
    n = sum(len(v) for v in ts.values())
    print(f"配色默认表一致（{len(ts)} 布局 / {n} 槽位）")
    sys.exit(0)
for layout in sorted(set(ts) | set(ino)):
    for key in sorted(set(ts.get(layout, {})) | set(ino.get(layout, {}))):
        a, b = ts.get(layout, {}).get(key), ino.get(layout, {}).get(key)
        if a != b:
            print(f"漂移: {layout}.{key}: tftSim={a} ino={b}")
sys.exit(1)
