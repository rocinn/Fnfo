#!/usr/bin/env python3
"""校验固件 fnfo20.ino、官网 tftSim.ts 与 bridge.py 的 UI 配色默认表一致，并校验 EVA 参考头文件镜像同步。
用法: python source_data_app/fpk/tools/check_ui_colors.py  （退出码 0=一致，1=漂移）"""
import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TS = ROOT / "app" / "src" / "lib" / "tftSim.ts"
INO = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "fnfo20.ino"
ROBOT_INO = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "robot_card.ino"
BRIDGE = ROOT / "source_data_app" / "fpk" / "fnfo" / "app" / "bridge.py"
EVA_ENGINE = ROOT / "eva_preview" / "screen-engine.js"
CANONICAL_HEADER = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "ui_eva01_reference.h"
HEADER_MIRRORS = [
    ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "ui_eva01_reference.h",
    ROOT / "eva_preview" / "firmware" / "ui_eva01_reference.h",
]
D_ENGINE = ROOT / "d_tv_preview" / "screen-engine.js"
D_HEADERS = {
    "d1": ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "ui_d1_tv.h",
    "d2": ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "ui_d2_tv.h",
}
D_HEADER_MIRRORS = [
    (D_HEADERS["d1"], ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "ui_d1_tv.h"),
    (D_HEADERS["d1"], ROOT / "d_tv_preview" / "firmware" / "ui_d1_tv.h"),
    (D_HEADERS["d2"], ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "ui_d2_tv.h"),
    (D_HEADERS["d2"], ROOT / "d_tv_preview" / "firmware" / "ui_d2_tv.h"),
]
TIGA_ENGINE = ROOT / "tiga_preview" / "screen-engine.js"
TIGA_HEADER = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "ui_tiga.h"
TIGA_HEADER_MIRRORS = [
    (TIGA_HEADER, ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "ui_tiga.h"),
    (TIGA_HEADER, ROOT / "tiga_preview" / "firmware" / "ui_tiga.h"),
]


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


def bridge_defaults_and_types():
    tree = ast.parse(BRIDGE.read_text(encoding="utf-8"))
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("UI_COLOR_DEFAULTS", "UI_TYPES"):
                    vals[target.id] = ast.literal_eval(node.value)
    return vals.get("UI_COLOR_DEFAULTS", {}), vals.get("UI_TYPES", ())


def eva_classic_theme():
    src = EVA_ENGINE.read_text(encoding="utf-8")
    m = re.search(r"classic:\s*\{([^}]*)\}", src)
    if not m:
        raise SystemExit("screen-engine.js 未找到 SCREEN_THEMES.classic")
    return {k: "#" + v.upper() for k, v in re.findall(r"(\w+):\s*'#([0-9A-Fa-f]{6})'", m.group(1))}


def d_engine_defaults(const_name):
    src = D_ENGINE.read_text(encoding="utf-8")
    m = re.search(rf"\b{const_name}\s*=\s*\{{([^}}]*)\}}", src)
    if not m:
        raise SystemExit(f"screen-engine.js 未找到 {const_name}")
    return {k: "#" + v.upper() for k, v in re.findall(r"(\w+):\s*'#([0-9A-Fa-f]{6})'", m.group(1))}


def tiga_engine_defaults():
    src = TIGA_ENGINE.read_text(encoding="utf-8")
    m = re.search(r"\bTIGA_DEFAULTS\s*=\s*\{([^}]*)\}", src)
    if not m:
        raise SystemExit("tiga_preview/screen-engine.js 未找到 TIGA_DEFAULTS")
    return {k: "#" + v.upper() for k, v in re.findall(r"(\w+):\s*'#([0-9A-Fa-f]{6})'", m.group(1))}


def compare_tables(name_a, a, name_b, b, errors):
    for layout in sorted(set(a) | set(b)):
        for key in sorted(set(a.get(layout, {})) | set(b.get(layout, {}))):
            va, vb = a.get(layout, {}).get(key), b.get(layout, {}).get(key)
            if va != vb:
                errors.append(f"漂移: {layout}.{key}: {name_a}={va} {name_b}={vb}")


