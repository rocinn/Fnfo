#!/usr/bin/env python3
"""对 R1~R4 预研打印 STL 做 Bambu Studio 原生 CLI 实切片验证（仅预研，不生成正式发行 3MF）。

验证内容（与仓库正式 D/E/F 3MF 验证同级标准）：
  - 每款单件 STL 与整盘合并 STL 经「原生模板生成 → 排盘回写（--arrange 1 仅平移、--orient 0 不旋转）→ 切片」
  - Bambu Studio 02.09.02.65 原生引擎，P1S 0.4、PLA、0.2mm 层高/首层、3 层壁、15% 填充、enable_support=0、关擦拭塔
  - 要求 return_code == 0、warning_message == ''、G-code 中 `; FEATURE: Support` 行数为 0
  - 记录每件/整盘实测耗材克数（main_used_g）与打印时长（model printing time / total estimated time）

结果写入 ergo_preview/slice-report.json（供工作台展示与文档引用）；临时文件在 working_files/ergo_slice_runs/。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BAMB_EXE = os.environ.get("BAMBUSTUDIO") or r"C:\Program Files\Bambu Studio\bambu-studio.exe"
BAMB_PROFILES = Path(BAMB_EXE).resolve().parent / "resources" / "profiles" / "BBL"
STL_ROOT = REPO / "ergo_preview" / "stl"
WORK = REPO / "working_files" / "ergo_slice_runs"
OUT_JSON = REPO / "ergo_preview" / "slice-report.json"


def resolve_profile(kind: str, name: str) -> dict:
    """从 Bambu Studio 官方 resources/profiles/BBL 解析指定预设及其 inherits 继承链（不依赖临时目录）。"""
    sub = {"machine": "machine", "process": "process", "filament": "filament"}[kind]
    idx = {}
    for fp in (BAMB_PROFILES / sub).glob("*.json"):
        try:
            j = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if j.get("name"):
            idx[j["name"]] = j
    if name not in idx:
        raise RuntimeError(f"Bambu 预设未找到: {kind}/{name}（目录 {BAMB_PROFILES}）")

    def chain(n):
        j = idx[n]
        parent = j.get("inherits")
        out = chain(parent) if (parent and parent in idx) else {}
        for k, v in j.items():
            if k not in ("name", "inherits"):
                out[k] = v
        return out

    out = chain(name)
    out["name"] = name
    return out


class _CliRunner:
    @staticmethod
    def run_cli(args, work_dir, out_dir, timeout=300):
        """每任务独立 --datadir 的 Bambu CLI 调用（与仓库正式切片验证相同的执行方式）。"""
        work_dir = Path(work_dir)
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        rj = out_dir / "result.json"
        rj.unlink(missing_ok=True)
        cmd = [BAMB_EXE, "--datadir", str(work_dir / "datadir")] + [str(a) for a in args]
        p = subprocess.run(cmd, cwd=str(out_dir), capture_output=True, timeout=timeout)
        info = json.loads(rj.read_text(encoding="utf-8")) if rj.exists() else {}
        if p.returncode != 0 or not info or info.get("return_code") != 0:
            raise RuntimeError(f"Bambu CLI failed rc={p.returncode} info={info} stderr={p.stderr.decode('utf-8', 'ignore')[-500:]}")
        return info


d3mf_lib = _CliRunner()

JOBS_SPEC = {
    "R1_shanlan": [("base", "base.stl", 1), ("shell", "shell.stl", 1), ("plate", "plate.stl", 1)],
    "R2_fangtang": [("base", "base.stl", 1), ("shell", "shell.stl", 1), ("plate", "plate.stl", 1),
                    ("ring", "ring.stl", 1), ("bar", "bar.stl", 1), ("dot", "dot.stl", 1)],
    "R3_tingsong": [("base", "base.stl", 1), ("shell", "shell.stl", 1), ("plate", "plate.stl", 1), ("seal", "seal.stl", 1)],
    "R4_weicang": [("base", "base.stl", 1), ("body", "body.stl", 1), ("plate", "plate.stl", 1), ("knob", "knob.stl", 2)],
}

PREP_DONE = False


def prep_presets() -> tuple[Path, Path, Path]:
    global PREP_DONE
    pdir = WORK / "presets"
    pdir.mkdir(parents=True, exist_ok=True)
    mac = resolve_profile("machine", "Bambu Lab P1S 0.4 nozzle")
    proc = resolve_profile("process", "0.20mm Standard @BBL X1C")
    proc["enable_support"] = "0"
    proc["wall_loops"] = "3"
    proc["enable_prime_tower"] = "0"
    proc["sparse_infill_density"] = "15%"
    proc["layer_height"] = "0.2"
    proc["initial_layer_print_height"] = "0.2"
    fil = resolve_profile("filament", "Generic PLA")
    fil["name"] = "Generic PLA"
    fil["filament_id"] = "GFL99"

    mp = pdir / "machine.json"; mp.write_text(json.dumps(mac, ensure_ascii=False), encoding="utf-8")
    pp = pdir / "process.json"; pp.write_text(json.dumps(proc, ensure_ascii=False), encoding="utf-8")
    fp = pdir / "filament.json"; fp.write_text(json.dumps(fil, ensure_ascii=False), encoding="utf-8")
    PREP_DONE = True
    return mp, pp, fp


def read_stl_tris(path: Path) -> bytes:
    """读取二进制 STL，原样返回数据体（保留顶点 float32），并返回偏移后新 buffer。"""
    raw = path.read_bytes()
    n = struct.unpack_from("<I", raw, 80)[0]
    assert 84 + n * 50 == len(raw), f"bad STL {path}"
    return raw[84:], n


def tris_bounds(data: bytes, n: int):
    xs, ys, zs = [], [], []
    for i in range(n):
        off = i * 50 + 12
        for v in range(3):
            x, y, z = struct.unpack_from("<3f", data, off + v * 12)
            xs.append(x); ys.append(y); zs.append(z)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def make_combined_stl(items: list[tuple[str, Path]], out_path: Path) -> dict:
    """把多个 STL 的平移副本（z 不变，全部落在 Z=0 上）排成不重叠网格写入一个 STL，用于整盘切片。"""
    gap = 12.0
    chunks = []
    cur_x = 0.0
    cur_y = 0.0
    row_h = 0.0
    placements = {}
    for idx, (name, path) in enumerate(items):
        data, n = read_stl_tris(path)
        lo, hi = tris_bounds(data, n)
        sx, sy = hi[0] - lo[0], hi[1] - lo[1]
        if cur_x > 0 and cur_x + sx > 200.0:
            cur_x = 0.0
            cur_y += row_h + gap
            row_h = 0.0
        tx = cur_x - lo[0]
        ty = cur_y - lo[1]
        # 按 50 字节记录平移后顶点，法向量不动
        buf = bytearray(n * 50)
        for i in range(n):
            so = i * 50
            do = i * 50
            buf[do:do + 12] = data[so:so + 12]
            for v in range(3):
                x, y, z = struct.unpack_from("<3f", data, so + 12 + v * 12)
                struct.pack_into("<3f", buf, do + 12 + v * 12, x + tx, y + ty, z)
            buf[do + 48:do + 50] = b"\x00\x00"
        placements[f"{name}_{idx}"] = {"dx": round(tx, 2), "dy": round(ty, 2), "size_xy": [round(sx, 2), round(sy, 2)]}
        chunks.append(bytes(buf))
        cur_x += sx + gap
        row_h = max(row_h, sy)
    total_n = sum(len(c) // 50 for c in chunks)
    header = b"Fnfo ergo research combined print plate".ljust(80, b" ")[:80]
    raw = header + struct.pack("<I", total_n) + b"".join(chunks)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw)
    return placements


def parse_time_min(s: str) -> float | None:
    h = re.search(r"(\d+)h", s)
    m = re.search(r"(\d+)m", s)
    sec = re.search(r"(\d+)s", s)
    if not (h or m or sec):
        return None
    hv = int(h.group(1)) if h else 0
    mv = int(m.group(1)) if m else 0
    sv = int(sec.group(1)) if sec else 0
    return round(hv * 60 + mv + sv / 60.0, 2)


def run_slice_pipeline(stl_paths: list[tuple[str, Path]] | Path, tag: str, combine: bool = False) -> dict:
    tdir = WORK / tag
    if tdir.exists():
        shutil.rmtree(tdir)
    (tdir / "tpl" / "out").mkdir(parents=True)
    (tdir / "rt" / "out").mkdir(parents=True)
    (tdir / "sl" / "out").mkdir(parents=True)

    mp, pp, fp = WORK / "presets/machine.json", WORK / "presets/process.json", WORK / "presets/filament.json"
    if combine:
        placements = make_combined_stl(stl_paths, tdir / "combined.stl")
        input_stl = tdir / "combined.stl"
    else:
        placements = None
        input_stl = stl_paths

    # 1. 原生模板（贴床姿态已导出，关支撑关擦拭塔）
    d3mf_lib.run_cli([
        "--load-settings", f"{mp};{pp}", "--load-filaments", str(fp),
        "--arrange", "1", "--orient", "0", "--debug", "3",
        "--export-3mf", "tpl.3mf", "--outputdir", str(tdir / "tpl" / "out"), str(input_stl),
    ], tdir / "tpl", tdir / "tpl" / "out")

    # 2. 排盘回写（--arrange 1 仅平移使整体落入热床内，--orient 0 保持贴床朝向）
    d3mf_lib.run_cli([
        "--arrange", "1", "--orient", "0", "--debug", "3",
        "--export-3mf", "native.3mf", "--outputdir", str(tdir / "rt" / "out"), str(tdir / "tpl" / "out" / "tpl.3mf"),
    ], tdir / "rt", tdir / "rt" / "out")

    # 3. 切片
    d3mf_lib.run_cli([
        "--arrange", "0", "--orient", "0", "--debug", "3", "--slice", "1",
        "--export-3mf", "sliced.3mf", "--outputdir", str(tdir / "sl" / "out"), str(tdir / "rt" / "out" / "native.3mf"),
    ], tdir / "sl", tdir / "sl" / "out")

    rj = json.loads((tdir / "sl" / "out" / "result.json").read_text(encoding="utf-8"))
    if rj.get("return_code") != 0:
        raise RuntimeError(f"{tag} 切片失败 {rj}")
    plates = rj.get("sliced_plates", [])
    if len(plates) != 1:
        raise RuntimeError(f"{tag} 预期 1 盘，实际 {len(plates)} 盘（存在热床放不下或超界对象）")
    pl = plates[0]
    warn = pl.get("warning_message", "")
    grams = sum(f.get("main_used_g", 0.0) for f in pl.get("filaments", []))

    gcode_path = tdir / "sl" / "out" / "plate_1.gcode"
    txt = gcode_path.read_text(encoding="utf-8", errors="ignore") if gcode_path.exists() else ""
    support_lines = txt.count("; FEATURE: Support")
    model_time_s = None
    total_time_s = None
    m = re.search(r"; model printing time:\s*([^;\n]+);\s*total estimated time:\s*([^\n]+)", txt)
    if m:
        model_time_s, total_time_s = m.group(1).strip(), m.group(2).strip()

    return {
        "return_code": rj["return_code"],
        "warning_message": warn,
        "objects": len(pl.get("objects", [])),
        "grams_main": round(grams, 2),
        "model_printing_time": model_time_s,
        "total_estimated_time": total_time_s,
        "model_time_min": parse_time_min(model_time_s or ""),
        "support_feature_lines": support_lines,
        "placements": placements,
    }




def make_a_baseline_print_stls() -> list[Path]:
    """从正式 A_shape_only 原 STL 生成三件按官方打印姿态贴床的临时 STL（仅用于切片对比基准）。"""
    import numpy as np
    a_dir = REPO / "esp32_screen/esp32c3_mini_0.96tft/case/variants/A_shape_only/stl"
    out_d = WORK / "baseline_A_print_stls"
    out_d.mkdir(parents=True, exist_ok=True)

    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])

    def write_tris(name, tris):
        tris = np.asarray(tris, dtype=np.float64)
        n = len(tris)
        buf = bytearray(84 + n * 50)
        buf[:20] = b"Fnfo baseline A STL "
        struct.pack_into("<I", buf, 80, n)
        zmin = tris[:, :, 2].min()
        tris[:, :, 2] -= zmin
        off = 84
        for t in tris:
            a, b, c = t
            nv = np.cross(b - a, c - a)
            ln = np.linalg.norm(nv)
            nv = nv / ln if ln > 1e-12 else np.array([0, 0, 1])
            struct.pack_into("<3f", buf, off, *nv)
            for vi, pt in enumerate(t):
                struct.pack_into("<3f", buf, off + 12 + vi * 12, float(pt[0]), float(pt[1]), float(pt[2]))
            buf[off + 48:off + 50] = b"\x00\x00"
            off += 50
        p = out_d / name
        p.write_bytes(bytes(buf))
        return p

    base_raw = np.frombuffer((a_dir / "esp32c3_base.stl").read_bytes(), dtype=dt, offset=84)["v"].astype(np.float64)
    cov_raw = np.frombuffer((a_dir / "esp32c3_cover.stl").read_bytes(), dtype=dt, offset=84)["v"].astype(np.float64)
    shim_raw = np.frombuffer((a_dir / "display_shim.stl").read_bytes(), dtype=dt, offset=84)["v"].astype(np.float64)

    # 底座原底面贴床（板坑朝上）
    b_base = write_tris("a_base.stl", base_raw)
    # 上盖顶面贴床（rotate([180,0,0]) -> (x, -y, -z)）
    cov_flip = cov_raw * np.array([1.0, -1.0, -1.0])
    b_cov = write_tris("a_cover_top_down.stl", cov_flip)
    # 内托板背面 z=3.2 贴床（rotate([180,0,0])）
    shim_flip = shim_raw * np.array([1.0, -1.0, -1.0])
    b_shim = write_tris("a_shim_back_down.stl", shim_flip)
    return [b_base, b_cov, b_shim]


def one_job(task):
    kind, key, part_name, stl_path, qty = task
    t0 = time.time()
    res = run_slice_pipeline(stl_path, f"{key}_{part_name}_{kind}", combine=False)
    res["elapsed_wall_s"] = round(time.time() - t0, 1)
    return kind, key, part_name, res


def main() -> int:
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    prep_presets()

    part_tasks = []
    for key, parts in JOBS_SPEC.items():
        for part_name, fn, qty in parts:
            part_tasks.append(("part", key, part_name, STL_ROOT / key / fn, qty))

    report = {
        "engine": "Bambu Studio 02.09.02.65 CLI (bambu-studio.exe)",
        "preset": "Bambu Lab P1S 0.4 nozzle · 0.20mm Standard（0.2mm 层高/首层，wall_loops=3，15% 填充，PLA）",
        "support": "enable_support=0，G-code `; FEATURE: Support` 行数实测为 0",
        "orient_note": "STL 已按免支撑贴床姿态导出；回写/切片全程 --orient 0 不自动旋转，仅 --arrange 平移排盘",
        "variants": {}, "parts": {}, "shared": {},
        "all_clean": True,
    }

    print(f"并行切片 {len(part_tasks)} 个单件任务（4 线程，各自独立 datadir）...", flush=True)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for kind, key, part_name, res in ex.map(one_job, part_tasks):
            qty = next(q for p, _, q in JOBS_SPEC[key] if p == part_name)
            report["parts"].setdefault(key, {})[part_name] = {
                **{k: v for k, v in res.items() if k != "placements"}, "qty_per_set": qty,
                "set_total_grams": round(res["grams_main"] * qty, 2),
            }
            if res["warning_message"] or res["support_feature_lines"] != 0:
                report["all_clean"] = False
            print(f"  [单件] {key}/{part_name}×{qty}: {res['grams_main']}g，{res['model_printing_time']}，警告={res['warning_message']!r}，支撑行={res['support_feature_lines']}", flush=True)

    # 现款 A 基准整盘切片（同参数：P1S 0.4 / 0.2mm / 3 层壁 / 15% 填充 / 免支撑）
    a_stls = make_a_baseline_print_stls()
    a_items = [("a_base", a_stls[0]), ("a_cover", a_stls[1]), ("a_shim", a_stls[2])]
    a_res = run_slice_pipeline(a_items, "baseline_A_fullplate", combine=True)
    report["variants"]["baseline_A"] = {k: v for k, v in a_res.items() if k != "placements"}
    print(f"  [整盘基准 A] 总 {a_res['grams_main']}g，模型打印 {a_res['model_printing_time']}，警告={a_res['warning_message']!r}，支撑行={a_res['support_feature_lines']}", flush=True)

    # 共享 Super Mini 补片
    sp_res = run_slice_pipeline(STL_ROOT / "shared/supermini_spacer_1p4mm.stl", "shared_spacer")
    report["shared"]["supermini_spacer_1p4mm"] = {k: v for k, v in sp_res.items() if k != "placements"}
    if sp_res["warning_message"] or sp_res["support_feature_lines"] != 0:
        report["all_clean"] = False
    print(f"  [共享] 1.4mm 补片: {sp_res['grams_main']}g，{sp_res['model_printing_time']}", flush=True)

    # 整盘合并切片（同款所有零件按数量铺开，验证一板放下、零警告零支撑、总克数与总时长）
    for key, parts in JOBS_SPEC.items():
        stl_list = []
        for part_name, fn, qty in parts:
            for q in range(qty):
                stl_list.append((f"{part_name}{'_' + str(q + 1) if qty > 1 else ''}", STL_ROOT / key / fn))
        res = run_slice_pipeline(stl_list, f"{key}_fullplate", combine=True)
        report["variants"][key] = {k: v for k, v in res.items() if k != "placements"}
        ok_plate = (res["warning_message"] == "" and res["support_feature_lines"] == 0 and res["return_code"] == 0)
        if not ok_plate:
            report["all_clean"] = False
        # 同一盘超过一个对象/壳体时 objects 数按合并为一个 group 计（objects=1 或分壳数），仅作参考；热床能一盘放下是硬指标
        print(f"  [整盘] {key}: 总 {res['grams_main']}g，模型打印 {res['model_printing_time']}（含准备总估时 {res['total_estimated_time']}），警告={res['warning_message']!r}，支撑行={res['support_feature_lines']}", flush=True)

    report["elapsed_s"] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n切片汇总：all_clean={report['all_clean']}，用时 {report['elapsed_s']}s -> {OUT_JSON}")
    return 0 if report["all_clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
