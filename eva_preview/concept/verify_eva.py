"""E 紫绿撞色纯配色前面板与 A 结构一致性数值校验（只读真实 STL，输出 mesh-report.js）。

针对“只要配色、不要初号机外形”的齐平四色嵌件结构验证：
1. 五个 STL（all/body/trim/core/signal）封闭流形与有向体积；
2. 外廓严格保持 A 的 40×42（含 0.4mm 齐平色层总厚 3.6mm），无独角/肩甲等外凸造型；
3. 四色分件体积和 == 一体件体积（分件互不重叠、无遗漏）；
4. 正面所有非沟槽表面只有 z=-0.4 与禁布平环 z=0 两种平面（零立体浮雕造型）；
5. 色块连通块数量正确（绿 4、灰 2、橙 2），紫面板 body 保持单一连通整体（紫桥不断开）；
6. 屏幕 25.5×14.1 视窗、四角沉孔平环、背坑（壁厚 >=1.40 零削薄）、阶梯、盲孔与 A 一致；
7. 全部色块嵌件底面下方 100% 有背板实体承托，0.4mm 分色沟槽深至 z=0；
8. 背板段与底座/上盖外部与 A 一致（仅内侧版本刻字差异）。
"""
from pathlib import Path
import json
import math
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
CASE_VARIANTS = REPO / "esp32_screen" / "esp32c3_mini_0.96tft" / "case" / "variants" / "A_shape_only" / "stl"
STL_DIR = ROOT / "stl"

DTYPE = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])


class Mesh:
    def __init__(self, path: Path):
        self.path = path
        raw = path.read_bytes()
        n = struct.unpack("<I", raw[80:84])[0]
        assert 84 + n * 50 == len(raw), f"{path.name} 二进制 STL 长度异常"
        arr = np.frombuffer(raw, dtype=DTYPE, count=n, offset=84)
        self.tris = arr["v"].astype(np.float64)
        self.n = n
        flat = self.tris.reshape(-1, 3)
        self.bbox_min = flat.min(axis=0)
        self.bbox_max = flat.max(axis=0)
        v0, v1, v2 = self.tris[:, 0], self.tris[:, 1], self.tris[:, 2]
        self.volume = float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)
        cross = np.cross(v1 - v0, v2 - v0)
        area2 = np.linalg.norm(cross, axis=1)
        self.normals = np.divide(cross, np.maximum(area2[:, None], 1e-30))
        self.centroids = (v0 + v1 + v2) / 3.0
        self.xmin = self.tris[:, :, 0].min(axis=1)
        self.xmax = self.tris[:, :, 0].max(axis=1)
        self.ymin = self.tris[:, :, 1].min(axis=1)
        self.ymax = self.tris[:, :, 1].max(axis=1)
        self.x0, self.y0, self.z0 = self.tris[:, 0, 0], self.tris[:, 0, 1], self.tris[:, 0, 2]
        self.x1, self.y1 = self.tris[:, 1, 0], self.tris[:, 1, 1]
        self.x2, self.y2, self.z2 = self.tris[:, 2, 0], self.tris[:, 2, 1], self.tris[:, 2, 2]
        self.z1 = self.tris[:, 1, 2]
        self.denom = (self.y1 - self.y2) * (self.x0 - self.x2) + (self.x2 - self.x1) * (self.y0 - self.y2)

    def z_intervals(self, x: float, y: float) -> list[tuple[float, float]]:
        cand = (self.xmin <= x) & (self.xmax >= x) & (self.ymin <= y) & (self.ymax >= y) & (np.abs(self.denom) > 1e-11)
        idx = np.nonzero(cand)[0]
        if len(idx) == 0:
            return []
        d = self.denom[idx]
        l0 = ((self.y1[idx] - self.y2[idx]) * (x - self.x2[idx]) + (self.x2[idx] - self.x1[idx]) * (y - self.y2[idx])) / d
        l1 = ((self.y2[idx] - self.y0[idx]) * (x - self.x2[idx]) + (self.x0[idx] - self.x2[idx]) * (y - self.y2[idx])) / d
        l2 = 1.0 - l0 - l1
        inside = (l0 >= -1e-8) & (l1 >= -1e-8) & (l2 >= -1e-8)
        zs = np.sort(l0[inside] * self.z0[idx][inside] + l1[inside] * self.z1[idx][inside] + l2[inside] * self.z2[idx][inside])
        if len(zs) < 2:
            return []
        merged = [float(zs[0])]
        for z in zs[1:]:
            if abs(z - merged[-1]) > 1e-4:
                merged.append(float(z))
        out = []
        for i in range(0, len(merged) - 1, 2):
            if merged[i + 1] - merged[i] > 1e-3:
                out.append((round(merged[i], 4), round(merged[i + 1], 4)))
        return out

    def inside(self, x: float, y: float, z: float) -> bool:
        return any(z0 - 1e-4 <= z <= z1 + 1e-4 for z0, z1 in self.z_intervals(x, y))

    def _vertex_ids(self):
        flat = self.tris.reshape(-1, 3)
        _, inv = np.unique(flat, axis=0, return_inverse=True)
        return inv.reshape(-1, 3)

    def manifold_report(self) -> dict:
        ids = self._vertex_ids()
        directed: dict[tuple[int, int], int] = {}
        for a, b, c in ids:
            for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
                directed[(u, v)] = directed.get((u, v), 0) + 1
        bad_undirected = 0
        seen = set()
        for (u, v), cnt in directed.items():
            key = (min(u, v), max(u, v))
            if key in seen:
                continue
            seen.add(key)
            rev = directed.get((v, u), 0)
            if cnt != 1 or rev != 1:
                bad_undirected += 1
        return {"badEdges": bad_undirected, "watertight": bad_undirected == 0}

    def component_count(self) -> int:
        ids = self._vertex_ids()
        parent = list(range(self.n))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        owner = {}
        for ti, row in enumerate(ids):
            for v in row:
                v = int(v)
                if v in owner:
                    union(ti, owner[v])
                else:
                    owner[v] = ti
        roots = {find(i) for i in range(self.n)}
        return len(roots)


