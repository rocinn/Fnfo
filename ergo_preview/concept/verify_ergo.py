#!/usr/bin/env python3
"""Fnfo 人体工学斜屏外壳预研（R1~R4）几何、装配、运动行程与人体工学自检。

依赖：numpy + manifold3d（网格精确布尔/流形库）。
  - 若本机全局已装 manifold3d 直接 import；否则尝试仓库工作区 `working_files/pydeps`；
    都没有时给出安装命令并退出（不静默改全局环境）。

检查项：
  0. 阳性对照（立方体体积、相交体积、Manifold 流形断言）
  1. 打印 STL 流形闭合（每条边被 2 个三角形精确引用）、单连通体、0 重复顶点退化面、Z_min=0 贴床
  2. print STL 经 design_spec.print_mats 变换后与装配态 world STL 包围盒一致（证明预览摆放=实物）
  3. 屏幕安装区与 A 原版 display_shim.stl 在功能包围盒内正/反布尔差集体积均为 0（1:1 同源证明）
  4. 装配态所有零件两两精确布尔交集体积 < 0.05 mm³
  5. 视光通道 / 屏幕 PCB 背区 / 排针+杜邦弯线区 / ESP32 PCB / 排针座 / USB-C 插头包络零干涉
  6. R1~R3 外壳（及 R2 框圈/圆点）沿导槽方向滑入全行程抽样零碰撞；R4 18°~38° 每 2° 全件扫掠零碰撞
  7. 螺丝柱壁厚 BVH 射线实测（外周最小实体韧带 ≥0.8mm，轴心为空孔）
  8. 有效显示区 23.6×12.6 网格射线测试：正视 100% 无遮挡、±20° 斜视角无遮挡，报告最大零遮挡视角
  9. 重心、估算质量与防倾倒角（与现款 A 对比）、坐姿 430mm 眼高视线入射角对比表

结果写入 working_files/ergo_check/verify_report.json；全部通过退出码 0。
"""
from __future__ import annotations

import json
import math
import os
import struct
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
try:
    import manifold3d as m3d
except ImportError:
    _pydeps = REPO / "working_files" / "pydeps"
    if _pydeps.exists():
        sys.path.append(str(_pydeps))
    try:
        import manifold3d as m3d
    except ImportError:
        print("未找到 manifold3d。请执行：python -m pip install --target working_files/pydeps manifold3d -i https://pypi.tuna.tsinghua.edu.cn/simple")
        sys.exit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from design_spec import (  # noqa: E402
    WIN_CY, PLATE_T, build_variants_spec, cosd, sind,
    mat_place_panel, mat_T, mat_Rx, hinge_rot_matrix,
)

STL_ROOT = REPO / "ergo_preview" / "stl"
WORLD_ROOT = REPO / "working_files" / "ergo_check" / "world_stl"
OUT_REPORT = REPO / "working_files" / "ergo_check" / "verify_report.json"

A_DIR = REPO / "esp32_screen/esp32c3_mini_0.96tft/case/variants/A_shape_only/stl"
A_SHIM_STL = A_DIR / "display_shim.stl"
A_BASE_STL = A_DIR / "esp32c3_base.stl"
A_COVER_STL = A_DIR / "esp32c3_cover.stl"

STL_DTYPE = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])


def load_tris(path: Path) -> np.ndarray:
    raw = Path(path).read_bytes()
    if len(raw) < 84:
        return np.zeros((0, 3, 3), dtype=np.float64)
    n = struct.unpack("<I", raw[80:84])[0]
    if n == 0:
        return np.zeros((0, 3, 3), dtype=np.float64)
    return np.frombuffer(raw, dtype=STL_DTYPE, count=n, offset=84)["v"].astype(np.float64)


