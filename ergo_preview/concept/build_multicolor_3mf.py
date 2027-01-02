#!/usr/bin/env python3
"""为人体工学斜屏预研 R1 / R2 / R3 生成「已分好色」的 Bambu Studio 原生 3MF 工程（仅预研，不动正式 A–F）。

每款输出两种 3MF 项目工程（未预切片，双击打开选「加载项目配置」后可直接切片打印）：
  1. *_plates_*.3mf       按色分盘版（推荐）：同色零件合并一盘，每盘单色 -> 切片实测 0 换料、0 冲刷废料；
  2. *_single_plate_*.3mf 同盘多色版：全部零件同盘、各自绑好耗材槽 -> 一盘打完，AMS 自动换料（含冲刷与擦拭塔）。

保证与验证：
  - 由本机 Bambu Studio 02.09.02.65 CLI 原生生成模板、原生 roundtrip 导出最终未切片 3MF；
  - 每个最终交付 .3mf 再由 CLI 独立完整切片验证：return_code=0、warning_message=''、支撑路径 0 行；
  - 分盘版额外断言：每盘 G-code `; filament: N` 恰为目标耗材槽号 N、换刀指令次数为 0；
  - 同盘版额外断言：G-code `filament_colour` 头与预设槽色顺序一致，各目标槽均参与模型挤出；
  - 输出 SHA-256、逐盘克数/时长/换料次数报告到 multicolor_3mf_report.json，并导出每盘真实渲染预览缩略图。

用法：
    python ergo_preview/concept/build_multicolor_3mf.py
环境变量 BAMBUSTUDIO 可指定 bambu-studio.exe 路径。
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import websockets

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

from slice_check_ergo import resolve_profile, parse_time_min  # noqa: E402

BAMB = os.environ.get("BAMBUSTUDIO") or r"C:\Program Files\Bambu Studio\bambu-studio.exe"
STL_ROOT = REPO / "ergo_preview" / "stl"
OUT_DIR = REPO / "ergo_preview" / "3mf"
PREVIEW_DIR = OUT_DIR / "previews"
WORK_ROOT = REPO / "working_files" / "ergo_3mf_build"

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PNS = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
PLATE_STRIDE = 307.2  # Bambu 3MF 全局多盘画布步距：每行 2 盘，列 +X 307.2、行 -Y 307.2（CLI arrange 4 盘实测）


# ---------- 三款默认主图配色槽位定义（与 model-data.js / 工作台默认配色一致） ----------

SCHEMES_3MF = {
    "R1_shanlan": {
        "scheme_name": "米家暖白",
        "en_slug": "mijia",
        "title_cn": "R1 山岚 · 米家暖白",
        "part_labels": {"shell": "斜壳 shell", "base": "底座 base", "plate": "内托板/黑面板 plate"},
        # (槽号, 色名, HEX, 包含的零件 stem)
        "slots": [
            (1, "暖白 PLA", "#F2F0EA", ["shell"]),
            (2, "米砂白 PLA", "#E4E1D8", ["base"]),
            (3, "深黑 PLA", "#181A1F", ["plate"]),
        ],
        "part_slot": {"shell": 1, "base": 2, "plate": 3},
        "plate_groups": [
            ("P1 暖白斜壳 (槽1)", ["shell"], 1),
            ("P2 米砂底座 (槽2)", ["base"], 2),
            ("P3 深黑内托板 (槽3)", ["plate"], 3),
        ],
    },
    "R2_fangtang": {
        "scheme_name": "硬糖橄榄",
        "en_slug": "olive",
        "title_cn": "R2 方糖 · 硬糖橄榄",
        "part_labels": {
            "shell": "斜壳 shell", "base": "底座 base", "plate": "内托板 plate",
            "ring": "框圈 ring", "bar": "横条 bar", "dot": "圆点 dot",
        },
        "slots": [
            (1, "复古米白 PLA", "#EFECE2", ["shell"]),
            (2, "橄榄绿 PLA", "#6E7B5B", ["base", "ring", "bar"]),
            (3, "朱红 PLA", "#CF2E20", ["dot"]),
            (4, "炭黑 PLA", "#23262B", ["plate"]),
        ],
        "part_slot": {"shell": 1, "base": 2, "ring": 2, "bar": 2, "dot": 3, "plate": 4},
        "plate_groups": [
            ("P1 米白斜壳 (槽1)", ["shell"], 1),
            ("P2 橄榄底座+框圈+横条 (槽2)", ["base", "ring", "bar"], 2),
            ("P3 朱红圆点 (槽3)", ["dot"], 3),
            ("P4 炭黑内托板 (槽4)", ["plate"], 4),
        ],
    },
    "R3_tingsong": {
        "scheme_name": "宣纸白瓷",
        "en_slug": "xuanzhi",
        "title_cn": "R3 听松 · 宣纸白瓷",
        "part_labels": {"shell": "相框斜壳 shell", "base": "托盘底座 base", "plate": "内托板 plate", "seal": "朱砂方印 seal"},
        "slots": [
            (1, "宣纸白 PLA", "#F4F1E9", ["shell"]),
            (2, "浅砂 PLA", "#E9E5DA", ["base"]),
            (3, "朱砂红 PLA", "#C22B1F", ["seal"]),
            (4, "炭黑 PLA", "#222428", ["plate"]),
        ],
        "part_slot": {"shell": 1, "base": 2, "seal": 3, "plate": 4},
        "plate_groups": [
            ("P1 宣纸白相框 (槽1)", ["shell"], 1),
            ("P2 浅砂底座 (槽2)", ["base"], 2),
            ("P3 朱砂方印 (槽3)", ["seal"], 3),
            ("P4 炭黑内托板 (槽4)", ["plate"], 4),
        ],
    },
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_zip_map(p: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(p) as z:
        return {n: z.read(n) for n in z.namelist()}


def save_zip_map(d: dict[str, bytes], out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for k, v in d.items():
            z.writestr(k, v)


def set_meta(parent, key, val):
    for m in parent.findall("metadata"):
        if m.get("key") == key:
            m.set("value", str(val))
            return
    ET.SubElement(parent, "metadata", {"key": key, "value": str(val)})


def get_meta(parent, key, default=None):
    for m in parent.findall("metadata"):
        if m.get("key") == key:
            return m.get("value")
    return default


def mat44(vals) -> np.ndarray:
    vals = [float(x) for x in vals]
    if len(vals) == 12:
        m = np.eye(4)
        for r in range(3):
            for c in range(3):
                m[r, c] = vals[r * 3 + c]
            m[r, 3] = vals[9 + r]
        return m
    assert len(vals) == 16
    return np.array(vals, dtype=np.float64).reshape(4, 4)


def get_object_local_bb(files, oid, part_mats):
    m3 = ET.fromstring(files["3D/3dmodel.model"])
    ns = {"m": NS}
    target = next(o for o in m3.findall("m:resources/m:object", ns) if o.get("id") == oid)
    lo_all = np.array([1e9, 1e9, 1e9])
    hi_all = np.array([-1e9, -1e9, -1e9])
    mesh = target.find("m:mesh", ns)
    if mesh is not None:
        M = part_mats[next(iter(part_mats.keys()))]
        vs = np.array([(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in mesh.findall("m:vertices/m:vertex", ns)])
        P = (vs @ M[:3, :3].T) + M[:3, 3]
        return P.min(axis=0), P.max(axis=0)
    for comp in target.findall("m:components/m:component", ns):
        pth = comp.get(f"{{{PNS}}}path").lstrip("/")
        cid = comp.get("objectid")
        M_c = mat44(comp.get("transform", "1 0 0 0 1 0 0 0 1 0 0 0").split())
        sub = ET.fromstring(files[pth])
        so = next(o for o in sub.findall("m:resources/m:object", ns) if o.get("id") == cid)
        mesh = so.find("m:mesh", ns)
        vs = np.array([(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in mesh.findall("m:vertices/m:vertex", ns)])
        P = (vs @ M_c[:3, :3].T) + M_c[:3, 3]
        lo_all = np.minimum(lo_all, P.min(axis=0))
        hi_all = np.maximum(hi_all, P.max(axis=0))
    return lo_all, hi_all


def run_cli_raw(args: list[str], cwd: Path, timeout=600):
    p = subprocess.run(args, cwd=str(cwd), capture_output=True, timeout=timeout)
    rj = cwd / "result.json"
    info = json.loads(rj.read_text(encoding="utf-8")) if rj.exists() else {}
    info["_process_rc"] = p.returncode
    return info


def cli_roundtrip(inp: Path, out_name: str, tag: str):
    td = WORK_ROOT / tag
    if td.exists():
        shutil.rmtree(td)
    out_dir = td / "out"
    out_dir.mkdir(parents=True)
    cmd = [str(BAMB), "--datadir", str(td / "datadir"), "--arrange", "0", "--orient", "0", "--debug", "3",
           "--export-3mf", out_name, "--outputdir", str(out_dir), str(inp.resolve())]
    info = run_cli_raw(cmd, out_dir)
    assert info.get("return_code") == 0 and (out_dir / out_name).exists(), f"CLI roundtrip 失败 {tag}: {info}"
    return out_dir / out_name


def cli_slice(inp: Path, plate_spec: str, tag: str):
    td = WORK_ROOT / tag
    if td.exists():
        shutil.rmtree(td)
    out_dir = td / "out"
    out_dir.mkdir(parents=True)
    cmd = [str(BAMB), "--datadir", str(td / "datadir"), "--arrange", "0", "--orient", "0", "--debug", "3",
           "--slice", str(plate_spec), "--export-3mf", "sliced.3mf", "--outputdir", str(out_dir), str(inp.resolve())]
    info = run_cli_raw(cmd, out_dir)
    assert info.get("return_code") == 0, f"CLI slice 失败 {tag}: rc={info.get('return_code')} err={info.get('error_string')}"
    return info, out_dir


def build_template(key: str, spec: dict, td: Path) -> Path:
    td.mkdir(parents=True, exist_ok=True)
    mp, pp, fps = _prep_profiles_for_template(spec, td)
    stls = [str((STL_ROOT / key / fn).resolve()) for fn in _stl_names_for(spec)]
    out_dir = td / "tpl_out"
    out_dir.mkdir(exist_ok=True)
    cmd = [str(BAMB), "--datadir", str(td / "datadir"), "--load-settings", f"{mp};{pp}",
           "--load-filaments", ";".join(str(p) for p in fps),
           "--arrange", "1", "--orient", "0", "--debug", "3",
           "--export-3mf", "tpl.3mf", "--outputdir", str(out_dir)] + stls
    info = run_cli_raw(cmd, out_dir)
    assert info.get("return_code") == 0 and (out_dir / "tpl.3mf").exists(), f"模板生成失败 {key}: {info}"
    return out_dir / "tpl.3mf"


def _stl_names_for(spec: dict) -> list[str]:
    stems = []
    for _, _, _, sts in spec["slots"]:
        for s in sts:
            if s not in stems:
                stems.append(s)
    return [f"{s}.stl" for s in stems]


def _prep_profiles_for_template(spec: dict, td: Path):
    mac = resolve_profile("machine", "Bambu Lab P1S 0.4 nozzle")
    proc = resolve_profile("process", "0.20mm Standard @BBL X1C")
    proc["enable_support"] = "0"
    proc["wall_loops"] = "3"
    proc["enable_prime_tower"] = "1"
    proc["sparse_infill_density"] = "15%"
    proc["layer_height"] = "0.2"
    proc["initial_layer_print_height"] = "0.2"
    proc["prime_tower_width"] = "35"
    mp = td / "machine.json"
    pp = td / "process.json"
    mp.write_text(json.dumps(mac, ensure_ascii=False), encoding="utf-8")
    pp.write_text(json.dumps(proc, ensure_ascii=False), encoding="utf-8")

    fps = []
    for slot, col_name, hx, _ in spec["slots"]:
        fil = resolve_profile("filament", "Generic PLA")
        fil["filament_colour"] = [hx]
        fil["name"] = f"Generic PLA-{slot}"
        fil["filament_id"] = "GFL99"
        fp = td / f"filament_slot_{slot}.json"
        fp.write_text(json.dumps(fil, ensure_ascii=False), encoding="utf-8")
        fps.append(fp)
    return mp, pp, fps


def build_input_from_tpl(tpl_3mf: Path, spec: dict, plates_mode: bool) -> Path:
    """从模板生成绑定好 extruder、分好盘、位置紧凑居中的中间 3MF（供 CLI roundtrip）。"""
    files = load_zip_map(tpl_3mf)
    ms_root = ET.fromstring(files["Metadata/model_settings.config"])
    m3_txt = files["3D/3dmodel.model"].decode("utf-8")

    part_slot = spec["part_slot"]
    plabels = spec["part_labels"]
    stem_to_oid, stem_to_bb = {}, {}

    for ob in ms_root.findall("object"):
        oid = ob.get("id")
        nm = get_meta(ob, "name")
        stem = Path(nm).stem
        assert stem in part_slot, f"{spec['scheme_name']} 模板多了未知零件 {nm}"
        slot = part_slot[stem]
        set_meta(ob, "extruder", slot)
        set_meta(ob, "name", plabels[stem])
        part_mats = {}
        for part in ob.findall("part"):
            set_meta(part, "extruder", slot)
            mstr = get_meta(part, "matrix", "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1")
            part_mats[part.get("id")] = mat44(mstr.split())
        lo, hi = get_object_local_bb(files, oid, part_mats)
        stem_to_oid[stem] = oid
        stem_to_bb[stem] = (lo, hi)

    # 移除旧 plate，重建 plates 列表
    for pl in ms_root.findall("plate"):
        ms_root.remove(pl)
    ms_tmp_str = ET.tostring(ms_root, encoding="unicode")
    ms_tmp = ET.fromstring(ms_tmp_str)

    # 组装 plates_spec: (名字, [stems], 该盘主槽号)
    if plates_mode:
        groups = [(nm, sts, slot) for (nm, sts, slot) in spec["plate_groups"]]
        max_model_x = 232.0
        wipe_xy = (212.0, 212.0)  # 单色盘不生成擦塔；即使后续手动加色启用擦塔，也只放在角落
    else:
        all_stems = []
        for _, _, _, sts in spec["slots"]:
            for s in sts:
                if s not in all_stems:
                    all_stems.append(s)
        groups = [(f"{spec['title_cn']} 同盘分色", all_stems, None)]
        max_model_x = 192.0  # 避开右上角擦拭塔 (212..247, 212..247)
        wipe_xy = (212.0, 212.0)

    plate_blocks = []
    build_transforms = {}

    for pidx, (pl_name, stems, main_slot) in enumerate(groups, 1):
        row_i, col_i = (pidx - 1) // 2, (pidx - 1) % 2
        p_ox = col_i * PLATE_STRIDE
        p_oy = -row_i * PLATE_STRIDE

        # 第一遍货架排（局部床坐标 0..256）
        placements = []
        cx_cur, cy_cur, row_h = 24.0, 24.0, 0.0
        for stem in stems:
            lo, hi = stem_to_bb[stem]
            sx, sy = float(hi[0] - lo[0]), float(hi[1] - lo[1])
            if cx_cur > 24.0 and cx_cur + sx > max_model_x:
                cx_cur = 24.0
                cy_cur += row_h + 12.0
                row_h = 0.0
            placements.append([stem, cx_cur + sx / 2, cy_cur + sy / 2, sx, sy])
            cx_cur += sx + 12.0
            row_h = max(row_h, sy)
        # 整体居中到目标区中心
        min_x = min(p[1] - p[3] / 2 for p in placements)
        max_x = max(p[1] + p[3] / 2 for p in placements)
        min_y = min(p[2] - p[4] / 2 for p in placements)
        max_y = max(p[2] + p[4] / 2 for p in placements)
        target_cx = (20.0 + max_model_x) / 2 if not plates_mode else 128.0
        target_cy = 128.0
        dx = target_cx - (min_x + max_x) / 2
        dy = target_cy - (min_y + max_y) / 2

        for p in placements:
            p[1] += dx
            p[2] += dy
        # 越界检查（不含全局盘偏移 p_ox/p_oy）
        assert all(p[1] - p[3] / 2 >= 10.0 and p[1] + p[3] / 2 <= 246.0 for p in placements), f"{pl_name} X 超界"
        assert all(p[2] - p[4] / 2 >= 10.0 and p[2] + p[4] / 2 <= 246.0 for p in placements), f"{pl_name} Y 超界"
        if not plates_mode:
            # 同盘多色：任何对象包围盒（含 3mm brim 余量）不得进入擦拭塔区域 (208..250, 208..250)
            for p in placements:
                bx0, bx1 = p[1] - p[3] / 2 - 3, p[1] + p[3] / 2 + 3
                by0, by1 = p[2] - p[4] / 2 - 3, p[2] + p[4] / 2 + 3
                overlap = not (bx1 < 208 or bx0 > 250 or by1 < 208 or by0 > 250)
                assert not overlap, f"同盘排布与擦拭塔冲突: {p[0]}"

        lines = ["  <plate>"]
        fmaps = str(main_slot if main_slot is not None else 1)
        metas = [
            ("plater_id", str(pidx)), ("plater_name", pl_name), ("locked", "false"),
            ("filament_map_mode", "Auto For Flush"),
            ("thumbnail_file", f"Metadata/plate_{pidx}.png"),
            ("thumbnail_no_light_file", f"Metadata/plate_no_light_{pidx}.png"),
            ("top_file", f"Metadata/top_{pidx}.png"),
            ("pick_file", f"Metadata/pick_{pidx}.png"),
        ]
        for k, v in metas:
            lines.append(f'    <metadata key="{k}" value="{v}"/>')

        for i, p in enumerate(placements):
            stem, cx, cy, _, _ = p
            lo, hi = stem_to_bb[stem]
            oid = stem_to_oid[stem]
            tx = cx - float((lo[0] + hi[0]) / 2) + p_ox
            ty = cy - float((lo[1] + hi[1]) / 2) + p_oy
            tz = -float(lo[2])
            build_transforms[oid] = f"1 0 0 0 1 0 0 0 1 {tx:.5f} {ty:.5f} {tz:.5f}"
            lines += [
                "    <model_instance>",
                f'      <metadata key="object_id" value="{oid}"/>',
                '      <metadata key="instance_id" value="0"/>',
                f'      <metadata key="identify_id" value="{500 + pidx * 50 + i}"/>',
                "    </model_instance>",
            ]
        lines.append("  </plate>")
        plate_blocks.append("\n".join(lines))

    # 序列化 objects 段并拼 plate 块
    ms_txt = ET.tostring(ms_tmp, encoding="unicode")
    plates_xml = "\n".join(plate_blocks)
    if "<assemble>" in ms_txt:
        ms_txt = re.sub(r"(\s*)<assemble>", "\n" + plates_xml + r"\1<assemble>", ms_txt, count=1)
    else:
        ms_txt = ms_txt.replace("</config>", plates_xml + "\n</config>", 1)
    files["Metadata/model_settings.config"] = ('<?xml version="1.0" encoding="UTF-8"?>\n' + ms_txt).encode("utf-8")

    # 3dmodel.model 正则原位替换 transform（保留所有 xmlns 声明）
    for oid, tr in build_transforms.items():
        pat = re.compile(r'(<item\s+[^>]*objectid="' + re.escape(oid) + r'"[^>]*\btransform=")[^"]*(")')
        m3_txt, n = pat.subn(lambda m: m.group(1) + tr + m.group(2), m3_txt, count=1)
        assert n == 1, f"transform 替换失败 oid={oid}"
    title = f"{spec['title_cn']} {'Color-Grouped Plates' if plates_mode else 'Single Plate Multicolor'}"
    m3_txt, nt = re.subn(r'(<metadata name="Title">)[^<]*(</metadata>)', lambda m: m.group(1) + title + m.group(2), m3_txt, count=1)
    assert nt == 1
    m3_txt, nd = re.subn(r'(<metadata name="Designer">)[^<]*(</metadata>)', lambda m: m.group(1) + "rocinn" + m.group(2), m3_txt, count=1)
    assert nd == 1
    files["3D/3dmodel.model"] = m3_txt.encode("utf-8")

    ps = json.loads(files["Metadata/project_settings.config"].decode("utf-8"))
    n_slots = len(spec["slots"])
    ps["filament_colour"] = [s[2] for s in spec["slots"]]
    ps["filament_type"] = ["PLA"] * n_slots
    ps["filament_settings_id"] = ["Generic PLA"] * n_slots
    ps["filament_ids"] = ["GFL99"] * n_slots
    ps["wipe_tower_x"] = [str(wipe_xy[0])]
    ps["wipe_tower_y"] = [str(wipe_xy[1])]
    ps["enable_prime_tower"] = "1" if not plates_mode else "0"
    # 分盘版每盘单色，关闭擦拭塔更直观（Bambu 对单色本就不生成；关闭后预览盘视图更干净）；同盘版开启标准擦塔
    ps["enable_support"] = "0"
    files["Metadata/project_settings.config"] = json.dumps(ps, ensure_ascii=False, indent=4).encode("utf-8")

    tmp_out = WORK_ROOT / f"intermediate_{'plates' if plates_mode else 'single'}_{spec['en_slug']}.3mf"
    tmp_out.parent.mkdir(parents=True, exist_ok=True)
    save_zip_map(files, tmp_out)
    return tmp_out


def verify_project_3mf(project_3mf: Path, spec: dict, plates_mode: bool, tag: str):
    """独立完整切片验证最终交付的 3MF 文件，返回报告 dict 与每盘缩略图 PIL Image 列表。"""
    plate_spec = "0" if plates_mode else "1"
    info, out_dir = cli_slice(project_3mf, plate_spec, tag)
    s_plates = info.get("sliced_plates", [])
    expected_n = len(spec["plate_groups"]) if plates_mode else 1
    assert len(s_plates) == expected_n, f"{tag} 预期 {expected_n} 盘，实际 {len(s_plates)} 盘"

    # 交付 3MF 内的 object extruder 与颜色核对
    files = load_zip_map(project_3mf)
    ms = ET.fromstring(files["Metadata/model_settings.config"])
    ps = json.loads(files["Metadata/project_settings.config"].decode("utf-8"))
    exp_cols = [s[2] for s in spec["slots"]]
    assert ps["filament_colour"] == exp_cols, f"{tag} 项目内 filament_colour 不符 {ps['filament_colour']}"

    # stem 通过 metadata name（我们写的 label 含英文 stem）映射回预期槽号
    exp_by_stem = spec["part_slot"]
    verified_objs = []
    for ob in ms.findall("object"):
        label = get_meta(ob, "name")
        ext = int(get_meta(ob, "extruder"))
        matched = [st for st, sl in exp_by_stem.items() if label.endswith(" " + st)]
        assert len(matched) == 1, f"{tag} 对象名无法匹配零件: {label}"
        st = matched[0]
        assert ext == exp_by_stem[st], f"{tag} 对象 {label} extruder={ext} 应为 {exp_by_stem[st]}"
        for part in ob.findall("part"):
            pv = get_meta(part, "extruder", str(ext))
            assert int(pv) == ext
        verified_objs.append({"label": label, "part_stem": st, "extruder_slot": ext})

    # plate -> 该盘模型实例数与期望主槽
    plate_objs_count = []
    for pl in ms.findall("plate"):
        plate_objs_count.append(len(pl.findall("model_instance")))

    with zipfile.ZipFile(out_dir / "sliced.3mf") as z:
        thumbs = []
        for i in range(1, expected_n + 1):
            tn = f"Metadata/plate_{i}.png"
            assert tn in z.namelist(), f"缺少盘缩略图 {tn}"
            import io
            thumbs.append(Image.open(io.BytesIO(z.read(tn))).convert("RGBA"))

    plates_report = []
    for i, pl in enumerate(s_plates, 1):
        assert pl.get("warning_message", "") == "", f"{tag} 第 {i} 盘警告: {pl.get('warning_message')}"
        gf = out_dir / f"plate_{i}.gcode"
        assert gf.exists(), f"缺少 G-code: {gf}"
        txt = gf.read_text(encoding="utf-8", errors="ignore")
        support_lines = txt.count("; FEATURE: Support")
        assert support_lines == 0, f"{tag} 第 {i} 盘存在支撑行 {support_lines}"
        fc_m = re.search(r"^;\s*filament_colour\s*=\s*(.+)$", txt, flags=re.M)
        fc_header = fc_m.group(1).strip() if fc_m else ""
        assert fc_header == ";".join(exp_cols), f"{tag} 第 {i} 盘 G-code filament_colour 不符: {fc_header}"

        m_tm = re.search(r"; model printing time:\s*([^;\n]+);\s*total estimated time:\s*([^\n]+)", txt)
        model_t = m_tm.group(1).strip() if m_tm else ""
        total_t = m_tm.group(2).strip() if m_tm else ""
        fchange = pl.get("filament_change_times", 0)
        fils = pl.get("filaments", [])

        entry = {
            "plate_index": i,
            "objects_in_plate": plate_objs_count[i - 1] if i - 1 < len(plate_objs_count) else None,
            "warning_message": pl.get("warning_message", ""),
            "support_feature_lines": support_lines,
            "filament_change_times": fchange,
            "model_printing_time": model_t,
            "total_estimated_time": total_t,
            "model_time_min": parse_time_min(model_t),
            "total_time_min": parse_time_min(total_t),
            "filaments_usage": [
                {"slot_id": f.get("id"), "main_used_g": round(f.get("main_used_g", 0.0), 2),
                 "total_used_g": round(f.get("total_used_g", 0.0), 2)}
                for f in fils
            ],
            "total_model_grams": round(sum(f.get("main_used_g", 0.0) for f in fils), 2),
            "total_incl_flush_grams": round(sum(f.get("total_used_g", 0.0) for f in fils), 2),
        }

        if plates_mode:
            slot_n = spec["plate_groups"][i - 1][2]
            # G-code 头部 `; filament: N`（1 基）必须与目标槽号一致；`plate_i.json` first_extruder 为 N-1
            f_directive = re.findall(r"^;\s*filament:\s*(.+)$", txt, flags=re.M)
            assert f_directive and f_directive[0].strip() == str(slot_n), (
                f"{tag} 第 {i} 盘 G-code '; filament:' 指令 {f_directive[:2]} 应为槽 {slot_n}"
            )
            with zipfile.ZipFile(out_dir / "sliced.3mf") as z:
                pj = json.loads(z.read(f"Metadata/plate_{i}.json").decode("utf-8"))
            assert pj.get("first_extruder") == slot_n - 1, f"{tag} 第 {i} 盘 first_extruder={pj.get('first_extruder')} 应为 {slot_n - 1}"
            # 单色盘：0 换料、无 M620 换刀、只用 1 种料且总耗料=模型耗料（0 冲刷）
            m620s = [x for x in re.findall(r"^M620\s+S(\d+)A", txt, flags=re.M) if int(x) != 255]
            assert len(m620s) == 0 and fchange == 0, f"{tag} 分盘第 {i} 盘出现了换料 {len(m620s)}/{fchange}"
            assert len(fils) == 1, f"{tag} 分盘第 {i} 盘耗材种类数={len(fils)} 应为 1"
            flush_g = round(entry["total_incl_flush_grams"] - entry["total_model_grams"], 2)
            assert abs(flush_g) < 0.01, f"{tag} 分盘第 {i} 盘出现冲刷料 {flush_g}g"
            entry["expected_filament_slot"] = slot_n
            entry["expected_filament_color"] = exp_cols[slot_n - 1]
            entry["flush_waste_g"] = flush_g
        else:
            m620_slots = sorted({int(x) for x in re.findall(r"^M620\s+S(\d+)A", txt, flags=re.M) if int(x) < 255})
            target_zero_based = {s - 1 for s in range(1, len(exp_cols) + 1)}
            assert target_zero_based.issubset(set(m620_slots)), f"{tag} 同盘多色未覆盖全部目标槽: {m620_slots} vs {target_zero_based}"
            entry["m620_slots_used_zero_based"] = m620_slots
            flush_g = round(entry["total_incl_flush_grams"] - entry["total_model_grams"], 2)
            entry["flush_and_tower_waste_g"] = flush_g

        plates_report.append(entry)

    return {
        "file": project_3mf.name,
        "mode": "color_grouped_plates" if plates_mode else "single_plate_multicolor",
        "mode_cn": "按色分盘版（每盘单色）" if plates_mode else "同盘多色版",
        "size_bytes": project_3mf.stat().st_size,
        "sha256": sha256(project_3mf),
        "all_clean": True,
        "plate_count": expected_n,
        "slots": [
            {"slot": s, "color_name": cn, "hex": hx, "parts": pts}
            for (s, cn, hx, pts) in spec["slots"]
        ],
        "objects_binding_verified": verified_objs,
        "plates_result": plates_report,
        "summary": _summarize(plates_report, plates_mode),
    }, thumbs


def _summarize(plates_report, plates_mode):
    tot_model = round(sum(p["total_model_grams"] for p in plates_report), 2)
    tot_all = round(sum(p["total_incl_flush_grams"] for p in plates_report), 2)
    tot_changes = sum(p["filament_change_times"] for p in plates_report)
    tot_model_min = round(sum(p["model_time_min"] or 0 for p in plates_report), 2)
    tot_time_min = round(sum(p["total_time_min"] or 0 for p in plates_report), 2)
    return {
        "total_model_grams": tot_model,
        "total_incl_flush_grams": tot_all,
        "total_flush_waste_g": round(tot_all - tot_model, 2),
        "total_filament_changes": tot_changes,
        "sum_model_printing_min": tot_model_min,
        "sum_total_estimated_min": tot_time_min,
    }


# ---------- 预览拼板与说明文档 ----------

class MiniCDP:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 1
        self.pending = {}

    async def _loop(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            if "id" in msg:
                fut = self.pending.pop(msg["id"], None)
                if fut and not fut.done():
                    fut.set_result(msg)

    async def start(self):
        self.task = asyncio.create_task(self._loop())

    async def send(self, method, params=None, timeout=60):
        mid = self.next_id
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout)
        if "error" in res:
            raise RuntimeError(f"CDP {method}: {res['error']}")
        return res.get("result", {})

    async def eval(self, expr, await_promise=False, timeout=90):
        r = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": await_promise}, timeout)
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS exception: {r['exceptionDetails']}")
        return r.get("result", {}).get("value")

    async def wait_js(self, expr, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if await self.eval(expr):
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.15)
        raise TimeoutError(expr)


def _free_port():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def _render_all_slot_thumbnails(all_results: dict) -> dict:
    """用 Three.js 工作台按各槽真实 HEX 渲染彩色缩略图（分盘版逐盘只显示该盘零件，避免 Bambu 模板缓存缩略图未刷新）。"""
    chrome = os.environ.get("CHROME") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    tmp = Path(tempfile.mkdtemp(prefix="mc_thumb_"))
    cdp_port = _free_port()
    ch = subprocess.Popen([
        chrome, "--headless=new", f"--remote-debugging-port={cdp_port}",
        f"--user-data-dir={tmp / 'p'}", "--no-first-run", "--no-default-browser-check",
        "--disable-dev-shm-usage", "--no-sandbox", "--disable-gpu-sandbox", "--enable-webgl",
        "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
        "--window-size=1400,1100", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    out = {}
    try:
        targets = None
        end = time.time() + 25
        while time.time() < end:
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json", timeout=2).read())
                if targets:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        t = next(x for x in targets if x.get("type") == "page")
        ws = await websockets.connect(t["webSocketDebuggerUrl"], max_size=256 * 1024 * 1024)
        cdp = MiniCDP(ws)
        await cdp.start()
        await cdp.send("Page.enable")
        await cdp.send("Runtime.enable")
        await cdp.send("Page.navigate", {"url": "http://127.0.0.1:7205/"})
        await cdp.wait_js("window.ErgoReady === true || !!window.ErgoLoadError", 90)
        err = await cdp.eval("window.ErgoLoadError || null")
        assert not err, f"工作台加载失败: {err}"

        for key, spec in SCHEMES_3MF.items():
            out[key] = {"plates": [], "single": None, "plates_hi": [], "single_hi": None}
            # 分盘版每盘单色：把 customColors 所有角色设为该盘槽色，onlyParts 限定只显示该盘零件
            for (pl_name, stems, slot_n) in spec["plate_groups"]:
                hx = spec["slots"][slot_n - 1][2]
                cc = {k: hx for k in ("base", "shell", "plate", "ring", "bar", "dot", "seal")}
                opts = {"variant": key, "onlyParts": stems, "view": "iso", "schemeIdx": 0,
                        "customColors": cc, "width": 640, "height": 640, "transparentBg": False,
                        "bg": {"bg": "#EFECE5", "desk": "#E4E0D6"}, "anno": False}
                du = await cdp.eval(f"window.ErgoAPI.setScene({json.dumps(opts)}).then(() => window.ErgoAPI.toDataURL())", True)
                im = Image.open(io.BytesIO(base64.b64decode(du.split(",", 1)[1]))).convert("RGB")
                out[key]["plates"].append(im)
                opts_hi = {**opts, "width": 900, "height": 900}
                du_hi = await cdp.eval(f"window.ErgoAPI.setScene({json.dumps(opts_hi)}).then(() => window.ErgoAPI.toDataURL())", True)
                out[key]["plates_hi"].append(Image.open(io.BytesIO(base64.b64decode(du_hi.split(",", 1)[1]))).convert("RGB"))

            # 同盘版封面缩略图：按完整默认配色在打印床上排开渲染（最能代表全套分色）
            opts_s = {"variant": key, "printBed": key, "view": "iso", "schemeIdx": 0,
                      "width": 640, "height": 640, "transparentBg": False, "anno": False}
            du_s = await cdp.eval(f"window.ErgoAPI.setScene({json.dumps(opts_s)}).then(() => window.ErgoAPI.toDataURL())", True)
            out[key]["single"] = Image.open(io.BytesIO(base64.b64decode(du_s.split(",", 1)[1]))).convert("RGB")
            opts_shi = {**opts_s, "width": 900, "height": 900}
            du_shi = await cdp.eval(f"window.ErgoAPI.setScene({json.dumps(opts_shi)}).then(() => window.ErgoAPI.toDataURL())", True)
            out[key]["single_hi"] = Image.open(io.BytesIO(base64.b64decode(du_shi.split(",", 1)[1]))).convert("RGB")
    finally:
        if ws:
            await ws.close()
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(ch.pid)], capture_output=True, timeout=10)
        except Exception:
            ch.kill()
    return out


def inject_colored_thumbnails(project_3mf: Path, plate_ims: list[Image.Image]) -> None:
    """把彩色渲染缩略图写回 3MF 的 Metadata/plate_i.png 与 plate_i_small.png（不动几何与配置字节）。"""
    files = load_zip_map(project_3mf)
    ct = files.get("[Content_Types].xml", b"").decode("utf-8", "ignore")
    assert 'Extension="png"' in ct, "[Content_Types].xml 未声明 png 扩展"
    for i, im in enumerate(plate_ims, 1):
        b512 = io.BytesIO()
        im.resize((512, 512), Image.LANCZOS).save(b512, format="PNG", optimize=True)
        b128 = io.BytesIO()
        im.resize((128, 128), Image.LANCZOS).save(b128, format="PNG", optimize=True)
        files[f"Metadata/plate_{i}.png"] = b512.getvalue()
        files[f"Metadata/plate_{i}_small.png"] = b128.getvalue()
    save_zip_map(files, project_3mf)


def make_preview_boards(all_results: dict, thumb_map: dict):
    F_REG = r"C:\Windows\Fonts\msyh.ttc"
    F_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
    font_cache = {}

    def F(sz, b=False):
        k = (sz, b)
        if k not in font_cache:
            font_cache[k] = ImageFont.truetype(F_BOLD if b else F_REG, sz)
        return font_cache[k]

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    W = 2400
    # 每款一张大图 + 一张汇总小图：这里直接做一张 3 行总览大图 + 每款单图
    summary_paths = []
    for key, spec in SCHEMES_3MF.items():
        rp_entry = all_results[key]["plates"]["report"]
        rs_entry = all_results[key]["single"]["report"]
        tp = thumb_map[key]["plates_hi"]
        ts = thumb_map[key]["single_hi"]

        H = 1180
        cv = Image.new("RGBA", (W, H), (246, 245, 240, 255))
        d = ImageDraw.Draw(cv)
        d.rectangle([0, 0, W, 10], fill=(200, 90, 59))
        d.text((44, 28), f"{spec['title_cn']} · 已分好色 3MF 排盘预览（按交付槽色真实渲染）", font=F(36, True), fill=(34, 37, 42))
        d.text((44, 84), f"左侧：按色分盘版（{rp_entry['plate_count']} 盘，每盘单色，0 换料 0 冲刷）    右侧：同盘多色版（1 盘多色，AMS 自动换料）    仅预研未实物试打",
               font=F(21), fill=(108, 111, 120))

        # 槽位色卡条
        bx = 44
        for s in rp_entry["slots"]:
            hexs = s["hex"]
            d.rounded_rectangle([bx, 128, bx + 44, 172], radius=8, fill=hexs, outline=(160, 156, 148), width=1)
            lbl = f"槽{s['slot']} {s['color_name']} {hexs}（{'、'.join(s['parts'])}）"
            d.text((bx + 54, 138), lbl, font=F(20, True), fill=(34, 37, 42))
            bx += 54 + int(d.textlength(lbl, font=F(20, True))) + 40

        # 左半区分盘卡片
        n_p = len(tp)
        left_w = 1500
        gap = 16
        cw = (left_w - 60 - gap * (n_p - 1)) // n_p
        for i, im in enumerate(tp):
            x0 = 40 + i * (cw + gap)
            y0, y1 = 196, 1120
            d.rounded_rectangle([x0, y0, x0 + cw, y1], radius=18, fill=(255, 255, 255), outline=(229, 226, 217), width=2)
            pr = rp_entry["plates_result"][i]
            slot_n = pr["expected_filament_slot"]
            d.text((x0 + 16, y0 + 16), f"盘 {i + 1} · 槽 {slot_n}（{pr['expected_filament_color']}）", font=F(22, True), fill=(34, 37, 42))
            imc = im.convert("RGB")
            bw, bh = cw - 28, 560
            scale = min(bw / imc.width, bh / imc.height)
            nw, nh = int(imc.width * scale), int(imc.height * scale)
            imr = imc.resize((nw, nh), Image.LANCZOS)
            cv.paste(imr, (x0 + (cw - nw) // 2, y0 + 56 + (bh - nh) // 2))
            yy = y0 + 630
            d.text((x0 + 18, yy), f"零件：{'、'.join(spec['slots'][slot_n - 1][3])}", font=F(19, True), fill=(200, 90, 59))
            lines = [
                f"纯模型用料：{pr['total_model_grams']} g",
                f"冲刷/擦塔废料：{pr['flush_waste_g']} g",
                f"换料次数：{pr['filament_change_times']} 次",
                f"模型时长：{pr['model_printing_time']}",
                f"含准备总估时：{pr['total_estimated_time']}",
                "Bambu 实切：0 警告 · 0 支撑",
            ]
            for ln in lines:
                yy += 40
                d.text((x0 + 18, yy), ln, font=F(20), fill=(60, 63, 70))

        # 右半区同盘版
        x0 = 1560
        y0, y1 = 196, 1120
        d.rounded_rectangle([x0, y0, W - 40, y1], radius=18, fill=(255, 255, 255), outline=(229, 226, 217), width=2)
        d.text((x0 + 24, y0 + 16), f"同盘多色版 · 1 盘共 {len(rs_entry['slots'])} 槽", font=F(24, True), fill=(34, 37, 42))
        ts_c = ts.convert("RGB")
        bw = W - 40 - x0 - 40
        scale = min(bw / ts_c.width, 520 / ts_c.height)
        nw, nh = int(ts_c.width * scale), int(ts_c.height * scale)
        cv.paste(ts_c.resize((nw, nh), Image.LANCZOS), (x0 + (W - 40 - x0 - nw) // 2, y0 + 56))

        s1 = rs_entry["plates_result"][0]
        ss = rs_entry["summary"]
        yy = y0 + 596
        fit_lines = [
            f"模型净用料：{ss['total_model_grams']} g",
            f"含冲刷/擦塔总耗料：{ss['total_incl_flush_grams']} g",
            f"（其中冲刷/塔多耗约 {ss['total_flush_waste_g']} g）",
            f"AMS 换料次数：{s1['filament_change_times']} 次",
            f"模型时长：{s1['model_printing_time']}",
            f"含准备/换料总估时：{s1['total_estimated_time']}",
            "Bambu 实切：0 警告 · 0 支撑",
        ]
        for ln in fit_lines:
            d.text((x0 + 26, yy), ln, font=F(21, "冲" in ln or "换料" in ln), fill=(200, 90, 59) if ("冲刷" in ln or "换料" in ln or "多耗" in ln) else (45, 48, 55))
            yy += 44

        out_p = PREVIEW_DIR / f"{key}_{spec['en_slug']}_3mf_preview.png"
        cv.convert("RGB").save(out_p)
        summary_paths.append(out_p)
    return summary_paths


def write_readme(all_results: dict):
    lines = [
        "# Fnfo 人体工学斜屏预研 · 分好色 AMS 3MF（R1 山岚 / R2 方糖 / R3 听松）",
        "",
        "> **仅预研 · 未实物试打**：本目录 3MF 是按评审配色给预研方案配好的多色切片工程，**未改动正式 A–F 外壳目录、`STL_VERSION`、CI 或官网**；不占用正式型号。",
        "> 生成引擎：Bambu Studio **02.09.02.65 原生 CLI** 生成模板并 roundtrip 导出原生项目 3MF；**每份交付的 `.3mf` 都重新用 CLI 完整切片验证通过**（`return_code=0`、`warning_message=\"\"`、G-code 支撑路径 **0 行**）。",
        "",
        "## 1. 两种文件怎么选（重要）",
        "",
        "每款都有 2 份 `.3mf`，几何与现有 `stl/` 完全相同（含 **18.4×22.8 Super Mini 紧配板坑**（22.6 板身直装稍卡紧、免补片，板坑位置不动）、**与上盖接缝等大平齐、四角完全重合的一体化底板（0 外挑）**、后壁 **10.8×4.8 R1.5** 圆角小孔（适配实测 8.8×2.9 插头，板坑不动、后壁走廊 1.8mm）、底座与斜壳内部粗体 `型号 + rocinn` 内刻），区别只在**零件怎么排盘**：",
        "",
        "| 版本 | 文件后缀特征 | 适合谁 | 优点 | 代价 / 说明 |",
        "| --- | --- | --- | --- | --- |",
        "| **按色分盘版（推荐）** | `*_plates_*.3mf` | 想要省料省时、嵌件平打边缘锐利 | **每盘只有一种颜色** -> 实测 **0 次换料、0g 冲刷废料**；平片嵌件平打嵌入盲槽后边缘最干净 | 一个文件内含 3~4 个盘，逐盘切片发送打印（或点「打印全部」排队）；AMS 会按各盘颜色选料/提示换料 |",
        "| **同盘多色版** | `*_single_plate_*.3mf` | 想一次把整套零件全摆一盘打完 | 只需管一盘，AMS 自动换料完成所有颜色 | 独立小零件与外壳同盘逐层穿插换色，**换料几十次、冲刷废料多、总时长明显变长**（见下方实测） |",
        "",
        "**为什么推荐按色分盘版**：我们的 `plate`（内托板/黑面板）、`ring/bar/dot`（框圈/横条/圆点）、`seal`（方印）在结构上就是**独立贴床打印的零件**（打印完嵌入/插装）。把它们按颜色分到不同盘，每盘单色连续打印，不需要每 0.2mm 就换一卷料，也不用打擦拭塔。",
        "",
        "## 2. 六份文件与槽位颜色对照（按工作台默认主图配色）",
        "",
    ]
    for key, spec in SCHEMES_3MF.items():
        rp = all_results[key]["plates"]["report"]
        rs = all_results[key]["single"]["report"]
        sname = spec["scheme_name"]
        nslot = len(spec["slots"])
        fn_p = rp["file"]
        fn_s = rs["file"]
        lines.append(f"### {spec['title_cn']}（{nslot} 个耗材槽）")
        lines.append("")
        lines.append("| 文件 | 模式 | 说明 |")
        lines.append("| --- | --- | --- |")
        lines.append(f"| [`{fn_p}`]({fn_p}) | **按色分盘版（推荐）** | 共 {rp['plate_count']} 盘，每盘单色 |")
        lines.append(f"| [`{fn_s}`]({fn_s}) | 同盘多色版 | 共 1 盘，{nslot} 色同盘多色 |")
        lines.append("")
        lines.append("槽位分配（Bambu Studio 耗材面板里槽 1~N 的颜色与零件绑定已写好）：")
        lines.append("")
        lines.append("| 耗材槽 | 颜色名 | 预设色值 HEX | 绑定的零件（均已导出免支撑贴床 STL） |")
        lines.append("| --- | --- | --- | --- |")
        for s in rp["slots"]:
            lines.append(f"| 槽 {s['slot']} | {s['color_name']} | `{s['hex']}` | `{'`、`'.join(s['parts'])}.stl` |")
        lines.append("")
        lines.append("按色分盘版各盘实测切片数据：")
        lines.append("")
        lines.append("| 盘 | 对应槽（颜色） | 零件数 | 模型用料 g | 冲刷废料 g | 换料次数 | 模型打印时长 | 含准备总估时 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for pr in rp["plates_result"]:
            lines.append(f"| 盘 {pr['plate_index']} | 槽 {pr['expected_filament_slot']}（`{pr['expected_filament_color']}`） | {pr['objects_in_plate']} | {pr['total_model_grams']} | {pr['flush_waste_g']} | {pr['filament_change_times']} | {pr['model_printing_time']} | {pr['total_estimated_time']} |")
        s0 = rs["plates_result"][0]
        ss = rs["summary"]
        lines.append("")
        lines.append(f"- 同盘多色版实测：换料 **{s0['filament_change_times']} 次**，模型净用料 **{ss['total_model_grams']}g**，含冲刷/擦拭塔总耗料 **{ss['total_incl_flush_grams']}g**（多耗 **{ss['total_flush_waste_g']}g**），模型时长 **{s0['model_printing_time']}**，含准备与换料总估时 **{s0['total_estimated_time']}**。")
        lines.append(f"- 排盘预览图：[`previews/{key}_{spec['en_slug']}_3mf_preview.png`](previews/{key}_{spec['en_slug']}_3mf_preview.png)")
        lines.append("")

    lines += [
        "## 3. 打开与打印步骤（Bambu Studio）",
        "",
        "1. 在 Bambu Studio 中用 **「文件 → 打开项目 / Open Project」** 双击打开 `.3mf`；若弹出提示请选择 **「加载项目配置 / 使用 3MF 中的配置」**（不要选“仅导入模型几何”，否则分件颜色绑定会丢）。",
        "2. 默认机型与工艺已配好：**Bambu Lab P1S 0.4 喷嘴 + PLA（Generic PLA）+ 0.2mm 层高与首层 + 3 层壁 + 15% 填充 + 关闭支撑**。同盘多色版已开标准擦拭塔（右上角安全位置），按色分盘版每盘单色无需擦塔。",
        "   - 如果你的机器不是 P1S（如 X1C / A1 / P2S），在左上角切换打印机预设即可；已绑好的零件耗材槽不会改变。",
        "   - 保持贴床姿态：**不要点“自动朝向/翻转折面”**，也不要把不同盘里的平片嵌件叠到斜壳上打印（嵌件按设计是平打后嵌入盲槽的）。",
        "3. **AMS 槽位映射**：工程默认槽 1~N 依次对应你 AMS 的槽 1~N；如果你的颜色装在别的槽，切片前在 Bambu Studio 右上角「耗材映射 / Filament Mapping」里把预览色对应到你实际的 AMS 槽即可（分盘版尤其省心——每盘只用一个槽，映射关系一眼就能核对）。没有 AMS 的朋友也可以**逐盘打印手动换料**（分盘版本来就是一盘一色，手动换料零压力；同盘版则不建议无 AMS 手动打，换料太频繁）。",
        "4. **换配色**：只改颜色不改模型——直接在耗材面板改槽 1~N 的颜色或换对应的 PLA 预设即可；想换 R2 的「4239C 暖麦 / 天青奶白」等配色，按下面色表换槽色值即可：",
        "",
        "### 其他预设配色速查色值（直接改槽色即可）",
        "",
        "- **R1 燕麦奶杏**：槽1 壳 `#EFE5D7`、槽2 底座 `#D8CAB6`、槽3 内托板 `#25201C`；**玄青暗夜**：`#2E3A48` / `#232B36` / `#14181E`；**全白素瓷**：壳与内托板都用 `#F3F1EB`（可把槽3零件改绑槽1，只打两盘）、底座 `#E6E3DB`。",
        "- **R2 4239C 暖麦**：槽1 壳 `#E7DDC5`、槽2 底座 `#D6C9AC`、框圈 `#C9B690`（框圈/横条若与底座分色可在对象上单独改槽）、红点 `#E07A2F`、内托板 `#2B2620`；**天青奶白**：壳 `#F2EFE7`、框圈/底座 `#8FB2BE`、红点 `#DE4B3E`、内托板 `#1F2930`。",
        "- **R3 宋瓷天青**：相框 `#A4C0BA`、底座 `#EFECE3`、方印 `#C22B1F`、内托板 `#22302E`；**原木暖沙**：相框 `#DCC5A4`、底座 `#5B483B`、方印 `#B0281D`、内托板 `#2C251F`。",
        "",
        "## 4. 验证摘要与诚实边界",
        "",
        "- 全部 6 份交付 `.3mf` 经 Bambu CLI 独立切片验证：`return_code=0`、`warning_message=\"\"`、G-code `; FEATURE: Support` 行数为 **0**。",
        "- 分盘版额外核验：每盘 G-code `; filament: N` 指令、`plate_i.json` 的 `first_extruder=N-1` 均指向目标槽号；换刀指令为 0、`total_used_g == main_used_g`（零冲刷）。",
        "- 同盘多色版额外核验：G-code 头 `filament_colour` 与槽色顺序一致，所有目标槽都出现在 `M620` 换料指令中。",
        "- 完整机器可读数据（含 SHA-256 哈希、逐槽克数、时长）见 [`multicolor_3mf_report.json`](multicolor_3mf_report.json)；重新生成运行 `python ergo_preview/concept/build_multicolor_3mf.py`。",
        "- **未实物试打**：数字切片通过不等于实物装配手感已验证。首打建议先单独切片其中一盘（如内托板或斜壳）确认公差，再整套多盘开打；PLA 与 PETG 不要跨盘混用温度特性。",
        "- 内刻：底座内顶面与斜壳内后壁内侧面均已粗体刻入 `R1/R2/R3  rocinn`（刻深 0.6mm），外观面保持无字。",
    ]
    (OUT_DIR / "README_分色3MF说明.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    WORK_ROOT.mkdir(parents=True, exist_ok=True)

    print("预渲染三款各槽彩色缩略图（Three.js 工作台真实槽色）...", flush=True)
    pre_thumbs = asyncio.run(_render_all_slot_thumbnails(SCHEMES_3MF))

    all_results = {}
    thumb_map = {}
    for key, spec in SCHEMES_3MF.items():
        print(f"\n== 构建 {spec['title_cn']} ({key}) ==", flush=True)
        tpl = build_template(key, spec, WORK_ROOT / f"{key}_template")
        all_results[key] = {}
        thumb_map[key] = {}

        for mode_key, is_plates, suffix in [("plates", True, f"_plates_{len(spec['slots'])}slot"),
                                            ("single", False, f"_single_plate_{len(spec['slots'])}slot")]:
            fn = f"{key}_{spec['en_slug']}{suffix}.3mf"
            dst = OUT_DIR / fn
            inter = build_input_from_tpl(tpl, spec, is_plates)
            # Bambu CLI 原生 roundtrip 导出干净的未切片项目 3MF（临时名再复制为正式交付名）
            tmp_rt = cli_roundtrip(inter, "native.3mf", f"{key}_{mode_key}_roundtrip")
            shutil.copy2(tmp_rt, dst)
            # 注入按真实槽色渲染的缩略图，避免 CLI 复用模板缓存缩略图
            ims_512 = pre_thumbs[key]["plates"] if is_plates else [pre_thumbs[key]["single"]]
            inject_colored_thumbnails(dst, ims_512)
            rep, _unused = verify_project_3mf(dst, spec, is_plates, f"{key}_{mode_key}_verify")
            rep["file"] = dst.name
            all_results[key][mode_key] = {"report": rep}
            thumb_map[key] = pre_thumbs[key]
            s = rep["summary"]
            print(f"  [{mode_key}] {dst.name}: 盘数={rep['plate_count']} 换料={s['total_filament_changes']} 模型料={s['total_model_grams']}g 含冲刷总料={s['total_incl_flush_grams']}g 总估时(min)={s['sum_total_estimated_min']} -> all_clean=True", flush=True)

    # 报告里去掉内部 key 结构，输出干净的列表与按款字典
    clean_report = {
        "engine": "Bambu Studio 02.09.02.65 CLI (native template + roundtrip project export + full slice verification)",
        "preset": "Bambu Lab P1S 0.4 nozzle · 0.20mm Standard (wall_loops=3, 15% infill, enable_support=0, PLA)",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "scope": "预研分色 3MF（未改动正式 A–F、STL_VERSION 或 CI）",
        "all_clean": True,
        "schemes": {
            key: {
                "title_cn": SCHEMES_3MF[key]["title_cn"],
                "scheme_name": SCHEMES_3MF[key]["scheme_name"],
                "plates": all_results[key]["plates"]["report"],
                "single_plate": all_results[key]["single"]["report"],
            }
            for key in SCHEMES_3MF
        },
    }
    (OUT_DIR / "multicolor_3mf_report.json").write_text(json.dumps(clean_report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_readme(all_results)
    boards = make_preview_boards(all_results, thumb_map)
    print("\n预览拼板输出：", [str(b) for b in boards])
    print(f"全部完成，用时 {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
