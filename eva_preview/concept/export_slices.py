"""从已导出的真实 STL 切片提取 2D 轮廓环，生成网页工程图/剖面图路径数据。

不手写轮廓坐标：蓝图里的紫面板、翠绿块、浅灰侧条、暖橙点缀与剖面全部来自真实 STL 平面截交线。
链环算法保证保留所有真实顶点、闭合环校验、按方向夹角剔除共线细分点，并用面积守恒自检测试。
"""
from pathlib import Path
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_eva import Mesh, STL_DIR, ROOT  # noqa: E402


def slice_segments(mesh: Mesh, axis: int, value: float):
    other_axes = [i for i in range(3) if i != axis]
    tris = mesh.tris
    d = tris[:, :, axis] - value
    segs = []
    for t, dd in zip(tris, d):
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = dd[i], dd[j]
            if (a < 0 < b) or (b < 0 < a):
                f = a / (a - b)
                p = t[i] + f * (t[j] - t[i])
                pts.append((round(float(p[other_axes[0]]), 4), round(float(p[other_axes[1]]), 4)))
        if len(pts) == 2 and (abs(pts[0][0] - pts[1][0]) > 1e-4 or abs(pts[0][1] - pts[1][1]) > 1e-4):
            segs.append((pts[0], pts[1]))
    return segs


def chain_loops(segs):
    def key(p):
        return (round(p[0] * 10000), round(p[1] * 10000))

    # 先按端点 key 合并完全重复的线段（同一平面上的共线微段只合并同两端点者，保留折线拐点）
    unique_edges = []
    seen_pairs = set()
    for a, b in segs:
        ka, kb = key(a), key(b)
        if ka == kb:
            continue
        ek = (min(ka, kb), max(ka, kb))
        if ek in seen_pairs:
            continue
        seen_pairs.add(ek)
        unique_edges.append((ka, kb, a, b))

    adj_idx = {}
    for i, (ka, kb, _, _) in enumerate(unique_edges):
        adj_idx.setdefault(ka, []).append(i)
        adj_idx.setdefault(kb, []).append(i)

    used = [False] * len(unique_edges)
    raw_loops = []

    for start_i in range(len(unique_edges)):
        if used[start_i]:
            continue
        ka, kb, pa, pb = unique_edges[start_i]
        used[start_i] = True
        loop_pts = [pa, pb]  # 同时放入起始边两端点，杜绝丢 pb
        curr = kb
        guard = 0
        while curr != ka and guard < len(unique_edges) + 5:
            guard += 1
            candidates = [j for j in adj_idx.get(curr, []) if not used[j]]
            if not candidates:
                break
            # 多路交汇时优先选与 incoming 方向最一致（最直）的未走边
            best_j = candidates[0]
            best_score = None
            px_prev, py_prev = loop_pts[-2][0], loop_pts[-2][1]
            cx, cy = loop_pts[-1][0], loop_pts[-1][1]
            vx_in, vy_in = cx - px_prev, cy - py_prev
            vlen = math.hypot(vx_in, vy_in) or 1.0
            vx_in, vy_in = vx_in / vlen, vy_in / vlen
            for j in candidates:
                e0k, e1k, p0, p1 = unique_edges[j]
                nxt_p = p1 if e0k == curr else p0
                vx, vy = nxt_p[0] - cx, nxt_p[1] - cy
                ln = math.hypot(vx, vy) or 1.0
                sc = (vx * vx_in + vy * vy_in) / ln
                if best_score is None or sc > best_score:
                    best_score = sc
                    best_j = j
            used[best_j] = True
            e0k, e1k, p0, p1 = unique_edges[best_j]
            nxt_p = p1 if e0k == curr else p0
            loop_pts.append(nxt_p)
            curr = (e1k if e0k == curr else e0k)

        if curr != ka or len(loop_pts) < 4:
            continue
        # 去掉尾端重复的起点
        if key(loop_pts[-1]) == key(loop_pts[0]):
            loop_pts = loop_pts[:-1]
        raw_loops.append(loop_pts)

    out = []
    for pts in raw_loops:
        # 按方向正弦剔除共线细分点（尺度无关，微小三角化细分点不会干扰阈值）
        clean = []
        n = len(pts)
        for i in range(n):
            p_prev, p, p_next = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
            v1x, v1y = p[0] - p_prev[0], p[1] - p_prev[1]
            v2x, v2y = p_next[0] - p[0], p_next[1] - p[1]
            l1 = math.hypot(v1x, v1y)
            l2 = math.hypot(v2x, v2y)
            if l1 < 1e-6 or l2 < 1e-6:
                continue
            sin_a = abs(v1x * v2y - v1y * v2x) / (l1 * l2)
            if sin_a > 1e-3:  # 约 >0.06° 才视为拐点
                clean.append(p)
        if len(clean) < 3:
            continue
        area = sum(
            clean[i][0] * clean[(i + 1) % len(clean)][1] - clean[(i + 1) % len(clean)][0] * clean[i][1]
            for i in range(len(clean))
        ) / 2.0
        if abs(area) < 0.02:
            continue
        if area < 0:
            clean = list(reversed(clean))
            area = -area
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in clean) + " Z"
        out.append({"d": d, "area": round(area, 3), "points": len(clean)})

    out.sort(key=lambda item: -item["area"])
    return out


def to_d(loops):
    return " ".join(item["d"] for item in loops)