def tris_to_manifold(tris: np.ndarray) -> m3d.Manifold:
    u, inv = np.unique(np.ascontiguousarray(tris.reshape(-1, 3), dtype=np.float32), axis=0, return_inverse=True)
    verts = np.ascontiguousarray(u, dtype=np.float32)
    tverts = np.ascontiguousarray(inv.reshape(-1, 3), dtype=np.uint32)
    return m3d.Manifold(m3d.Mesh(verts, tverts))


def load_m(path: Path) -> tuple[m3d.Manifold, np.ndarray]:
    tris = load_tris(path)
    return tris_to_manifold(tris), tris


def box_m(size, origin=(0, 0, 0), mat: np.ndarray | None = None) -> m3d.Manifold:
    b = m3d.Manifold.cube([float(size[0]), float(size[1]), float(size[2])], False)
    M = mat_T(*origin) if mat is None else (np.asarray(mat) @ mat_T(*origin))
    return b.transform(np.asarray(M[:3, :], dtype=np.float64))


def bbox_of_m(m: m3d.Manifold):
    if m.is_empty() or m.num_tri() == 0:
        return None
    b = m.bounding_box()
    return np.array([[b[0], b[1], b[2]], [b[3], b[4], b[5]]], dtype=np.float64)


def bbox_overlap(b1, b2, eps=1e-4) -> bool:
    if b1 is None or b2 is None:
        return False
    return bool(np.all(np.minimum(b1[1], b2[1]) - np.maximum(b1[0], b2[0]) > eps))


def np_topology(tris: np.ndarray) -> dict:
    """独立 numpy 精确 float32 顶点配对：每条无向边恰好出现 2 次、无重复顶点退化面、单连通体。"""
    u, inv = np.unique(np.ascontiguousarray(tris.reshape(-1, 3), dtype=np.float32), axis=0, return_inverse=True)
    tidx = inv.reshape(-1, 3)
    deg = (tidx[:, 0] == tidx[:, 1]) | (tidx[:, 1] == tidx[:, 2]) | (tidx[:, 2] == tidx[:, 0])
    t2 = tidx[~deg]
    e = np.concatenate([
        np.sort(np.stack([t2[:, 0], t2[:, 1]], 1), 1),
        np.sort(np.stack([t2[:, 1], t2[:, 2]], 1), 1),
        np.sort(np.stack([t2[:, 2], t2[:, 0]], 1), 1),
    ], axis=0)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    bad_edges = int(np.sum(cnt != 2))

    parent = np.arange(len(u), dtype=np.int64)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = int(parent[x])
        return x

    for row in t2:
        for k in (1, 2):
            ra, rb = find(int(row[0])), find(int(row[k]))
            if ra != rb:
                parent[ra] = rb
    used = set(np.unique(t2).tolist())
    comps = len({find(i) for i in used}) if used else 0
    return {"triangles": int(len(tris)), "bad_edges": bad_edges, "degenerate": int(deg.sum()),
            "components": comps, "manifold": bad_edges == 0 and comps == 1 and int(deg.sum()) == 0}


def ray_hits_np(tris: np.ndarray, origin: np.ndarray, d: np.ndarray) -> int:
    if len(tris) == 0:
        return 0
    v0 = tris[:, 0]
    e1 = tris[:, 1] - v0
    e2 = tris[:, 2] - v0
    pv = np.cross(d, e2)
    det = np.einsum("ij,ij->i", e1, pv)
    m = np.abs(det) > 1e-10
    if not np.any(m):
        return 0
    v0, e1, e2, pv, det = v0[m], e1[m], e2[m], pv[m], det[m]
    inv = 1.0 / det
    tv = origin - v0
    u = np.einsum("ij,ij->i", tv, pv) * inv
    qv = np.cross(tv, e1)
    v = (d * qv).sum(1) * inv
    t = (e2 * qv).sum(1) * inv
    hit = (t > 1e-5) & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7)
    ts = np.sort(t[hit])
    if len(ts) == 0:
        return 0
    return int(1 + np.sum(np.diff(ts) > 1e-4))


