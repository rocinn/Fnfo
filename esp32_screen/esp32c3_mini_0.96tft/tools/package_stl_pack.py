#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包外壳发布 ZIP：七款单色打印 STL + 多色 3MF 工程（含 AMS 分件与打印说明）+ SHA256SUMS。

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

VARIANTS = [
    ("A_shape_only", "A 简约", "单色三件套（无 AMS 分件 / 3MF）"),
    ("B_full", "B 完整", "单色三件套（无 AMS 分件 / 3MF）"),
    ("C_retro", "C 复古", "单色三件套（无 AMS 分件 / 3MF）"),
    ("D1_tv", "D1 小电视 · 内嵌天线浮雕", "双色 AMS（body/trim）+ 2 份 3MF（前面板 / 整套）"),
    ("D2_tv", "D2 小电视 · 外伸短粗 V 天线", "双色 AMS（body/trim）+ 2 份 3MF（前面板 / 整套）"),
    ("E_eva", "E 紫绿撞色", "四色 AMS（body/trim/core/signal）+ 3 份 3MF（四色前面板 / 四槽整套 / 五色整套）"),
    ("F_tiga", "F 光之色带", "四色 AMS（body/red/purple/accent）+ 2 份 3MF（四色前面板 / 四色整套）"),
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
        "本包同时包含七款外壳的单色打印 STL、AMS 分件参考，以及多色 Bambu Studio 3MF 工程。",
        "",
        "## 目录说明",
        "",
        "- `variants/<型号>/stl/`：正式单色打印三件套（每版严格三件：`esp32c3_base` 底板 / `esp32c3_cover` 盖子 / `display_shim` 前面板）。",
        "- `variants/<型号>/3mf/`：多色 3MF 工程（仅 D1 / D2 / E / F 提供），可直接用 Bambu Studio 打开切片，附各目录打印说明与盘面预览图。",
        "- `variants/<型号>/ams_parts/`：互不重叠的 AMS 分件导入参考（D1/D2 为 body+trim；E 为 body/trim/core/signal；F 为 body/red/purple/accent），供 PrusaSlicer 等自行拼装。",
        "",
        "## 各型号内容",
        "",
        "| 型号 | 外观 | 打印内容 |",
        "| --- | --- | --- |",
    ]
    for key, label, note in VARIANTS:
        lines.append(f"| `{key}` | {label} | {note} |")
    lines += [
        "",
        "## 重要提醒",
        "",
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
    body = m.group(1).strip() if m else ""
    header = (
        f"外壳打印包 **v{version}**（`fnfo-case-stl-3mf-v{version}.zip`）：\n"
        "包含 A/B/C/D1/D2/E/F 七款单色三件套 STL、AMS 分件参考与 D1/D2/E/F 多色 3MF 工程（附 SHA256 校验）。\n\n"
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
    if n_3mf != 9 or n_stl != 21 + 2 + 2 + 4 + 4:
        raise SystemExit(f"ZIP 内文件数量异常：3MF={n_3mf}, STL={n_stl}")

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sum_path = out_dir / f"{base_name}-SHA256SUMS.txt"
    sum_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8", newline="\n")

    notes_path = out_dir / "RELEASE_NOTES.md"
    notes_path.write_text(extract_release_notes(ver), encoding="utf-8", newline="\n")

    print(f"STL_3MF_PACK_OK {zip_path} ({zip_path.stat().st_size} bytes, {len(names)} 项: 单色 STL 21 + AMS STL 14 + 3MF {n_3mf})")
    print(f"SHA256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
