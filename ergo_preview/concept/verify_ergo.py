#!/usr/bin/env python3
"""Fnfo 人体工学斜屏外壳预研（R1~R3）几何、装配、运动行程与人体工学自检。

依赖：numpy + manifold3d（网格精确布尔/流形库）。
  - 若本机全局已装 manifold3d 直接 import；否则尝试仓库工作区 `working_files/pydeps`；
    都没有时给出安装命令并退出（不静默改全局环境）。

检查项：
  0. 阳性对照（立方体体积、相交体积、Manifold 流形断言）
  1. 打印 STL 流形闭合（每条边被 2 个三角形精确引用）、单连通体、0 重复顶点退化面、Z_min=0 贴床
  2. print STL 经 design_spec.print_mats 变换后与装配态 world STL 包围盒一致（证明预览摆放=实物）
  3. 屏幕安装区与 A 原版 display_shim.stl 在功能包围盒内正/反布尔差集体积均为 0（1:1 同源证明）
  4. 装配态所有零件两两精确布尔交集体积 < 0.05 mm³
  5. 视光通道 / 屏幕 PCB 背区 / 排针+杜邦弯线区 / Super Mini PCB(18×22.6) / 排针座 / Type-C 凸尾(23.5) / 实测插头(8.8×2.9)与护套包络零干涉
  5b. 板坑净长射线实测 22.800±0.05mm（X=±7.5 肩墙处）与后壁走廊纵深 3.200±0.05mm
  6. R1~R3 外壳（及 R2 框圈/横条/圆点、R3 方印）沿导槽方向滑入全行程抽样零碰撞
  7. 螺丝柱壁厚 BVH 射线实测（外周最小实体韧带 ≥0.8mm，轴心为空孔）
  8. 有效显示区 23.6×12.6 网格射线测试：正视 100% 无遮挡、±20° 斜视角无遮挡，报告最大零遮挡视角
  9. 重心、估算质量与防倾倒角（与现款 A 对比）、坐姿 430mm 眼高视线入射角对比表
  10. 底座内部（内顶面平台）与斜壳盖子内部（后壁内侧面）型号+作者内刻凹槽存在、刻深下方衬底未刻穿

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
    mat_place_panel, mat_T, mat_Rx,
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


def poly_area_2d_safe(p) -> float:
    a = np.asarray(p, dtype=np.float64)
    x, y = a[:, 0], a[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def outer_loop(cs):
    polys = []
    for q in cs.to_polygons():
        polys.append(np.asarray(q, dtype=np.float64))
    return max(polys, key=lambda a: abs(poly_area_2d_safe(a)))


def filled_outer_cs(cs):
    return m3d.CrossSection(outer_loop(cs))


def densify_poly(poly, max_step: float = 0.2):
    out = []
    n = len(poly)
    for i in range(n):
        p0 = poly[i]
        p1 = poly[(i + 1) % n]
        seg = float(np.linalg.norm(p1 - p0))
        k = max(1, int(math.ceil(seg / max_step)))
        for j in range(k):
            out.append(p0 + (p1 - p0) * (j / k))
    return np.asarray(out, dtype=np.float64)


def dist_pts_to_poly(pts, poly):
    best = np.full(len(pts), 1e9, dtype=np.float64)
    n = len(poly)
    for i in range(n):
        p0 = poly[i]
        p1 = poly[(i + 1) % n]
        d = p1 - p0
        tt = np.clip(((pts - p0) @ d) / (float(d @ d) + 1e-30), 0.0, 1.0)
        proj = p0 + tt[:, None] * d
        best = np.minimum(best, np.linalg.norm(pts - proj, axis=1))
    return best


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
        y_pk_lo = sp["y_pk_lo"]  # 板坑后端内壁 Y（ESP 板坑平面位置不动；后壁走廊已缩短为 2.5mm）
        pp = mat_place_panel(alpha, y_wc, z_wc)
        kos = {
            "win_tunnel": box_m((32.45 - 7.55, 13.6, 3.2), (7.55, WIN_CY - 6.8, 0.05), pp),
            "screen_pcb_back": box_m((30.8, 23.4, 2.2), (6.6, WIN_CY - 11.3, 3.35), pp),
            "header_bend": box_m((19.6, 6.5, 10.5), (12.2, WIN_CY + 7.2, 3.35), pp),
            # Super Mini 实测板身 18×22.6 与排针包络（坑 18.4×22.8 内单边 0.2mm 间隙）
            "pcb_board": box_m((18.0, 22.6, 1.55), (-9.0, pcy - 11.3, pfz + 0.05)),
            "pcb_headers": box_m((17.6, 19.8, 8.85), (-8.8, pcy - 9.9, pfz + 1.65)),
            # Super Mini 连 Type-C 凸尾（贴底布局，Z 2.5~5.9）伸入后壁让位孔不顶壁
            "board_typec_tail": box_m((9.2, 1.35, 3.4), (-4.6, y_pk_lo - 1.25, 2.5)),
            # 实测插头金属截面 8.8×2.9 对齐贴底下移后开口中心 Z=4.4（Z 2.95~5.85）直插全程无干涉
            "typec_plug": box_m((8.8, (y_pk_lo - 0.6) - (y_rear_outer - 3.0), 2.9), (-4.4, y_rear_outer - 3.0, 4.4 - 1.45)),
            # 插头前端薄护套包络 9.8×3.8（中心 Z=4.4 -> Z 2.5~6.3）无干涉
            "typec_plug_head": box_m((9.8, (y_pk_lo - 0.4) - (y_rear_outer - 3.0), 3.8), (-4.9, y_rear_outer - 3.0, 4.4 - 1.9)),
        }
        # 板坑实测净长（避开中央 Type-C 口，在 X=±7.5 肩墙处沿 -Y 打射线量板坑前后内壁间距）
        y_front_b = sp["Y_rear_base"] + sp["D_base"]
        trb_k = wt["base"]
        e1k = trb_k[:, 1] - trb_k[:, 0]
        e2k = trb_k[:, 2] - trb_k[:, 0]

        def ray_y_ts(x0, z0):
            o = np.array([x0, y_front_b + 2.0, z0])
            d = np.array([0.0, -1.0, 0.0])
            pv = np.cross(d, e2k)
            det = np.einsum("ij,ij->i", e1k, pv)
            m = np.abs(det) > 1e-10
            inv = np.where(m, 1.0 / np.where(m, det, 1.0), 0.0)
            tv = o - trb_k[:, 0]
            u = np.einsum("ij,ij->i", tv, pv) * inv
            qv = np.cross(tv, e1k)
            v = (d * qv).sum(1) * inv
            t = (e2k * qv).sum(1) * inv
            hit = m & (t > 1e-4) & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7)
            ts = np.sort(t[hit])
            keep = []
            for x in ts:
                if not keep or x - keep[-1] > 1e-4:
                    keep.append(float(x))
            return [y_front_b + 2.0 - t for t in keep]  # 转回世界 Y 降序序列

        for sx in (7.5, -7.5):
            ys = ray_y_ts(sx, pfz + 1.2)
            # 预期前外壁(Y_front_b) -> 板坑前内壁 -> 板坑后内壁 -> 底座后外壁(Y_rear_base)
            assert len(ys) >= 4, f"{key} X={sx} 处板坑 Y 射线交点不足 {ys}"
            pk_len_meas = ys[1] - ys[2]
            rear_wall_meas = ys[2] - ys[3]
            vres["metrics"][f"pocket_len_at_x{sx}"] = fmt(pk_len_meas, 3)
            vres["metrics"][f"rear_corridor_at_x{sx}"] = fmt(rear_wall_meas, 3)
            check(abs(pk_len_meas - 22.8) < 0.05, f"{key} X={sx} 板坑净长实测 {pk_len_meas:.3f} 非 22.8mm")
            corr_exp = sp.get("rear_corridor_t", 2.5)
            check(abs(rear_wall_meas - corr_exp) < 0.05, f"{key} X={sx} 后壁走廊纵深 {rear_wall_meas:.3f} 与期望 {corr_exp}mm 不符")

        # Type-C 开口底边低于坑底的探针实证：Z 2.15~2.50 处横贯走廊探针盒零干涉（证明底边 ≤2.0 低于坑底 2.4 且无坎）
        y_mid_c = (y_rear_outer + y_pk_lo) / 2
        low_band_box = box_m((2.0, (y_pk_lo - y_rear_outer) + 0.2, 0.35), (-1.0, y_rear_outer - 0.1, 2.15))
        low_band_inter = inter_vol(low_band_box, wm["base"])
        inner_corr_l = (y_pk_lo - y_rear_outer) - 0.3
        floor_below_inter = inter_vol(box_m((2.0, inner_corr_l, 1.3), (-1.0, y_rear_outer + 0.15, 0.55)), wm["base"])
        vres["metrics"]["typec_opening_bottom_z"] = 2.0
        check(low_band_inter < 1e-3, f"{key} Type-C 开口底边未低于坑底（Z2.15~2.5 有阻挡）vol={low_band_inter:.4f}")
        check(floor_below_inter > 0.999 * (2.0 * inner_corr_l * 1.3),
              f"{key} Type-C 开口下方底板被打穿 vol={floor_below_inter:.3f}")

        # 接缝平齐实测（四边偏差与 lip_exp） + 四角弧度完全匹配 + 沉井外侧壁厚精确核验
        bb_b_p = bbox_of_m(wm["base"])
        bb_s_p = bbox_of_m(wm["shell"])
        t_left = float(bb_s_p[0][0] - bb_b_p[0][0])
        t_right = float(bb_b_p[1][0] - bb_s_p[1][0])
        t_rear = float(bb_s_p[0][1] - bb_b_p[0][1])
        t_front = float(bb_b_p[1][1] - bb_s_p[1][1])
        skirt_vals = [t_left, t_right, t_rear, t_front]
        vres["metrics"]["skirt_overhang_4sides_mm"] = [fmt(v, 3) for v in skirt_vals]
        lip_exp = sp["skirt_t"]
        check(all(abs(v - lip_exp) < 0.005 for v in skirt_vals),
              f"{key} 接缝四边未与上盖平齐（左/右/后/前偏差）: {[round(v, 4) for v in skirt_vals]}")

        # 1) 底板顶面外轮廓与上盖结合面截面（等距外扩 lip，平齐时 lip=0）布尔面积差 + 四角曲线逐点重合度
        hb_v = sp["H_b"]
        cs_sh0 = wm["shell"].slice(hb_v)
        cs_ba_top = wm["base"].slice(hb_v - 0.01)
        cs_sh_fill = filled_outer_cs(cs_sh0)
        cs_ba_fill = filled_outer_cs(cs_ba_top)
        target_off = cs_sh_fill if abs(lip_exp) < 1e-6 else cs_sh_fill.offset(lip_exp, m3d.JoinType.Round, 2.0, 96)
        sym_diff = (cs_ba_fill - target_off).area() + (target_off - cs_ba_fill).area()

        # 2) 沿上盖底缘外轮廓密集采样（步长<=0.2mm）到底板顶面外轮廓的距离（四角弧度匹配证明）
        sh_dense = densify_poly(outer_loop(cs_sh0), 0.2)
        gaps = dist_pts_to_poly(sh_dense, outer_loop(cs_ba_top))
        gap_min, gap_max = float(gaps.min()), float(gaps.max())

        # 3) 结合面以上的上盖外轮廓不探出底板侧壁（允许 R3 滚圆前角 <0.08mm 的自然曲率微差）
        overhang_dist_max = 0.0
        from matplotlib.path import Path as _MplPath
        ba_poly_path = _MplPath(outer_loop(cs_ba_top))
        for dz in (0.5, 2.0, 5.0):
            c_above = outer_loop(wm["shell"].slice(hb_v + dz))
            dense = densify_poly(c_above, 0.05)
            outside = ~ba_poly_path.contains_points(dense)
            if outside.any():
                overhang_dist_max = max(overhang_dist_max, float(dist_pts_to_poly(dense[outside], outer_loop(cs_ba_top)).max()))

        # 4) 平齐底板底部 Ø4.4 沉井外侧壁厚实测（防止去掉外挑裙边后沉井在侧面破壁）
        cb_outer_wall_min = 999.0
        trb_base = wt["base"]
        e1bb = trb_base[:, 1] - trb_base[:, 0]
        e2bb = trb_base[:, 2] - trb_base[:, 0]
        for bx in (-sp["boss_x"], sp["boss_x"]):
            for by in (sp["boss_yr"], sp["boss_yf"]):
                for zz in (0.8, 3.0, 5.5):
                    for k in range(72):
                        th = k * 2 * math.pi / 72
                        dvec = np.array([math.cos(th), math.sin(th), 0.0])
                        ovec = np.array([bx, by, zz])
                        pv = np.cross(dvec, e2bb)
                        det = np.einsum("ij,ij->i", e1bb, pv)
                        msk = np.abs(det) > 1e-10
                        inv = np.where(msk, 1.0 / np.where(msk, det, 1.0), 0.0)
                        tv = ovec - trb_base[:, 0]
                        uu = np.einsum("ij,ij->i", tv, pv) * inv
                        qv = np.cross(tv, e1bb)
                        vv = (dvec * qv).sum(1) * inv
                        tt = (e2bb * qv).sum(1) * inv
                        hit = msk & (tt > 1e-4) & (uu >= -1e-7) & (vv >= -1e-7) & (uu + vv <= 1 + 1e-7)
                        ts = np.sort(tt[hit])
                        keep = []
                        for x in ts:
                            if not keep or x - keep[-1] > 1e-4:
                                keep.append(float(x))
                        if len(keep) >= 2:
                            cb_outer_wall_min = min(cb_outer_wall_min, keep[1] - keep[0])
                        else:
                            cb_outer_wall_min = 0.0

        vres["metrics"]["lip_sym_diff_area_mm2"] = fmt(sym_diff, 5)
        vres["metrics"]["junction_contour_gap_max_mm"] = fmt(gap_max, 4)
        vres["metrics"]["lip_gap_min_max_mm"] = [fmt(gap_min, 4), fmt(gap_max, 4)]
        vres["metrics"]["shell_above_joint_overhang_dist_mm"] = fmt(overhang_dist_max, 4)
        vres["metrics"]["base_cb_outer_wall_min_mm"] = fmt(cb_outer_wall_min, 3)
        check(abs(sym_diff) < 0.05, f"{key} 底板顶面外轮廓与上盖结合面截面不一致 sym_diff={sym_diff:.4f} mm2")
        check(gap_min >= -0.02 and gap_max < 0.02,
              f"{key} 接缝轮廓与四角曲线不完全重合：dist min={gap_min:.4f} max={gap_max:.4f}")
        check(overhang_dist_max < 0.08, f"{key} 上盖在结合面以上明显探出底板外轮廓 dist={overhang_dist_max:.4f} mm")
        check(cb_outer_wall_min >= 0.78, f"{key} 平齐底板沉井外侧壁过薄或破壁 min={cb_outer_wall_min:.3f}mm")

        shell_like = ["base", "shell"]
        ko_report = {}
        for kn, km in kos.items():
            targets = wks if kn == "win_tunnel" else list(dict.fromkeys(shell_like))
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

        # 运动轨迹 / 行程扫掠（沿导槽滑入）
        motion_max = 0.0
        u_up = np.array([0.0, -sind(alpha), cosd(alpha)])
        for s in [3, 6, 10, 15, 22, 30, 42]:
            t_vec = (u_up * s).tolist()
            sh_t = wm["shell"].translate(t_vec)
            motion_max = max(motion_max, inter_vol(sh_t, wm["plate"]), inter_vol(sh_t, wm["base"]))
            for ex in [k for k in ("ring", "bar", "dot", "seal") if k in wm]:
                motion_max = max(motion_max, inter_vol(wm[ex].translate(t_vec), wm["plate"]))
        vres["metrics"]["motion_max_intersection_mm3"] = fmt(motion_max, 5)
        check(motion_max < 0.05, f"{key} 运动轨迹/行程存在碰撞 max={motion_max:.4f} mm³")

        # 螺丝柱侧壁韧带与孔顶盖厚（独立 numpy 射线实测；两个咬合深度高度采样）
        body_key = "shell"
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

        # 内部型号+作者内刻正向验证：内后壁/内顶面刻字带层有字符凹槽（非满实），刻深下方仍有完整实体衬底（未刻穿）
        H_b_v = sp["H_b"]
        y_in_rear = sp["Y_rear_shell"] + 2.2
        py_i = sp["py_top"] - 2.4
        pz_rt = (y_wc - y_in_rear - sind(alpha) * (py_i - WIN_CY)) / cosd(alpha)
        z_in_rt = z_wc + cosd(alpha) * (py_i - WIN_CY) - sind(alpha) * pz_rt
        z0_v = H_b_v + 7.5
        vent_top = z0_v + (6.1 if key == "R3_tingsong" else 9.0)
        z_mid = (vent_top + z_in_rt) / 2
        vres["metrics"]["inner_sign_shell_z"] = [fmt(vent_top + 1.6), fmt(z_in_rt - 1.6)]

        def frac_solid(man, size, origin):
            pb = box_m(size, origin)
            v = inter_vol(man, pb)
            return v / float(np.prod(size))

        # 盖子内后壁内刻层（距内表面 0.08~0.50mm，刻深 0.6mm）：字符凹坑存在；刻深下方 0.75~1.0mm 衬底完整
        sh_top_frac = frac_solid(wm["shell"], (18.0, 0.42, 3.2), (-9.0, y_in_rear - 0.50, z_mid - 1.6))
        sh_back_frac = frac_solid(wm["shell"], (18.0, 0.25, 3.2), (-9.0, y_in_rear - 1.00, z_mid - 1.6))
        vres["metrics"]["inner_sign_shell_layer_solid_frac"] = [fmt(sh_top_frac, 3), fmt(sh_back_frac, 3)]
        check(0.12 < sh_top_frac < 0.93, f"{key} 盖子内部内刻未在内后壁形成字符凹槽 frac={sh_top_frac:.3f}")
        check(sh_back_frac > 0.99, f"{key} 盖子内部内刻过深伤及后壁背衬 frac={sh_back_frac:.3f}")

        # 底座内顶面内刻层（距 Z=H_b 顶面 0.08~0.50mm）：字符凹坑存在；下方 0.75~1.0mm 处实体完整
        bs_top_frac = frac_solid(wm["base"], (3.8, 26.0, 0.42), (13.8 - 1.9, -3.2 - 13.0, H_b_v - 0.50))
        bs_back_frac = frac_solid(wm["base"], (3.8, 26.0, 0.25), (13.8 - 1.9, -3.2 - 13.0, H_b_v - 1.00))
        vres["metrics"]["inner_sign_base_layer_solid_frac"] = [fmt(bs_top_frac, 3), fmt(bs_back_frac, 3)]
        check(0.12 < bs_top_frac < 0.93, f"{key} 底座内部内刻未在内顶面形成字符凹槽 frac={bs_top_frac:.3f}")
        check(bs_back_frac > 0.99, f"{key} 底座内部内刻过深伤及底板实体 frac={bs_back_frac:.3f}")

        # 板坑底透气窗验证：1 根居中筋（杠）分隔左右两格透气口 -> 左右孔中心均上下贯通，正中筋体完整实心
        vl_void = inter_vol(box_m((2.0, 8.0, pfz + 0.1), (-3.875 - 1.0, pcy - 4.0, -0.05)), wm["base"]) / (2.0 * 8.0 * (pfz + 0.1))
        vr_void = inter_vol(box_m((2.0, 8.0, pfz + 0.1), (3.875 - 1.0, pcy - 4.0, -0.05)), wm["base"]) / (2.0 * 8.0 * (pfz + 0.1))
        rib_solid_frac = frac_solid(wm["base"], (1.6, 8.0, 1.8), (-0.8, pcy - 4.0, 0.2))
        check(vl_void < 0.01 and vr_void < 0.01, f"{key} 透气窗左右两格孔未贯通 vl={vl_void:.4f} vr={vr_void:.4f}")
        check(rib_solid_frac > 0.99, f"{key} 透气窗正中 1 根筋缺失或被切穿 frac={rib_solid_frac:.4f}")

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
            # 用 numpy tris 四面体体积矩精确求质心
            for wk, m in wm.items():
                tr = wt[wk]
                a, b, c = tr[:, 0], tr[:, 1], tr[:, 2]
                v6 = np.einsum("ij,ij->i", a, np.cross(b, c))
                vol = v6.sum() / 6.0
                cen = ((a + b + c) * (v6 / 24.0)[:, None]).sum(0) / max(vol, 1e-9)
                mc.append((abs(vol) * 1e-3 * 1.15, cen))
            scr_w = (mat_place_panel(alpha, y_wc, z_wc) @ np.array([22.0, WIN_CY, 2.5, 1.0]))[:3]
            mc.append((14.0, scr_w))
            pcb_w = np.array([0.0, pcy, pfz + 0.8, 1.0])
            mc.append((4.0, pcb_w[:3]))
            mc.append((3.0, np.array([0.0, 0.0, 8.0])))
            mt = sum(x[0] for x in mc)
            cg = sum(m * c for m, c in mc) / mt
            return cg, mt

        w_half = sp["W_base"] / 2.0
        yfb = sp["Y_rear_base"] + sp["D_base"]
        stab = {}
        for ang in [alpha]:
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