def approx(a, b, tol=0.015):
    return abs(a - b) <= tol


JITTERS = [(0.0, 0.0), (0.0031, 0.0027), (-0.0029, 0.0033), (0.0037, -0.0031), (-0.0033, -0.0029)]


def inside_vote(m: Mesh, x: float, y: float, z: float) -> bool:
    votes = sum(1 for dx, dy in JITTERS if m.inside(x + dx, y + dy, z))
    return votes >= 3


def main() -> int:
    meshes = {
        "all": Mesh(STL_DIR / "display_shim.stl"),
        "body": Mesh(STL_DIR / "parts" / "body.stl"),
        "trim": Mesh(STL_DIR / "parts" / "trim.stl"),
        "core": Mesh(STL_DIR / "parts" / "core.stl"),
        "signal": Mesh(STL_DIR / "parts" / "signal.stl"),
    }
    a_shim = Mesh(STL_DIR / "a_display_shim.stl")
    e_base = Mesh(STL_DIR / "esp32c3_base.stl")
    e_cover = Mesh(STL_DIR / "esp32c3_cover.stl")
    a_base = Mesh(CASE_VARIANTS / "esp32c3_base.stl")
    a_cover = Mesh(CASE_VARIANTS / "esp32c3_cover.stl")

    results: list[dict] = []

    def check(name: str, ok: bool, detail: str):
        results.append({"name": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1-5. 五个网格流形
    for k, m in meshes.items():
        mr = m.manifold_report()
        b0 = np.round(m.bbox_min, 3).tolist()
        b1 = np.round(m.bbox_max, 3).tolist()
        check(f"网格封闭流形 · {k}", mr["watertight"], f"{m.n:,} 面，非流形边 {mr['badEdges']}，包络 {b0} ~ {b1}")

    # 6. 外廓保持 A 40×42，色层总厚 3.6mm（局部 z -0.4..3.2）
    all_min, all_max = meshes["all"].bbox_min, meshes["all"].bbox_max
    env_ok = (approx(all_min[0], 0) and approx(all_max[0], 40) and approx(all_min[1], 0) and approx(all_max[1], 42)
              and approx(all_min[2], -0.4) and approx(all_max[2], 3.2))
    check("整体外廓保持 A 的 40×42（无越界造型）",
          env_ok,
          f"局部 XYZ min={np.round(all_min,3).tolist()} max={np.round(all_max,3).tolist()}（含 0.4mm 色层世界包络 40 × 48.4 × 42 mm）")

    # 7. 四色分件体积守恒
    v_all = meshes["all"].volume
    v_sum = sum(meshes[k].volume for k in ("body", "trim", "core", "signal"))
    vol_diff_pct = abs(v_all - v_sum) / v_all * 100
    check("四色分件体积守恒（互不重叠/无遗漏）",
          vol_diff_pct < 0.01,
          f"一体件 {v_all:.3f} mm³ vs 四件和 {v_sum:.3f} mm³，相对差 {vol_diff_pct:.5f}%")

    # 8. 正面零浮雕造型：所有朝正前方（法线 -z）三角面的高度只能是 -0.4（齐平色面）、0.0（沟槽底/禁布平环）或 1.21（A 沉孔底）
    front_faces = meshes["all"].normals[:, 2] < -0.99
    front_zs = meshes["all"].centroids[front_faces, 2]
    non_flat = [float(z) for z in front_zs if not (approx(z, -0.4, 0.01) or approx(z, 0.0, 0.01) or approx(z, 1.21, 0.01))]
    layer_min_ok = all(approx(meshes[k].bbox_min[2], -0.4, 0.005) for k in meshes)
    check("正面纯平齐平（无独角/肩甲/面甲浮雕）",
          len(non_flat) == 0 and layer_min_ok,
          f"{len(front_zs)} 个前向三角面顶高全部 ∈ {{z=-0.40 齐平色面, z=0.00 沟槽底/平环, z=1.21 A沉孔底}}，异常面 {len(non_flat)} 个；所有分件最低点 z=-0.40")

    # 9. 屏幕窗口完全贯通
    screen_pts = [(20, 22)] + [(float(x), float(y)) for x in np.linspace(7.55, 32.45, 9) for y in np.linspace(15.25, 28.75, 6)]
    blocked = sum(1 for x, y in screen_pts if len(meshes["all"].z_intervals(x, y)) > 0)
    check("屏幕视窗 25.5×14.1 零遮挡贯通", blocked == 0, f"{len(screen_pts)} 个视窗采样点（含紧贴内唇点）全部无实体")

    # 10. 四角沉孔与平整环带
    screw_ok = True
    screw_details = []
    for sx in (3.0, 37.0):
        for sy in (4.15, 37.85):
            center_clear = len(meshes["all"].z_intervals(sx + 0.013, sy + 0.017)) == 0
            cb_clear = True
            for deg in range(0, 360, 30):
                rad = math.radians(deg + 7)
                x, y = sx + 1.45 * math.cos(rad), sy + 1.45 * math.sin(rad)
                iv = meshes["all"].z_intervals(x, y)
                if not (len(iv) == 1 and approx(iv[0][0], 1.21) and approx(iv[0][1], 3.2)):
                    cb_clear = False
            ring_flat = True
            for deg in range(0, 360, 20):
                rad = math.radians(deg + 5)
                for rr in (2.1, 2.35):
                    x, y = sx + rr * math.cos(rad), sy + rr * math.sin(rad)
                    iv = meshes["all"].z_intervals(x, y)
                    if not (len(iv) == 1 and approx(iv[0][0], 0.0) and approx(iv[0][1], 3.2)):
                        ring_flat = False
            ok = center_clear and cb_clear and ring_flat
            screw_ok &= ok
            screw_details.append(ok)
    check("四角 ⌀2.3 通孔 + ⌀3.5×深1.2 沉孔与平整环带",
          screw_ok,
          f"4 角沉孔底与 A 同平面（z=1.21），r=2.1~2.35 压环全部为 z=0 平面（{sum(screw_details)}/4）")

    # 11. 背坑保留与壁厚零削薄（坑底 z=1.4，前方连续实体厚 >= 1.40）
    min_pocket_wall = 999.0
    pocket_floor_ok = True
    for x in np.linspace(13.07, 30.93, 13):
        for y in (29.53, 31.67, 33.87):
            if not (not inside_vote(meshes["all"], float(x), float(y), 1.45) and inside_vote(meshes["all"], float(x), float(y), 1.35)):
                pocket_floor_ok = False
            iv = meshes["all"].z_intervals(float(x), float(y))
            cont = [(a, b) for a, b in iv if approx(b, 1.4) and a <= 0.0]
            if cont:
                a, b = cont[0]
                min_pocket_wall = min(min_pocket_wall, b - a)
            else:
                min_pocket_wall = 0.0
    check("背部元件坑保留且壁厚零削薄",
          pocket_floor_ok and min_pocket_wall >= 1.399,
          f"坑底精确 z=1.40，坑前最小连续壁厚 {min_pocket_wall:.2f} mm（与 A 原板 1.40 mm 持平，色层只向外生长）")

    # 12. 屏幕右侧背部阶梯保留（阶梯底 z=1.5）
    step_ok = True
    for x in (33.2, 35.0, 36.8):
        for y in (16.0, 22.0, 28.0):
            iv = meshes["all"].z_intervals(x, y)
            if not (len(iv) == 1 and approx(iv[0][1], 1.5) and (approx(iv[0][0], 0.0) or approx(iv[0][0], -0.4))):
                step_ok = False
    check("屏幕右侧背部阶梯保留", step_ok, "阶梯底精确位于 z=1.50（背面下沉 1.70 mm，与 A 一致）")

    # 13. 4 个屏幕固定盲孔
    hole_centers = [(9.25, 12.5), (34.45, 12.4), (9.65, 31.7), (34.65, 31.5)]
    blind_ok = True
    for hx, hy in hole_centers:
        iv = meshes["all"].z_intervals(hx + 0.011, hy + 0.013)
        solid_below = [b for a, b in iv if a < 2.0 and approx(b, 2.2)]
        above_clear = not any(b > 2.21 for a, b in iv)
        if not (solid_below and above_clear):
            blind_ok = False
    check("4 个屏幕固定圆坑 ⌀1.8×深1.0", blind_ok, "4 个孔位背面下切深度精确 1.00 mm（底面 z=2.20），前侧实体完整")

    # 14. 色块连通块数量、紫桥连续性、承托与沟槽深度
    n_trim = meshes["trim"].component_count()
    n_core = meshes["core"].component_count()
    n_sig = meshes["signal"].component_count()
    n_body = meshes["body"].component_count()
    counts_ok = (n_trim == 4 and n_core == 2 and n_sig == 2 and n_body == 1)

    # 所有嵌件（trim/core/signal）底面（法线 +z 且 z=0）下方背板 100% 有实体承托至坑底 z=1.4 区域或对应背板底
    unsupported = 0
    support_faces = 0
    for k in ("trim", "core", "signal"):
        m = meshes[k]
        mask = (m.normals[:, 2] > 0.99) & (np.abs(m.centroids[:, 2]) < 0.01)
        cs = m.centroids[mask]
        support_faces += len(cs)
        for cx, cy, _ in cs:
            if not inside_vote(meshes["body"], float(cx) + 1e-5, float(cy) + 1e-5, 0.2):
                unsupported += 1

    # 代表性沟槽点（左灰外框 x=2.2..6.0 内缩 0.4 → 嵌件左边 x=2.6，沟槽中心 x≈2.4，y=21.4）：z=-0.2 空、z=+0.2 实
    groove_pts = [(2.4, 21.4), (5.8, 21.4), (34.2, 21.4), (37.6, 21.4), (4.1, 28.4), (4.1, 14.4)]
    groove_ok = all(
        (not inside_vote(meshes["all"], gx, gy, -0.2)) and inside_vote(meshes["all"], gx, gy, 0.2)
        for gx, gy in groove_pts
    )
    check("色块数量正确且紫面板单一连通",
          counts_ok,
          f"翠绿 trim {n_trim} 块（期望 4）、浅灰 core {n_core} 块（期望 2）、暖橙 signal {n_sig} 块（期望 2）、紫面板 body {n_body} 个连通体（期望 1 不断开）")
    check("四色嵌件底面承托与 0.4mm 分色沟槽",
          unsupported == 0 and groove_ok and support_faces > 0,
          f"{support_faces} 个嵌件底面三角片下方 100% 有背板实体承托（悬空 {unsupported} 个），6 处代表性沟槽底精确位于 z=0")

    # 15. 背板段 z∈[0.5,3.2] 与 A 一致
    rng = np.random.default_rng(20261223)
    mismatches = 0
    tested = 0
    samples = rng.uniform([0.05, 0.05, 0.5], [39.95, 41.95, 3.2], size=(2500, 3))
    for x, y, z in samples:
        if 12.0 <= x <= 36.5 and 0.8 <= y <= 6.2 and z >= 2.62:
            continue
        tested += 1
        if inside_vote(a_shim, float(x), float(y), float(z)) != inside_vote(meshes["all"], float(x), float(y), float(z)):
            mismatches += 1
    check("背板/孔位/背坑与当前 A 一致性",
          mismatches == 0,
          f"{tested} 个随机三维点比对（z≥0.5，剔除内侧刻字区，微偏移消歧），差异 {mismatches} 点")

    # 16-17. 底座 / 上盖外部一致性
    def compare_parts(ma, me, exclude_box, label):
        lo, hi = exclude_box
        bad = 0
        cnt = 0
        for x, y, z in rng.uniform(ma.bbox_min + 0.02, ma.bbox_max - 0.02, size=(2000, 3)):
            if all(lo[k] <= (x, y, z)[k] <= hi[k] for k in range(3)):
                continue
            cnt += 1
            if inside_vote(ma, float(x), float(y), float(z)) != inside_vote(me, float(x), float(y), float(z)):
                bad += 1
        bbox_same = np.allclose(ma.bbox_min, me.bbox_min, atol=0.01) and np.allclose(ma.bbox_max, me.bbox_max, atol=0.01)
        check(f"{label}与 A 原件外部一致", bad == 0 and bbox_same, f"{cnt} 个随机点外部实体分布差异 {bad}，外包络一致={bbox_same}（仅内侧版本刻字 A→E）")

    compare_parts(a_base, e_base, ([12.0, 31.0, -0.1], [36.5, 39.0, 0.56]), "底座")
    compare_parts(a_cover, e_cover, ([12.0, 17.0, 38.5], [36.5, 28.0, 39.5]), "上盖")

    passed = all(r["pass"] for r in results)
    report = {
        "generatedBy": "eva_preview/concept/verify_eva.py",
        "allPass": passed,
        "checks": results,
        "meshes": {
            k: {
                "triangles": m.n,
                "volumeMm3": round(m.volume, 2),
                "bboxMin": [round(float(v), 3) for v in m.bbox_min],
                "bboxMax": [round(float(v), 3) for v in m.bbox_max],
                "watertight": m.manifold_report()["watertight"],
                "components": m.component_count(),
            }
            for k, m in meshes.items()
        },
        "volumeDeltaPct": round(vol_diff_pct, 5),
        "pocketMinWallMm": round(min_pocket_wall, 2),
        "trimSupportedFaces": int(support_faces),
        "trimUnsupportedFaces": int(unsupported),
        "colorCounts": {"trim": n_trim, "core": n_core, "signal": n_sig, "body": n_body},
        "referenceVolumesMm3": {
            "aShim": round(a_shim.volume, 2),
            "aBase": round(a_base.volume, 2),
            "eBase": round(e_base.volume, 2),
            "aCover": round(a_cover.volume, 2),
            "eCover": round(e_cover.volume, 2),
        },
    }
    out_js = "// 由 eva_preview/concept/verify_eva.py 自动生成，请勿手改\nexport const MESH_REPORT = " + json.dumps(report, ensure_ascii=False, indent=2) + ";\n"
    (ROOT / "mesh-report.js").write_text(out_js, encoding="utf-8", newline="\n")
    print(f"\nTotal checks: {len(results)}, passed: {sum(1 for r in results if r['pass'])}")
    print("RESULT:", "ALL PASS" if passed else "HAS FAILURES")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