def main():
    errors = []
    ts = ts_defaults()
    ino = ino_keys()
    bridge, ui_types = bridge_defaults_and_types()
    compare_tables("tftSim", ts, "ino", ino, errors)
    compare_tables("tftSim", ts, "bridge", bridge, errors)
    if set(ui_types) != set(ts) or len(ui_types) != len(ts):
        errors.append(f"UI_TYPES 与默认表布局不一致: UI_TYPES={ui_types} keys={list(ts)}")

    if "eva" not in ts:
        errors.append("缺少 eva 布局默认配色")
    else:
        classic = eva_classic_theme()
        compare_tables("tftSim.eva", {"eva": ts["eva"]}, "SCREEN_THEMES.classic", {"eva": classic}, errors)
        if len(ts["eva"]) != 7:
            errors.append(f"eva 配色槽位应为 7 个，实际 {len(ts['eva'])}")

    if not CANONICAL_HEADER.is_file():
        errors.append(f"缺少生产 EVA 头文件: {CANONICAL_HEADER.relative_to(ROOT)}")
    else:
        canon_bytes = CANONICAL_HEADER.read_bytes()
        for mirror in HEADER_MIRRORS:
            if not mirror.is_file():
                errors.append(f"缺少 EVA 头文件镜像: {mirror.relative_to(ROOT)}")
            elif mirror.read_bytes() != canon_bytes:
                errors.append(f"EVA 头文件镜像与规范源不一致: {mirror.relative_to(ROOT)}")

    for layout, const_name in (("d1", "D1_DEFAULTS"), ("d2", "D2_DEFAULTS")):
        if layout not in ts:
            errors.append(f"缺少 {layout} 布局默认配色")
        else:
            want_n = 6 if layout == 'd1' else 7
            if len(ts[layout]) != want_n:
                errors.append(f"{layout} 配色槽位应为 {want_n} 个，实际 {len(ts[layout])}")
            compare_tables(f"tftSim.{layout}", {layout: ts[layout]},
                           f"D_ENGINE.{const_name}", {layout: d_engine_defaults(const_name)}, errors)
        canon = D_HEADERS[layout]
        if not canon.is_file():
            errors.append(f"缺少生产 D 头文件: {canon.relative_to(ROOT)}")

    for canon, mirror in D_HEADER_MIRRORS:
        if not mirror.is_file():
            errors.append(f"缺少 D 头文件镜像: {mirror.relative_to(ROOT)}")
        elif canon.is_file() and mirror.read_bytes() != canon.read_bytes():
            errors.append(f"D 头文件镜像与规范源不一致: {mirror.relative_to(ROOT)}")

    if "tiga" not in ts:
        errors.append("缺少 tiga 布局默认配色")
    else:
        if len(ts["tiga"]) != 6:
            errors.append(f"tiga 配色槽位应为 6 个，实际 {len(ts['tiga'])}")
        compare_tables("tftSim.tiga", {"tiga": ts["tiga"]},
                       "tiga_engine.TIGA_DEFAULTS", {"tiga": tiga_engine_defaults()}, errors)
    if not TIGA_HEADER.is_file():
        errors.append(f"缺少生产 F 头文件: {TIGA_HEADER.relative_to(ROOT)}")
    for canon, mirror in TIGA_HEADER_MIRRORS:
        if not mirror.is_file():
            errors.append(f"缺少 tiga 头文件镜像: {mirror.relative_to(ROOT)}")
        elif canon.is_file() and mirror.read_bytes() != canon.read_bytes():
            errors.append(f"tiga 头文件镜像与规范源不一致: {mirror.relative_to(ROOT)}")

    total_slots = sum(len(v) for v in ts.values())
    mlim = re.search(r"^UI_COLORS_LIMIT\s*=\s*(\d+)", BRIDGE.read_text(encoding="utf-8"), re.M)
    limit = int(mlim.group(1)) if mlim else 0
    if total_slots > limit:
        errors.append(f"配色槽位总数 {total_slots} 超过 UI_COLORS_LIMIT={limit}")

    for sketch in (INO, ROBOT_INO):
        src = sketch.read_text(encoding="utf-8")
        rel = sketch.relative_to(ROOT)
        for hdr in ("ui_eva01_reference.h", "ui_d1_tv.h", "ui_d2_tv.h", "ui_tiga.h"):
            if f'#include "{hdr}"' not in src:
                errors.append(f"{rel} 未包含 {hdr}")
        for u in ("eva", "d1", "d2", "tiga"):
            if f'uiType != "{u}"' not in src or f'uiType == "{u}"' not in src:
                errors.append(f"{rel} 未接入 uiType={u} 白名单与绘制分派")

    node_bin = shutil.which("node.exe") or shutil.which("node")
    if not node_bin:
        errors.append("未找到 node，无法校验 tft_sim.py 生成同步状态")
    else:
        sync_script = str(ROOT / "source_data_app" / "fpk" / "tools" / "sync_tft_sim.js")
        cmd = [node_bin, sync_script, "--check"]
        if node_bin.lower().endswith((".cmd", ".bat")):
            cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c"] + cmd
        sync_check = subprocess.run(
            cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        )
        if sync_check.returncode != 0:
            errors.append((sync_check.stderr or sync_check.stdout).strip())
    if errors:
        for e in errors:
            print(e)
        return 1
    n = sum(len(v) for v in ts.values())
    print(f"配色默认表、E/D/F 头文件镜像与状态页仿真生成文件一致（{len(ts)} 布局 / {n} 槽位 / 3 套默认表 + D/F 工作台表 / 8 份镜像）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
