"""从真实 STL 平面截交生成简洁正视图与色带分层示意数据。"""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_tiga import Mesh, STL_DIR, ROOT  # noqa: E402


def slice_segments(mesh: Mesh, axis: int, value: float):
    other = [i for i in range(3) if i != axis]
    segs = []
    for t in mesh.tris:
        d = t[:, axis] - value
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if (d[i] < 0 < d[j]) or (d[j] < 0 < d[i]):
                f = d[i] / (d[i] - d[j])
                p = t[i] + f * (t[j] - t[i])
                pts.append((round(float(p[other[0]]), 4), round(float(p[other[1]]), 4)))
        if len(pts) == 2 and (abs(pts[0][0] - pts[1][0]) > 1e-4 or abs(pts[0][1] - pts[1][1]) > 1e-4):
            segs.append((pts[0], pts[1]))
    return segs


def to_d(segs) -> str:
    def key(p):
        return (round(p[0] * 2000), round(p[1] * 2000))

    edges = [(key(a), key(b), a, b) for a, b in segs]
    used = [False] * len(edges)
    adj = {}
    for i, (ka, kb, _, _) in enumerate(edges):
        adj.setdefault(ka, []).append(i)
        adj.setdefault(kb, []).append(i)
    loops = []
    for start in range(len(edges)):
        if used[start]:
            continue
        ka, kb, pa, _ = edges[start]
        pts, curr, guard = [pa], kb, 0
        used[start] = True
        while curr != ka and guard < len(edges) + 5:
            guard += 1
            cand = [j for j in adj.get(curr, []) if not used[j]]
            if not cand:
                break
            ni = cand[0]
            for j in cand:
                if edges[j][1] == ka or edges[j][0] == ka:
                    ni = j
                    break
            used[ni] = True
            e0, e1, p0, p1 = edges[ni]
            if e0 == curr:
                curr, np_ = e1, p1
            else:
                curr, np_ = e0, p0
            pts.append(np_)
        if len(pts) < 3:
            continue
        clean = []
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-4:
                clean.append(b)
        if len(clean) >= 3:
            area = sum(clean[i][0] * clean[(i + 1) % len(clean)][1] - clean[(i + 1) % len(clean)][0] * clean[i][1] for i in range(len(clean))) / 2
            if abs(area) > 0.02:
                loops.append((clean, area))
    out = []
    for pts, area in sorted(loops, key=lambda x: -abs(x[1])):
        if area < 0:
            pts = list(reversed(pts))
        out.append("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + " Z")
    return " ".join(out)


def main():
    all_m = Mesh(STL_DIR / "display_shim.stl")
    data = {
        "front": {
            "body": to_d(slice_segments(Mesh(STL_DIR / "parts/body.stl"), 2, -0.3)),
            "red": to_d(slice_segments(Mesh(STL_DIR / "parts/red.stl"), 2, -0.3)),
            "purple": to_d(slice_segments(Mesh(STL_DIR / "parts/purple.stl"), 2, -0.3)),
            "accent": to_d(slice_segments(Mesh(STL_DIR / "parts/accent.stl"), 2, -0.3)),
            "slab": to_d(slice_segments(all_m, 2, 2.0)),
        },
        "sectionCenter": {
            "all": to_d(slice_segments(all_m, 0, 19.93)),
            "body": to_d(slice_segments(Mesh(STL_DIR / "parts/body.stl"), 0, 19.93)),
            "red": to_d(slice_segments(Mesh(STL_DIR / "parts/red.stl"), 0, 19.93)),
            "purple": to_d(slice_segments(Mesh(STL_DIR / "parts/purple.stl"), 0, 19.93)),
            "accent": to_d(slice_segments(Mesh(STL_DIR / "parts/accent.stl"), 0, 19.93)),
        },
    }
    (ROOT / "blueprint-data.js").write_text("// 由 concept/export_slices.py 从真实 STL 截交生成\nexport const BLUEPRINT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8", newline="\n")
    print("wrote blueprint-data.js")


if __name__ == "__main__":
    main()