def inter_vol(a: m3d.Manifold, b: m3d.Manifold) -> float:
    ba, bb = bbox_of_m(a), bbox_of_m(b)
    if not bbox_overlap(ba, bb):
        return 0.0
    c = a ^ b
    if c.is_empty() or c.num_tri() == 0:
        return 0.0
    return abs(float(c.volume()))


def fmt(v, nd=2):
    return round(float(v), nd)


def main() -> int:
    t0 = time.time()
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    specs = build_variants_spec()
    report = {"pass": True, "failures": [], "variants": {}, "shared": {}, "baseline_A": {}}
    check_count = [0]

    def check(cond: bool, label: str):
        check_count[0] += 1
        if not cond:
            report["pass"] = False
            report["failures"].append(label)
            print(f"  ✗ FAIL: {label}", flush=True)

    # 0. 阳性对照
    c1 = m3d.Manifold.cube([10, 10, 10], True)
    c2 = m3d.Manifold.cube([10, 10, 10], True).translate([5, 0, 0])
    check(abs(c1.volume() - 1000) < 1e-6 and abs((c1 ^ c2).volume() - 500) < 1e-6, "manifold3d 阳性对照失败")
    print("== 阳性对照通过（box=1000，交集体积=500） ==", flush=True)

    # 共享补片
    sp_m, sp_t = load_m(STL_ROOT / "shared/supermini_spacer_1p4mm.stl")
    sp_topo = np_topology(sp_t)
    sp_z = bbox_of_m(sp_m)
    check(sp_topo["manifold"] and abs(sp_z[0][2]) < 0.01 and abs(sp_z[1][2] - 1.4) < 0.01, "Super Mini 补片流形或厚度异常")
    report["shared"]["supermini_spacer"] = {**sp_topo, "z_range": [fmt(sp_z[0][2]), fmt(sp_z[1][2])]}

    a_shim_m = load_m(A_SHIM_STL)[0]
    a_base_m = load_m(A_BASE_STL)[0]
    a_cov_m = load_m(A_COVER_STL)[0]

    for key, sp in specs.items():
        print(f"\n== {sp['code']} {sp['name']} ({key}) ==", flush=True)
        vres = {"checks": {}, "metrics": {}, "topology": {}}
        report["variants"][key] = vres

        print_meshes, print_tris = {}, {}
        for pk, fn in sp["part_files"].items():
            m, tris = load_m(STL_ROOT / sp["dirName"] / fn)
            topo = np_topology(tris)
            bm = bbox_of_m(m)
            m_stat = str(m.status())
            print_meshes[pk], print_tris[pk] = m, tris
            vres["topology"][pk] = {**topo, "manifold3d_status": m_stat, "volume_mm3": fmt(m.volume(), 1),
                                    "bbox_size_mm": [fmt(x) for x in (bm[1] - bm[0])]}
            check(topo["manifold"] and m_stat == "No error", f"{key} 打印件 {pk} 流形检查未过 {topo} {m_stat}")
            check(abs(bm[0][2]) < 0.02, f"{key} 打印件 {pk} 底面未贴床 z_min={bm[0][2]}")

        # world 网格与 print_mats 一致性 + 两两干涉
        wm, wt = {}, {}
        for wk, wfn in sp["world_files"].items():
            wm[wk], wt[wk] = load_m(WORLD_ROOT / key / wfn)

        for pk, mat in sp["print_mats"].items():
            pm = print_meshes[pk].transform(np.asarray(mat)[:3, :].tolist())
            pb, wb = bbox_of_m(pm), bbox_of_m(wm[pk])
            diff = float(np.max(np.abs(pb - wb)))
            vres["checks"][f"bbox_match_{pk}"] = fmt(diff, 4)
            check(diff < 0.03, f"{key} {pk} print_mats 与 world 包围盒不符 diff={diff:.4f}")

        wks = list(wm.keys())
        max_pair = 0.0
        pair_vols = {}
        for i in range(len(wks)):
            for j in range(i + 1, len(wks)):
                v = inter_vol(wm[wks[i]], wm[wks[j]])
                pair_vols[f"{wks[i]}∩{wks[j]}"] = fmt(v, 5)
                max_pair = max(max_pair, v)
        vres["checks"]["max_pairwise_intersection_mm3"] = fmt(max_pair, 5)
        vres["checks"]["pairwise_details_mm3"] = pair_vols
        check(max_pair < 0.05, f"{key} 装配零件存在相交 max={max_pair:.4f} mm³ ({pair_vols})")

        # A 同源屏幕区差集
        reg_box = box_m((32.4, 25.0, 4.5), (5.8, 9.8, -0.5))
        a_box = a_shim_m ^ reg_box
        p_loc_m = load_m(WORLD_ROOT / key / "plate_local.stl")[0]
        p_box = p_loc_m ^ reg_box
        d_an = abs(float((a_box - p_box).volume()))
        d_na = abs(float((p_box - a_box).volume()))
        a_reg_vol = float(a_box.volume())
        vres["checks"]["screen_interface_vs_A"] = {"a_minus_new_mm3": fmt(d_an, 6), "new_minus_a_mm3": fmt(d_na, 6),
                                                   "ref_region_vol_mm3": fmt(a_reg_vol, 2)}
        check(a_reg_vol > 100 and d_an < 1e-3 and d_na < 1e-3, f"{key} 屏幕区与 A 不同源 d1={d_an} d2={d_na}")

        # 硬件与光学包络干涉
        alpha, y_wc, z_wc = sp["alpha"], sp["y_wc"], sp["z_wc"]
        pfz, pcy = sp["pfz"], sp["pcb_cy"]
        y_rear_outer = sp["Y_rear_base"]
        pp = mat_place_panel(alpha, y_wc, z_wc)
        kos = {
            "win_tunnel": box_m((32.45 - 7.55, 13.6, 3.2), (7.55, WIN_CY - 6.8, 0.05), pp),
            "screen_pcb_back": box_m((30.8, 23.4, 2.2), (6.6, WIN_CY - 11.3, 3.35), pp),
            "header_bend": box_m((19.6, 6.5, 10.5), (12.2, WIN_CY + 7.2, 3.35), pp),
            "pcb_board": box_m((18.0, 24.0, 1.55), (-9.0, pcy - 12.0, pfz + 0.05)),
            "pcb_headers": box_m((17.6, 23.0, 8.85), (-8.8, pcy - 11.5, pfz + 1.65)),
            "typec_plug": box_m((8.4, (pcy - 11.4) - (y_rear_outer - 3.0), 2.8), (-4.2, y_rear_outer - 3.0, pfz + 1.8)),
        }
        shell_like = ["base", "body" if key == "R4_weicang" else "shell"]
        ko_report = {}
        for kn, km in kos.items():
            targets = wks if kn == "win_tunnel" else list(dict.fromkeys(shell_like + [k for k in wks if k.startswith("knob")]))
            max_v = 0.0
            worst = ""
            for tk in targets:
                v = inter_vol(km, wm[tk])
                if v > max_v:
                    max_v, worst = v, tk
                if v >= 0.05:
                    ko_report[f"{kn}∩{tk}"] = fmt(v, 4)
            vres["metrics"][f"ko_max_{kn}_mm3"] = fmt(max_v, 5)
            check(max_v < 0.05, f"{key} 包络 {kn} 干涉 {ko_report}")
        vres["checks"]["keepout_nonzero_details"] = ko_report

        # 运动轨迹 / 行程扫掠
        motion_max = 0.0
        if key != "R4_weicang":
            u_up = np.array([0.0, -sind(alpha), cosd(alpha)])
            for s in [3, 6, 10, 15, 22, 30, 42]:
                t_vec = (u_up * s).tolist()
                sh_t = wm["shell"].translate(t_vec)
                motion_max = max(motion_max, inter_vol(sh_t, wm["plate"]), inter_vol(sh_t, wm["base"]))
                if key in ("R2_fangtang", "R3_tingsong"):
                    for ex in [k for k in ("ring", "bar", "dot", "seal") if k in wm]:
                        motion_max = max(motion_max, inter_vol(wm[ex].translate(t_vec), wm["plate"]))
        else:
            base_m = wm["base"]
            for ang in range(18, 39, 2):
                Hm = hinge_rot_matrix(ang, sp["alpha0"], sp["hinge"]["y"], sp["hinge"]["z"])[:3, :]
                bm_a = wm["body"].transform(Hm.tolist())
                motion_max = max(motion_max, inter_vol(bm_a, base_m))
                # 同时核验导出 body_a{ang}.stl 与解析变换一致
                exp_m = load_m(WORLD_ROOT / key / f"body_a{ang}.stl")[0]
                eb1, eb2 = bbox_of_m(bm_a), bbox_of_m(exp_m)
                check(float(np.max(np.abs(eb1 - eb2))) < 0.05, f"R4 body@{ang} 解析变换与 SCAD 导出不一致")
                for wk in ("plate", "knob_r", "knob_l"):
                    motion_max = max(motion_max, inter_vol(wm[wk].transform(Hm.tolist()), base_m))
                pcb_env = box_m((18.4, 24.4, 11.0), (-9.2, pcy - 12.2, pfz + 0.02))
                motion_max = max(motion_max, inter_vol(pcb_env.transform(Hm.tolist()), base_m))
        vres["metrics"]["motion_max_intersection_mm3"] = fmt(motion_max, 5)
        check(motion_max < 0.05, f"{key} 运动轨迹/行程存在碰撞 max={motion_max:.4f} mm³")

        # 螺丝柱侧壁韧带与孔顶盖厚（独立 numpy 射线实测；两个咬合深度高度采样）
        body_key = "body" if key == "R4_weicang" else "shell"
        if key != "R4_weicang":
            lig_min = 999.0
            cap_min = 999.0
            trb = wt[body_key]
            e1b = trb[:, 1] - trb[:, 0]
            e2b = trb[:, 2] - trb[:, 0]

            def ts_list(o, d):
                pv = np.cross(d, e2b)
                det = np.einsum("ij,ij->i", e1b, pv)
                m = np.abs(det) > 1e-10
                inv = np.where(m, 1.0 / np.where(m, det, 1.0), 0.0)
                tv = o - trb[:, 0]
                u = np.einsum("ij,ij->i", tv, pv) * inv
                qv = np.cross(tv, e1b)
                v = (d * qv).sum(1) * inv
                t = (e2b * qv).sum(1) * inv
                hit = m & (t > 1e-4) & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7)
                ts = np.sort(t[hit])
                if len(ts) == 0:
                    return []
                keep = [float(ts[0])]
                for x in ts[1:]:
                    if x - keep[-1] > 1e-4:
                        keep.append(float(x))
                return keep

            for bx in (-sp["boss_x"], sp["boss_x"]):
                for by in (sp["boss_yr"], sp["boss_yf"]):
                    # 轴心全程为空孔
                    for zz in (sp["H_b"] + 1.0, sp["H_b"] + 5.0, sp["H_b"] + 8.0):
                        axis_ball = m3d.Manifold.sphere(0.35, 24).translate([bx, by, zz])
                        check(inter_vol(axis_ball, wm[body_key]) < 1e-4, f"{key} 螺丝孔轴心 ({bx},{by},{zz}) 未形成空孔")
                    # 两个高度的 24 方向侧壁韧带
                    for zp in (sp["H_b"] + 3.0, sp["H_b"] + 6.5):
                        for k in range(24):
                            th = k * 2 * math.pi / 24
                            d = np.array([math.cos(th), math.sin(th), 0.0])
                            u = ts_list(np.array([bx, by, zp]), d)
                            if len(u) >= 2 and abs(u[0] - 1.0) < 0.05:
                                lig_min = min(lig_min, u[1] - u[0])
                            else:
                                lig_min = 0.0
                    # 孔顶盖厚：从孔内 (H_b+1) 向上打射线，第 1 交点为孔顶内面、第 2 交点为实体顶面
                    uz = ts_list(np.array([bx, by, sp["H_b"] + 1.0]), np.array([0.0, 0.0, 1.0]))
                    if len(uz) >= 2 and abs(uz[0] - 8.5) < 0.3:  # z 从 H_b+1 到孔底上沿 H_b+9.5 距离约 8.5
                        cap_min = min(cap_min, uz[1] - uz[0])
                    else:
                        cap_min = 0.0
            vres["metrics"]["boss_min_ligament_mm"] = fmt(lig_min)
            vres["metrics"]["boss_min_roof_cap_mm"] = fmt(cap_min)
            check(lig_min >= 0.8, f"{key} 螺丝柱最小侧壁韧带 {lig_min:.3f}mm < 0.8mm")
            check(cap_min >= 1.5, f"{key} 螺丝柱孔顶盖厚 {cap_min:.3f}mm < 1.5mm")

        # 视窗像素无遮挡（numpy 独立射线法 + 交叉核对 manifold3d ray_cast）
        m_pp = mat_place_panel(alpha, y_wc, z_wc)
        Rpp = m_pp[:3, :3]
        origins = []
        for yy in np.linspace(WIN_CY - 6.0, WIN_CY + 6.0, 11):
            for xx in np.linspace(20 - 11.4, 20 + 11.4, 19):
                origins.append(Rpp @ np.array([xx, yy, 0.4]) + m_pp[:3, 3])

        def unocc(yaw, pitch, engine="np"):
            yr, pr = math.radians(yaw), math.radians(pitch)
            d_loc = np.array([math.sin(yr) * math.cos(pr), math.sin(pr), -math.cos(yr) * math.cos(pr)])
            d_w = Rpp @ d_loc
            free = 0
            for o in origins:
                if engine == "np":
                    ok = all(ray_hits_np(wt[k], o, d_w) == 0 for k in wks)
                else:
                    end = tuple(o + d_w * 600.0)
                    ok = all(len(wm[k].ray_cast(tuple(o), end)) == 0 for k in wks)
                if ok:
                    free += 1
            return free / len(origins)

        f_front_np = unocc(0, 0, "np")
        f_y20_np = unocc(20, 0, "np")
        f_front_m3d = unocc(0, 0, "m3d")
        check(abs(f_front_np - f_front_m3d) < 1e-6 and abs(f_y20_np - unocc(20, 0, "m3d")) < 1e-6, f"{key} 两套独立射线引擎结果不一致")

        vis = {
            "front": fmt(f_front_np, 4),
            "yaw_±20": fmt(min(unocc(20, 0, "m3d"), unocc(-20, 0, "m3d")), 4),
            "pitch_±20": fmt(min(unocc(0, 20, "m3d"), unocc(0, -20, "m3d")), 4),
            "yaw_±25": fmt(min(unocc(25, 0, "m3d"), unocc(-25, 0, "m3d")), 4),
            "pitch_±25": fmt(min(unocc(0, 25, "m3d"), unocc(0, -25, "m3d")), 4),
        }
        max_yaw, max_pitch = 0, 0
        for deg in range(0, 50, 5):
            if min(unocc(deg, 0, "m3d"), unocc(-deg, 0, "m3d")) >= 0.999:
                max_yaw = deg
            else:
                break
        for deg in range(0, 50, 5):
            if min(unocc(0, deg, "m3d"), unocc(0, -deg, "m3d")) >= 0.999:
                max_pitch = deg
            else:
                break
        vres["metrics"]["visibility"] = vis
        vres["metrics"]["max_unoccluded_yaw_deg"] = max_yaw
        vres["metrics"]["max_unoccluded_pitch_deg"] = max_pitch
        check(vis["front"] >= 0.999 and vis["yaw_±20"] >= 0.999 and vis["pitch_±20"] >= 0.999,
              f"{key} 视窗在正视或 ±20° 内遮挡像素 {vis}")

        # 重心与防倾倒（估算 PLA 壳体有效密度 1.15 g/cm³ + 屏幕 14g + 主板 4g + 五金 3g）
        ymin_all = min(bbox_of_m(m)[0][2] for m in wm.values())
        bbs = [bbox_of_m(m) for m in wm.values()]
        bb_lo = np.min([b[0] for b in bbs], 0)
        bb_hi = np.max([b[1] for b in bbs], 0)
        vres["metrics"]["overall_bbox_mm"] = [fmt(x) for x in (bb_hi - bb_lo)]
        vres["metrics"]["z_min_world_mm"] = fmt(ymin_all, 3)

        def cg_at(ang):
            mc = []
            hy, hz = (sp["hinge"]["y"], sp["hinge"]["z"]) if key == "R4_weicang" else (0.0, 0.0)
            Hm = hinge_rot_matrix(ang, sp.get("alpha0", alpha), hy, hz) if key == "R4_weicang" else np.eye(4)
            # 用 numpy tris 四面体体积矩精确求质心
            for wk, m in wm.items():
                tr = wt[wk]
                if key == "R4_weicang" and wk != "base":
                    Rm, tm = Hm[:3, :3], Hm[:3, 3]
                    tr = tr @ Rm.T + tm
                a, b, c = tr[:, 0], tr[:, 1], tr[:, 2]
                v6 = np.einsum("ij,ij->i", a, np.cross(b, c))
                vol = v6.sum() / 6.0
                cen = ((a + b + c) * (v6 / 24.0)[:, None]).sum(0) / max(vol, 1e-9)
                mc.append((abs(vol) * 1e-3 * 1.15, cen))
            scr_w = (mat_place_panel(alpha, y_wc, z_wc) @ np.array([22.0, WIN_CY, 2.5, 1.0]))[:3]
            if key == "R4_weicang":
                scr_w = (Hm @ np.append(scr_w, 1.0))[:3]
            mc.append((14.0, scr_w))
            pcb_w = np.array([0.0, pcy, pfz + 0.8, 1.0])
            if key == "R4_weicang":
                pcb_w = (Hm @ pcb_w)[:3]
            mc.append((4.0, pcb_w[:3]))
            mc.append((3.0, np.array([0.0, 0.0, 8.0])))
            mt = sum(x[0] for x in mc)
            cg = sum(m * c for m, c in mc) / mt
            return cg, mt

        w_half = sp["W_base"] / 2.0
        yfb = sp["Y_rear_base"] + sp["D_base"]
        stab = {}
        for ang in ([alpha] if key != "R4_weicang" else [18.0, 28.0, 38.0]):
            cg, mt = cg_at(ang)
            d_l, d_r = cg[0] + w_half, w_half - cg[0]
            d_re, d_fr = cg[1] - sp["Y_rear_base"], yfb - cg[1]
            dmin = min(d_l, d_r, d_re, d_fr)
            stab[str(int(ang))] = {
                "cg_mm": [fmt(x) for x in cg], "mass_g_est": fmt(mt, 1),
                "tip_min_deg": fmt(math.degrees(math.atan2(dmin, cg[2])), 1),
                "tip_front_deg": fmt(math.degrees(math.atan2(d_fr, cg[2])), 1),
                "tip_rear_deg": fmt(math.degrees(math.atan2(d_re, cg[2])), 1),
            }
            check(stab[str(int(ang))]["tip_min_deg"] >= 30.0, f"{key} {ang}° 防倾倒角过小 {stab}")
        vres["metrics"]["stability"] = stab
        vres["metrics"]["screen_center_world"] = [fmt(0), fmt(y_wc), fmt(z_wc)]
        vres["metrics"]["angle_to_desk_deg"] = fmt(90.0 - alpha, 1)

        ergo = []
        for L in [250, 300, 350, 450, 600]:
            th_new = math.degrees(math.atan2(430.0 - z_wc, L))
            th_a = math.degrees(math.atan2(430.0 - 22.0, L))
            inc_new = abs(th_new - alpha)
            inc_a = abs(th_a)
            ergo.append({"L_mm": L, "eye_elev_deg": fmt(th_new, 1), "inc_A_deg": fmt(inc_a, 1),
                         "inc_new_deg": fmt(inc_new, 1), "improve_pct": fmt((1 - inc_new / inc_a) * 100, 1)})
        vres["metrics"]["ergo_view_table_Heye430"] = ergo

        print(f"  通过情况：零件干涉 max={max_pair:.4f}，运动干涉 max={motion_max:.4f}，"
              f"正视遮挡率 {1 - vis['front']:.2%}，±20° 无遮挡率 {vis['yaw_±20']}/{vis['pitch_±20']}，"
              f"最大零遮挡偏航 ±{max_yaw}° / 俯仰 ±{max_pitch}°，"
              f"包络 {vres['metrics']['overall_bbox_mm']} mm", flush=True)
        if key != "R4_weicang":
            print(f"  螺丝柱侧壁最小 {vres['metrics'].get('boss_min_ligament_mm')} mm、孔顶盖厚 {vres['metrics'].get('boss_min_roof_cap_mm')} mm；"
                  f"重心 {stab[list(stab.keys())[0]]['cg_mm']}，防倾倒最小角 {stab[list(stab.keys())[0]]['tip_min_deg']}°", flush=True)

    # 现款 A 基准重心/防倾倒（A 底面 X 0..40，Y 0..48）
    m_a_shim = mat_T(0, 48, 0) @ mat_Rx(90)
    a_shim_w = a_shim_m.transform(m_a_shim[:3, :].tolist())
    a_shim_w_tris = load_m(A_SHIM_STL)[1]
    # 直接用 numpy 变换矩阵计算 A 各件体积矩
    parts_a = []
    for tr, M in ((load_tris(A_BASE_STL), np.eye(4)), (load_tris(A_COVER_STL), np.eye(4)), (a_shim_w_tris, m_a_shim)):
        tr2 = tr @ M[:3, :3].T + M[:3, 3]
        a, b, c = tr2[:, 0], tr2[:, 1], tr2[:, 2]
        v6 = np.einsum("ij,ij->i", a, np.cross(b, c))
        vol = v6.sum() / 6.0
        cen = ((a + b + c) * (v6 / 24.0)[:, None]).sum(0) / max(vol, 1e-9)
        parts_a.append((abs(vol) * 1e-3 * 1.15, cen))
    parts_a += [(14.0, np.array([20.0, 45.3, 22.0])), (4.0, np.array([20.0, 12.5, 3.2])), (3.0, np.array([20.0, 22.0, 5.0]))]
    mta = sum(m for m, _ in parts_a)
    cga = sum(m * c for m, c in parts_a) / mta
    da_min = min(cga[0], 40.0 - cga[0], cga[1], 48.0 - cga[1])
    report["baseline_A"] = {
        "cg_mm": [fmt(x) for x in cga], "mass_g_est": fmt(mta, 1),
        "tip_min_deg": fmt(math.degrees(math.atan2(da_min, cga[2])), 1),
        "tip_front_deg": fmt(math.degrees(math.atan2(48.0 - cga[1], cga[2])), 1),
        "screen_center_height_mm": 22.0, "alpha": 0.0,
    }

    report["check_count"] = check_count[0]
    report["elapsed_s"] = round(time.time() - t0, 2)
    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n自检 {check_count[0]} 项断言：{'全部通过 ✓' if report['pass'] else '存在失败 ✗'}（用时 {report['elapsed_s']}s）")
    if report["failures"]:
        print("失败明细：")
        for f in report["failures"]:
            print("  -", f)
    print(f"报告：{OUT_REPORT}")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
