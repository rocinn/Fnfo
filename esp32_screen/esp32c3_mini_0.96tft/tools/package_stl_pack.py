#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包外壳发布 ZIP：A–F 七款单色打印 STL + R1/R2/R3 Ergo 斜屏系列 STL/3MF + 多色工程 + Pro Mini 换板底板 + SHA256SUMS。

用法：
  python esp32_screen/esp32c3_mini_0.96tft/tools/package_stl_pack.py \
      --version 1.5.1 --out-dir dist

产物（在 <out-dir>/stl-v<版本>/ 下）：
  fnfo-case-stl-3mf-v<版本>.zip
  fnfo-case-stl-3mf-v<版本>-SHA256SUMS.txt
  RELEASE_NOTES.md   （供 CI gh release create --notes-file 使用，不打包进 zip）
"""
import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
CASE_DIR = TOOLS_DIR.parent / "case"
REPO_ROOT = TOOLS_DIR.parents[2]
PRO_MINI_DIR = REPO_ROOT / "esp32_screen/esp32c3_pro_mini_0.96tft"
ERGO_DIR = REPO_ROOT / "ergo_preview"

VARIANTS = [
    ("A_shape_only", "A 简约", "单色三件套（无 AMS 分件 / 3MF）"),
    ("B_full", "B 完整", "单色三件套（无 AMS 分件 / 3MF）"),
    ("C_retro", "C 复古", "单色三件套（无 AMS 分件 / 3MF）"),
    ("D1_tv", "D1 小电视 · 内嵌天线浮雕", "双色 AMS（body/trim）+ 2 份 3MF（前面板 / 整套）"),
    ("D2_tv", "D2 小电视 · 外伸短粗 V 天线", "双色 AMS（body/trim）+ 2 份 3MF（前面板 / 整套）"),
    ("E_eva", "E 紫绿撞色", "四色 AMS（body/trim/core/signal）+ 3 份 3MF（四色前面板 / 四槽整套 / 五色整套）"),
    ("F_tiga", "F 光之色带", "四色 AMS（body/red/purple/accent）+ 2 份 3MF（四色前面板 / 四色整套）"),
]
# R 系列人体工学斜屏外壳（源文件位于仓库 ergo_preview/）：严格按清单收包，校验源目录 STL 与清单完全一致。
# 注意：绝不收录已废弃的 1.4mm 补片（supermini_spacer）或 baseline_A 对照件。
ERGO_SERIES = [
    {
        "key": "R1_shanlan",
        "label": "R1 山岚（25° 圆润楔形斜屏）",
        "stls": ["base.stl", "shell.stl", "plate.stl"],
        "3mf": [
            "R1_shanlan_mijia_plates_3slot.3mf",
            "R1_shanlan_mijia_single_plate_3slot.3mf",
        ],
        "preview": "R1_shanlan_mijia_3mf_preview.png",
        "note": "3 件主体 STL + 2 份分色 3MF（推荐按色分盘 0 换料版 / 同盘多色版）",
    },
    {
        "key": "R2_fangtang",
        "label": "R2 方糖（28° 硬糖复古嵌件斜屏）",
        "stls": ["base.stl", "shell.stl", "plate.stl", "ring.stl", "bar.stl", "dot.stl"],
        "3mf": [
            "R2_fangtang_olive_plates_4slot.3mf",
            "R2_fangtang_olive_single_plate_4slot.3mf",
        ],
        "preview": "R2_fangtang_olive_3mf_preview.png",
        "note": "6 件 STL（含 ring/bar/dot 三个 0.8mm 平打嵌件）+ 2 份分色 3MF",
    },
    {
        "key": "R3_tingsong",
        "label": "R3 听松（30° 中式留白相框斜屏）",
        "stls": ["base.stl", "shell.stl", "plate.stl", "seal.stl"],
        "3mf": [
            "R3_tingsong_xuanzhi_plates_4slot.3mf",
            "R3_tingsong_xuanzhi_single_plate_4slot.3mf",
        ],
        "preview": "R3_tingsong_xuanzhi_3mf_preview.png",
        "note": "4 件 STL（含可选朱砂方印 seal）+ 2 份分色 3MF",
    },
]

STL_NAMES = ("display_shim.stl", "esp32c3_base.stl", "esp32c3_cover.stl")
FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def read_config_stl_version() -> str:
    cfg = (REPO_ROOT / "app" / "src" / "config.ts").read_text(encoding="utf-8")
    m = re.search(r"STL_VERSION\s*=\s*'([^']+)'", cfg)
    if not m:
        raise SystemExit("未在 app/src/config.ts 找到 STL_VERSION")
    return m.group(1)


def build_readme(version: str) -> str:
    lines = [
        f"# Fnfo 外壳打印包 v{version}（STL + 3MF）",
        "",
        "本包包含 A–F 七款经典立式外壳与 **R1 / R2 / R3 三款 Ergo 人体工学斜屏外壳**（均适配 ESP32-C3 Super Mini）的打印 STL 与多色 3MF 工程、AMS 分件参考，以及 **ESP32-C3 Pro Mini 换板专用底板（仅适配 A–F）**。",
        "",
        "## 目录说明",
        "",
        "- `variants/<型号>/stl/`：正式打印 STL。A–F 每版严格三件（`esp32c3_base` / `esp32c3_cover` / `display_shim`）；R1–R3 为 `base` 底座 / `shell` 斜壳 / `plate` 屏幕内托板加各自嵌件（R2 含 `ring`/`bar`/`dot`，R3 含 `seal`）。",
        "- `variants/<型号>/3mf/`：多色 3MF 工程（D1 / D2 / E / F 及 R1 / R2 / R3 提供），可直接用 Bambu Studio 打开切片。R 系列附《分色 3MF 使用说明》与 3MF 盘面预览图。",
        "- `variants/<型号>/ams_parts/`：互不重叠的 AMS 分件导入参考（D1/D2 为 body+trim；E 为 body/trim/core/signal；F 为 body/red/purple/accent），供 PrusaSlicer 等自行拼装。",
        "- `boards/esp32c3_pro_mini/`：ESP32-C3 Pro Mini（板身 18×24 mm 实测、含 Type-C 总长 25.5 mm）换板专用底板（板坑 `18.4×24.0 mm`），含 `stl/`、`parts/` 源文件、说明与参考图。",
        "",
        "## 各型号内容",
        "",
        "| 型号 | 外观 | 打印内容 |",
        "| --- | --- | --- |",
    ]
    for key, label, note in VARIANTS:
        lines.append(f"| `{key}` | {label} | {note} |")
    for e in ERGO_SERIES:
        lines.append(f"| `{e['key']}` | {e['label']} | {e['note']} |")
    lines += [
        "",
        "## 重要提醒",
        "",
        "- **R1 / R2 / R3 Ergo 斜屏打印与装配（重要）**：三款均为固定后倾楔形，上盖（`shell`）与底座（`base`）在接缝处等大平齐、四边 0 外挑；正面 0 外露螺丝，由底部 **4 颗 M2×8 自攻**深井藏头锁付，屏幕用 **4 颗 M2×3 沉头**锁在 `plate` 内托板背面（孔位与 A 同源）。",
        "- **R 系列主板与板坑**：三款板坑均为 **18.4×22.8 mm 紧配坑**，按 Super Mini 实测 22.6 mm 板身（连 Type-C 凸尾 23.5 mm）直装设计，**无需补片（切勿放入任何 1.4mm 补片）**，且**不兼容 24 mm 长 Pro Mini**（Pro Mini 请使用 A–F 上盖/前面板配 `boards/esp32c3_pro_mini/` 底板）。后壁 Type-C 开口为 10.8×4.8 R1.5 贴底小孔。",
        "- **R 系列切片设置**：所有 R 系 STL 已按贴床打印姿态导出，导入 Bambu Studio 后**直接打印，请关闭支撑、不要开启自动朝向旋转零件**（建议 PLA/PETG、0.2 mm 层高、3 层壁、15% 填充）。多色优先选 `*_plates_*` 按色分盘 3MF（每盘单色、0 换料 0 冲刷）；无 AMS 可用 R2 平片嵌件或 R3 方印分色手嵌。",
        "- **换用 ESP32-C3 Pro Mini 主板**：只打印 `boards/esp32c3_pro_mini/stl/esp32c3_base.stl` 这一块底板（已实物试装验证，底面刻 `ESP32-C3 Pro Mini`）；上盖和前面板直接用 ZIP 内 `variants/A_shape_only/stl/`（或 B/D1/D2/E/F 同件，接口通用；C 圆角风格略有差异，详见 Pro Mini 目录 README），固件直接烧录官方 fnfo20 无需改代码。",
        "- **Super Mini 底板型号内刻**：自 v1.6.0 起七款 Super Mini 底板底面新增 `ESP32-C3 Super Mini` 型号凹刻（原 `rocinn` 与版本字母保留），装配外廓、板坑与孔位不变。",
        "- **不要叠打**：`ams_parts/` 与一体 `display_shim.stl` 是同一前面板的两种提供形式，只选其一；3MF 工程内已包含正确分件，直接打开对应 `.3mf` 即可，不要再导入 `stl/` 叠放。",
        "- `render/` 下的 trim/core/signal/red/purple/dot 等文件仅为网页三维预览分色辅助层，本包不收录，也不可当打印件。",
        "- 螺丝与螺丝刀：M2 自攻螺丝规格与装配关系见仓库 `case/README.md`。",
        "- 详细版本变更记录见随包附带的 `RELEASES.md`。",
        "",
    ]
    return "\n".join(lines)


def extract_release_notes(version: str) -> str:
    src = (CASE_DIR / "RELEASES.md").read_text(encoding="utf-8")
    m = re.search(rf"^## stl-v{re.escape(version)}[^\n]*\n(.*?)(?=^## stl-|\Z)", src, re.M | re.S)
    if not m:
        raise SystemExit(f"RELEASES.md 未找到 ## stl-v{version} 发布说明小节")
    body = m.group(1).strip()
    header = (
        f"外壳打印包 **v{version}**（`fnfo-case-stl-3mf-v{version}.zip`）：\n"
        "包含 A/B/C/D1/D2/E/F 七款经典外壳 + R1/R2/R3 Ergo 斜屏三款（STL 与分色 3MF）+ ESP32-C3 Pro Mini 换板专用底板、AMS 分件参考与多色 3MF 工程（附 SHA256 校验）。\n\n"
    )
    return header + (body + "\n" if body else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", required=True, help="STL 版本号 x.y.z")
    ap.add_argument("--out-dir", default="dist", help="输出根目录（默认 dist）")
    args = ap.parse_args()
    ver = args.version.strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        raise SystemExit(f"版本号必须为 x.y.z：{ver}")
    cfg_ver = read_config_stl_version()
    if cfg_ver != ver:
        raise SystemExit(f"版本不一致：传入 {ver}，但 app/src/config.ts STL_VERSION={cfg_ver}")

    base_name = f"fnfo-case-stl-3mf-v{ver}"
    out_dir = Path(args.out_dir) / f"stl-v{ver}"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{base_name}.zip"

    root_prefix = f"{base_name}/"
    entries = {}  # arcname -> bytes 或源 Path

    for key, _, _ in VARIANTS:
        vdir = CASE_DIR / "variants" / key
        stl_dir = vdir / "stl"
        actual_stls = sorted(p.name for p in stl_dir.glob("*.stl"))
        if sorted(STL_NAMES) != actual_stls:
            raise SystemExit(f"{key}/stl/ 文件不符（应严格三件套）：{actual_stls}")
        for name in STL_NAMES:
            arc = f"{root_prefix}variants/{key}/stl/{name}"
            entries[arc] = (stl_dir / name).read_bytes()

        ams_dir = vdir / "ams_parts"
        if ams_dir.is_dir():
            for p in sorted(ams_dir.glob("*.stl")):
                arc = f"{root_prefix}variants/{key}/ams_parts/{p.name}"
                entries[arc] = p.read_bytes()

        mf_dir = vdir / "3mf"
        mf_3mf_count = 0
        if mf_dir.is_dir():
            for p in sorted(mf_dir.iterdir()):
                if p.suffix.lower() == ".3mf":
                    # 校验 3MF 本身是合法 zip 包
                    with zipfile.ZipFile(p, "r") as zf:
                        bad = zf.testzip()
                        if bad:
                            raise SystemExit(f"损坏的 3MF：{p} 内部 {bad}")
                    mf_3mf_count += 1
                    entries[f"{root_prefix}variants/{key}/3mf/{p.name}"] = p.read_bytes()
                elif p.is_file() and p.suffix.lower() in (".md", ".png", ".json"):
                    entries[f"{root_prefix}variants/{key}/3mf/{p.name}"] = p.read_bytes()
        expected_mf = {"D1_tv": 2, "D2_tv": 2, "E_eva": 3, "F_tiga": 2}.get(key, 0)
        if mf_3mf_count != expected_mf:
            raise SystemExit(f"{key} 3MF 数量异常：期望 {expected_mf}，实际 {mf_3mf_count}")

    # R1 / R2 / R3 Ergo 人体工学斜屏外壳：STL 与分色 3MF 从 ergo_preview 原样收录
    for e in ERGO_SERIES:
        key = e["key"]
        src_stl_dir = ERGO_DIR / "stl" / key
        actual_stls = sorted(p.name for p in src_stl_dir.glob("*.stl"))
        if sorted(e["stls"]) != actual_stls:
            raise SystemExit(f"{key} STL 清单不符（严禁混入补片/多余件）：期望 {sorted(e['stls'])}，实际 {actual_stls}")
        for name in e["stls"]:
            entries[f"{root_prefix}variants/{key}/stl/{name}"] = (src_stl_dir / name).read_bytes()

        mf_dir = ERGO_DIR / "3mf"
        mf_count = 0
        for name in e["3mf"]:
            p = mf_dir / name
            if not p.is_file():
                raise SystemExit(f"缺少 {key} 的 3MF：{p}")
            with zipfile.ZipFile(p, "r") as zf:
                bad = zf.testzip()
                if bad:
                    raise SystemExit(f"损坏的 3MF：{p} 内部 {bad}")
            mf_count += 1
            entries[f"{root_prefix}variants/{key}/3mf/{name}"] = p.read_bytes()
        if mf_count != 2:
            raise SystemExit(f"{key} 3MF 数量异常：期望 2，实际 {mf_count}")

        # 各款附带预览图、共用的分色说明与验证报告（每款自包含）
        prev_png = mf_dir / "previews" / e["preview"]
        if not prev_png.is_file():
            raise SystemExit(f"缺少 {key} 3MF 预览图：{prev_png}")
        entries[f"{root_prefix}variants/{key}/3mf/preview_{key}.png"] = prev_png.read_bytes()
        doc_md = mf_dir / "README_分色3MF说明.md"
        if not doc_md.is_file():
            raise SystemExit(f"缺少分色 3MF 说明：{doc_md}")
        entries[f"{root_prefix}variants/{key}/3mf/README_分色3MF说明.md"] = doc_md.read_bytes()
        report_json = mf_dir / "multicolor_3mf_report.json"
        if report_json.is_file():
            entries[f"{root_prefix}variants/{key}/3mf/multicolor_3mf_report.json"] = report_json.read_bytes()

    # ESP32-C3 Pro Mini 换板专用底板（只含底板与源文件/说明，不冒充第 8 款外观变体）
    pm_rel = [
        ("case/stl/esp32c3_base.stl", "stl/esp32c3_base.stl"),
        ("case/parts/esp32c3_base.scad", "parts/esp32c3_base.scad"),
        ("README.md", "README.md"),
    ]
    for src_rel, arc_rel in pm_rel:
        src = PRO_MINI_DIR / src_rel
        if not src.is_file():
            raise SystemExit(f"缺少 Pro Mini 底板必需文件：{src}")
        entries[f"{root_prefix}boards/esp32c3_pro_mini/{arc_rel}"] = src.read_bytes()
    for img in sorted((PRO_MINI_DIR / "images").glob("*.png")):
        entries[f"{root_prefix}boards/esp32c3_pro_mini/images/{img.name}"] = img.read_bytes()

    entries[f"{root_prefix}README_打印说明.md"] = build_readme(ver).encode("utf-8")
    entries[f"{root_prefix}RELEASES.md"] = (CASE_DIR / "RELEASES.md").read_bytes()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for arc in sorted(entries):
            info = zipfile.ZipInfo(arc, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o644 << 16)
            zf.writestr(info, entries[arc])

    with zipfile.ZipFile(zip_path, "r") as zf:
        if zf.testzip() is not None:
            raise SystemExit("生成 ZIP 自检失败")
        names = zf.namelist()
        n_3mf = sum(1 for n in names if n.endswith(".3mf"))
        n_stl = sum(1 for n in names if n.endswith(".stl"))
    ergo_stl_total = sum(len(e["stls"]) for e in ERGO_SERIES)  # 3 + 6 + 4 = 13
    if n_3mf != 9 + 6 or n_stl != (21 + 1 + 2 + 2 + 4 + 4 + ergo_stl_total):
        raise SystemExit(f"ZIP 内文件数量异常：3MF={n_3mf}（应 15）, STL={n_stl}（应 47）")
    if any("supermini_spacer" in n or "baseline_A" in n for n in names):
        raise SystemExit("ZIP 内误混入补片或 baseline_A 对照件")

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sum_path = out_dir / f"{base_name}-SHA256SUMS.txt"
    sum_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8", newline="\n")

    notes_path = out_dir / "RELEASE_NOTES.md"
    notes_path.write_text(extract_release_notes(ver), encoding="utf-8", newline="\n")

    print(f"STL_3MF_PACK_OK {zip_path} ({zip_path.stat().st_size} bytes, {len(names)} 项: A–F 单色及换板 STL 22 + R 系打印 STL {ergo_stl_total} + A–F AMS STL 12 + 3MF {n_3mf})")
    print(f"SHA256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
