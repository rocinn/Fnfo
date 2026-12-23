"""从已导出的真实 STL 切片提取 2D 轮廓环，生成网页工程图/剖面图路径数据。

不手写轮廓坐标：蓝图里的紫甲、绿甲、橙件、核心与剖面全部来自 STL 平面截交线。
"""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_eva import Mesh, STL_DIR, ROOT  # noqa: E402
import numpy as np  # noqa: E402


def slice_segments(mesh: Mesh, axis: int, value: float) -> list[tuple[tuple[float, float], tuple[float, float]]]:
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
        return (round(p[0] * 2000), round(p[1] * 2000))

    adj = {}
    for a, b in segs:
        ka, kb = key(a), key(b)
        adj.setdefault(ka, []).append((kb, a, b))
        adj.setdefault(kb, []).append((ka, b, a))

    used = set()
    loops = []
    seg_id = {}
    for i, (a, b) in enumerate(segs):
        seg_id[(key(a), key(b))] = i

    # 建无向边索引避免重复走边
    edges = []
    for a, b in segs:
        edges.append((key(a), key(b), a, b))
    used_edge = [False] * len(edges)
    adj_idx = {}
    for i, (ka, kb, _, _) in enumerate(edges):
        adj_idx.setdefault(ka, []).append(i)
        adj_idx.setdefault(kb, []).append(i)

    for start_i in range(len(edges)):
        if used_edge[start_i]:
            continue
        ka, kb, pa, pb = edges[start_i]
        loop_pts = [pa]
        used_edge[start_i] = True
        curr = kb
        prev_k = ka
        start_key = ka
        guard = 0
        while curr != start_key and guard < len(edges) + 5:
            guard += 1
            candidates = [j for j in adj_idx.get(curr, []) if not used_edge[j]]
            if not candidates:
                break
            # 优先选未访问且能闭合的边
            nxt_i = candidates[0]
            for j in candidates:
                if edges[j][1] == start_key or edges[j][0] == start_key:
                    nxt_i = j
                    break
            used_edge[nxt_i] = True
            e0k, e1k, p0, p1 = edges[nxt_i]
            if e0k == curr:
                nxt_k, nxt_p = e1k, p1
            else:
                nxt_k, nxt_p = e0k, p0
            loop_pts.append(nxt_p)
            prev_k, curr = curr, nxt_k

        if len(loop_pts) < 3:
            continue
        # 清理近共线点
        clean = []
        n = len(loop_pts)
        for i in range(n):
            p_prev = loop_pts[(i - 1) % n]
            p = loop_pts[i]
            p_next = loop_pts[(i + 1) % n]
            v1 = (p[0] - p_prev[0], p[1] - p_prev[1])
            v2 = (p_next[0] - p[0], p_next[1] - p[1])
            cross = v1[0] * v2[1] - v1[1] * v2[0]
            if abs(cross) > 1e-4:
                clean.append(p)
        if len(clean) >= 3:
            area = sum(
                clean[i][0] * clean[(i + 1) % len(clean)][1] - clean[(i + 1) % len(clean)][0] * clean[i][1]
                for i in range(len(clean))
            ) / 2.0
            if abs(area) > 0.02:
                loops.append((clean, area))

    # 统一外环 CCW、内环 CW，方便 SVG evenodd / nonzero 填充
    out = []
    for pts, area in loops:
        if area < 0:
            pts = list(reversed(pts))
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z"
        out.append({"d": d, "area": round(abs(area), 3), "points": len(pts)})
    out.sort(key=lambda item: -item["area"])
    return out


def to_d(loops):
    return " ".join(item["d"] for item in loops)


def main():
    all_m = Mesh(STL_DIR / "display_shim.stl")
    body_m = Mesh(STL_DIR / "parts" / "body.stl")
    trim_m = Mesh(STL_DIR / "parts" / "trim.stl")
    sig_m = Mesh(STL_DIR / "parts" / "signal.stl")
    core_m = Mesh(STL_DIR / "parts" / "core.stl")
    a_shim = Mesh(STL_DIR / "a_display_shim.stl")

    data = {
        "front": {
            "body": to_d(chain_loops(slice_segments(body_m, 2, -1.0))),
            "trim": to_d(chain_loops(slice_segments(trim_m, 2, -1.4))),
            "signal": to_d(chain_loops(slice_segments(sig_m, 2, -0.6))),
            "core": to_d(chain_loops(slice_segments(core_m, 2, -0.6))),
            "aFront": to_d(chain_loops(slice_segments(a_shim, 2, 0.8))),
            "slab": to_d(chain_loops(slice_segments(all_m, 2, 2.0))),
        },
        "sectionCenter": {
            "axis": "X", "value": 19.72,
            "d": to_d(chain_loops(slice_segments(all_m, 0, 19.72))),
        },
        "sectionSide": {
            "axis": "X", "value": 9.5,
            "d": to_d(chain_loops(slice_segments(all_m, 0, 9.5))),
        },
        "sectionSideTrim": {
            "d": to_d(chain_loops(slice_segments(trim_m, 0, 9.5))),
            "bodyD": to_d(chain_loops(slice_segments(body_m, 0, 9.5))),
        },
    }
    out_js = "// 由 eva_preview/concept/export_slices.py 从真实 STL 平面截交线生成，请勿手改\nexport const BLUEPRINT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n"
    (ROOT / "blueprint-data.js").write_text(out_js, encoding="utf-8", newline="\n")
    print("front loops bytes:", len(data["front"]["body"]), len(data["front"]["trim"]))
    print("sections lengths:", len(data["sectionCenter"]["d"]), len(data["sectionSide"]["d"]))
    print("wrote", ROOT / "blueprint-data.js")


if __name__ == "__main__":
    main()