def signed_area(loop_pts_d):
    coords = [tuple(map(float, seg.split(','))) for seg in loop_pts_d.replace('M', '').replace('Z', '').split(' L')]
    return sum(coords[i][0] * coords[(i + 1) % len(coords)][1] - coords[(i + 1) % len(coords)][0] * coords[i][1] for i in range(len(coords))) / 2.0


def parse_d_loops(d):
    return [p for p in d.split(' Z') if p.strip()]


def self_check():
    # 切片拓扑自检：signal 必须是 2 个三点三角形；trim 4 个八边形；core 2 个八边形
    sig_l = chain_loops(slice_segments(Mesh(STL_DIR / "parts/signal.stl"), 2, -0.2))
    tri_l = chain_loops(slice_segments(Mesh(STL_DIR / "parts/trim.stl"), 2, -0.2))
    cor_l = chain_loops(slice_segments(Mesh(STL_DIR / "parts/core.stl"), 2, -0.2))
    assert len(sig_l) == 2 and all(l["points"] == 3 for l in sig_l), f"signal loops abnormal: {sig_l}"
    assert len(tri_l) == 4 and all(l["points"] == 8 for l in tri_l), f"trim loops abnormal: {[(x['area'], x['points']) for x in tri_l]}"
    assert len(cor_l) == 2 and all(l["points"] == 8 for l in cor_l), f"core loops abnormal: {cor_l}"

    # 面积守恒：z=-0.2 处沟槽为外框孔环 P_*、内部嵌件为孔中岛 I_*（嵌套环），须按 even-odd 嵌套深度奇偶求净面积
    def parse_poly(loop_item):
        s = loop_item["d"].replace("M", "").replace(" Z", "")
        return [tuple(map(float, p.split(","))) for p in s.split(" L")]

    def point_in_poly(x, y, poly):
        inside = False
        n = len(poly)
        for i in range(n):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % n]
            if (y1 > y) != (y2 > y):
                xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x < xin:
                    inside = not inside
        return inside

    def net_evenodd_area(loops):
        polys = [parse_poly(l) for l in loops]
        total = 0.0
        for i, poly in enumerate(polys):
            # 取一个不在边上的内部代表点：用首两点与质心微调，简单使用内部点投票
            cx = sum(p[0] for p in poly) / len(poly)
            cy = sum(p[1] for p in poly) / len(poly)
            # 对非凸环质心可能落在外部，改用首顶点沿内法向微偏移并用多数顶点测试找可靠代表点
            cand = [(poly[0][0] + (poly[1][0] - poly[0][0]) * 0.01 + 1e-4, poly[0][1] + (poly[1][1] - poly[0][1]) * 0.01 + 1e-4)]
            cand.append((cx, cy))
            # 生成质心到顶点连线中点作为候选
            for p in poly:
                cand.append(((p[0] + cx) / 2.0, (p[1] + cy) / 2.0))
            best_pt = None
            for (tx, ty) in cand:
                # 该点若在自身多边形内且不在其他兄弟环边界上，作为测试点
                if point_in_poly(tx, ty, poly):
                    best_pt = (tx, ty)
                    break
            assert best_pt is not None, "cannot find interior sample point"
            depth = sum(1 for j, other in enumerate(polys) if j != i and point_in_poly(best_pt[0], best_pt[1], other))
            total += loops[i]["area"] if depth % 2 == 0 else -loops[i]["area"]
        return total

    all_l = chain_loops(slice_segments(Mesh(STL_DIR / "display_shim.stl"), 2, -0.2))
    body_l = chain_loops(slice_segments(Mesh(STL_DIR / "parts/body.stl"), 2, -0.2))
    a_all = net_evenodd_area(all_l)
    a_body = net_evenodd_area(body_l) + sum(l["area"] for l in (tri_l + cor_l + sig_l))
    rel = abs(a_all - a_body) / a_all
    print(f"slice area conservation: all={a_all:.3f} mm², body+inlays={a_body:.3f} mm², diff={rel*100:.5f}%")
    assert rel < 1e-3, f"slice area mismatch {a_all} vs {a_body}"


def main():
    self_check()
    parts = {k: Mesh(STL_DIR / "parts" / f"{k}.stl") for k in ("body", "trim", "core", "signal")}
    all_m = Mesh(STL_DIR / "display_shim.stl")
    a_shim = Mesh(STL_DIR / "a_display_shim.stl")

    def section_at(x):
        return {
            "value": x,
            "all": to_d(chain_loops(slice_segments(all_m, 0, x))),
            **{k: to_d(chain_loops(slice_segments(m, 0, x))) for k, m in parts.items()},
        }

    data = {
        "front": {
            "body": to_d(chain_loops(slice_segments(parts["body"], 2, -0.2))),
            "trim": to_d(chain_loops(slice_segments(parts["trim"], 2, -0.2))),
            "core": to_d(chain_loops(slice_segments(parts["core"], 2, -0.2))),
            "signal": to_d(chain_loops(slice_segments(parts["signal"], 2, -0.2))),
            "aFront": to_d(chain_loops(slice_segments(a_shim, 2, 0.8))),
        },
        "sections": {
            "side": section_at(4.1),
            "diag": section_at(30.5),
        },
    }
    out_js = "// 由 eva_preview/concept/export_slices.py 从真实 STL 平面截交线生成，请勿手改\nexport const BLUEPRINT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n"
    (ROOT / "blueprint-data.js").write_text(out_js, encoding="utf-8", newline="\n")
    print("front path lens:", {k: len(v) for k, v in data["front"].items()})
    print("wrote", ROOT / "blueprint-data.js")


if __name__ == "__main__":
    main()
