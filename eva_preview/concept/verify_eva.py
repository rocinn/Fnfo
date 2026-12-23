"""E-01 概念前面板与 A 结构一致性数值校验（只读 STL，输出 mesh-report.js）。

检查项：
1. 二进制 STL 封闭流形（每条无向边恰好一正一反各一次）与有向体积；
2. 四色分件体积和 == 一体件体积（证明分色网格互不重叠、无遗漏）；
3. 屏幕 25.5×14.1 贯通无遮挡、四角 ⌀2.3 通孔 + ⌀3.5×1.2 沉孔、沉孔外平整环带；
4. 背部元件坑、右侧屏幕阶梯、4 个屏幕盲孔位置与深度保持 A 参数；
5. 每一片荧光绿 trim 底面下方都有连续紫甲/背板实体承托（无悬空换色层）；
6. z∈[0.5,3.2] 背板区域内，E-01 与 A 原前面板实体分布一致（仅内侧版本刻字差异除外）；
7. E 版底座/上盖与 A 原件在外部几何完全一致（仅内侧版本刻字区域除外）。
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
        # XY 包围盒（供竖直射线快速筛选）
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

    def manifold_report(self) -> dict:
        flat = self.tris.reshape(-1, 3)
        _, inv = np.unique(flat, axis=0, return_inverse=True)
        ids = inv.reshape(-1, 3)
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


def approx(a, b, tol=0.015):
    return abs(a - b) <= tol


def main() -> int:
    meshes = {
        "all": Mesh(STL_DIR / "display_shim.stl"),
        "body": Mesh(STL_DIR / "parts" / "body.stl"),
        "trim": Mesh(STL_DIR / "parts" / "trim.stl"),
        "signal": Mesh(STL_DIR / "parts" / "signal.stl"),
        "core": Mesh(STL_DIR / "parts" / "core.stl"),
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

    # 1. 流形与包络
    for k, m in meshes.items():
        mr = m.manifold_report()
        b0 = np.round(m.bbox_min, 3).tolist()
        b1 = np.round(m.bbox_max, 3).tolist()
        check(f"网格封闭流形 · {k}", mr["watertight"], f"{m.n:,} 面，非流形边 {mr['badEdges']}，包络 {b0} ~ {b1}")
    all_min, all_max = meshes["all"].bbox_min, meshes["all"].bbox_max
    check(
        "整体外廓不越出 A 的 40×42",
        approx(all_min[0], 0) and approx(all_max[0], 40) and approx(all_min[1], 0) and approx(all_max[1], 42) and approx(all_min[2], -1.6) and approx(all_max[2], 3.2),
        f"局部 XYZ min={np.round(all_min,3).tolist()} max={np.round(all_max,3).tolist()}（装配世界包络 40 × 49.6 × 42 mm）",
    )

    # 2. 体积守恒
    v_all = meshes["all"].volume
    v_sum = sum(meshes[k].volume for k in ("body", "trim", "signal", "core"))
    vol_diff_pct = abs(v_all - v_sum) / v_all * 100
    check(
        "四色分件体积守恒（无重叠/无遗漏）",
        vol_diff_pct < 0.01,
        f"一体件 {v_all:.3f} mm³ vs 四件和 {v_sum:.3f} mm³，相对差 {vol_diff_pct:.5f}%",
    )

    # 3. 屏幕窗口完全贯通
    rng = np.random.default_rng(20261223)
    screen_pts = [(20, 22)] + [(float(x), float(y)) for x in np.linspace(7.55, 32.45, 9) for y in np.linspace(15.25, 28.75, 6)]
    blocked = sum(1 for x, y in screen_pts if len(meshes["all"].z_intervals(x, y)) > 0)
    check("屏幕视窗 25.5×14.1 零遮挡贯通", blocked == 0, f"{len(screen_pts)} 个视窗采样点（含紧贴内唇点）全部无实体")

    # 四角螺丝：通孔、沉孔底 z=1.2、沉孔外平整环带 z=0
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
                # 实体只能从 z=1.21 开始（与 A 刀具底面 z=-0.01+1.22 同平面）
                if not (len(iv) == 1 and approx(iv[0][0], 1.21) and approx(iv[0][1], 3.2)):
                    cb_clear = False
            ring_flat = True
            for deg in range(0, 360, 20):
                rad = math.radians(deg + 5)
                x, y = sx + 2.1 * math.cos(rad), sy + 2.1 * math.sin(rad)
                iv = meshes["all"].z_intervals(x, y)
                if not (len(iv) == 1 and approx(iv[0][0], 0.0) and approx(iv[0][1], 3.2)):
                    ring_flat = False
            ok = center_clear and cb_clear and ring_flat
            screw_ok &= ok
            screw_details.append(ok)
    check("四角 ⌀2.3 通孔 + ⌀3.5×深1.2 沉孔与平整环带", screw_ok, f"4 角沉孔底与 A 同平面（z=1.21），沉孔外 r=2.1 环带全部为 z=0 平面（{sum(screw_details)}/4）")

    # 4. 背坑 / 阶梯 / 屏幕盲孔深度
    min_pocket_wall = 999.0
    pocket_floor_ok = True
    for x in np.linspace(13.0, 31.0, 9):
        for y in (29.5, 31.7, 33.9):
            iv = meshes["all"].z_intervals(float(x), float(y))
            if not iv:
                pocket_floor_ok = False
                continue
            top_iv = max(iv, key=lambda t: t[1])
            if not approx(top_iv[1], 1.4):
                pocket_floor_ok = False
            # 从实体最低点到背坑底 z=1.4 的连续实体厚度
            low_iv = min(iv, key=lambda t: t[0])
            continuous = any(a <= low_iv[0] + 1e-4 and b >= 1.4 - 1e-4 for a, b in iv)
            # 取与顶面相连的区间
            connected = [a for a, b in iv if approx(b, 1.4)]
            if connected and continuous:
                min_pocket_wall = min(min_pocket_wall, 1.4 - min(connected))
            else:
                min_pocket_wall = min(min_pocket_wall, 1.4 - top_iv[0])
    step_ok = True
    for x in (33.2, 35.0, 36.8):
        for y in (16.0, 22.0, 28.0):
            iv = meshes["all"].z_intervals(x, y)
            if not (len(iv) == 1 and approx(iv[0][0], 0.0, 0.02) and approx(iv[0][1], 1.5)):
                # 局部可能有正面装甲浮雕（该 x,y 处紫甲 1.2mm -> min z=-1.2）
                if not (len(iv) == 1 and iv[0][1] == 1.5 and iv[0][0] <= 0.0):
                    step_ok = False
    hole_centers = [(9.25, 12.5), (34.45, 12.4), (9.65, 31.7), (34.65, 31.5)]
    blind_ok = True
    for hx, hy in hole_centers:
        # 圆坑中心略微偏离圆周边，沿 z 在 [2.2,3.2] 为空，z<2.2 有实体
        iv = meshes["all"].z_intervals(hx + 0.011, hy + 0.013)
        solid_below = [b for a, b in iv if a < 2.0 and approx(b, 2.2)]
        above_clear = not any(b > 2.21 for a, b in iv)
        if not (solid_below and above_clear):
            blind_ok = False
    check("背部元件坑与剩余壁厚", pocket_floor_ok and min_pocket_wall >= 2.0, f"坑底精确 z=1.40，坑前最小连续壁厚 {min_pocket_wall:.2f} mm（A 原板仅 1.40 mm）")
    check("屏幕右侧背部阶梯保留", step_ok, "阶梯底精确位于 z=1.50（背面下沉 1.70 mm，与 A 一致）")
    check("4 个屏幕固定圆坑 ⌀1.8×深1.0", blind_ok, "4 个孔位背面下切深度精确 1.00 mm（底面 z=2.20），前侧实体完整")

    # 5. trim 与紫甲贴合面 100% 支撑检查（trim 的最大 z=-1.2 面即贴合面，外法线 +Z）
    trim_m, body_m = meshes["trim"], meshes["body"]
    bottom_mask = (trim_m.normals[:, 2] > 0.99) & (np.abs(trim_m.centroids[:, 2] + 1.2) < 0.02)
    tris_c = trim_m.centroids[bottom_mask]
    assert len(tris_c) > 0, "未找到 trim 贴合面"
    unsupported = 0
    min_pillar = 999.0
    for cx, cy, _ in tris_c:
        # 在 z=-1.17（紫甲顶面下 0.03mm）必须有实体，且连续连接至 z=1.4
        iv = body_m.z_intervals(float(cx) + 1e-6, float(cy) + 1e-6)
        ok = any(a <= -1.17 <= b and b >= 1.39 for a, b in iv)
        if not ok:
            unsupported += 1
        else:
            support_iv = [b - a for a, b in iv if a <= -1.17 <= b][0]
            min_pillar = min(min_pillar, support_iv)
    check("荧光绿顶甲 100% 下层实体承托（免悬空/免支撑）", unsupported == 0, f"trim 共 {len(tris_c)} 个贴合面三角形全部落在连续紫甲实体上，悬空面 {unsupported} 个")

    # 对擦边退化射线做 5 点微偏移多数表决（半径 0.004mm，远小于最小 0.45mm 特征）
    JITTERS = [(0.0, 0.0), (0.0031, 0.0027), (-0.0029, 0.0033), (0.0037, -0.0031), (-0.0033, -0.0029)]

    def inside_vote(m: Mesh, x: float, y: float, z: float) -> bool:
        votes = sum(1 for dx, dy in JITTERS if m.inside(x + dx, y + dy, z))
        return votes >= 3

    # 6. 与 A 前面板背板段 z∈[0.5,3.2] 一致性（排除内侧 rocinn / A vs E 版本刻字盒）
    mismatches = 0
    tested = 0
    samples = rng.uniform([0.05, 0.05, 0.5], [39.95, 41.95, 3.2], size=(2500, 3))
    for x, y, z in samples:
        if 12.0 <= x <= 36.5 and 0.8 <= y <= 6.2 and z >= 2.62:
            continue  # 内侧文字区（A vs E）
        tested += 1
        if inside_vote(a_shim, float(x), float(y), float(z)) != inside_vote(meshes["all"], float(x), float(y), float(z)):
            mismatches += 1
    check("背板/孔位/背坑与当前 A 一致性", mismatches == 0, f"{tested} 个随机三维点比对（z≥0.5，剔除内侧刻字区，微偏移消歧），差异 {mismatches} 点")

    # 7. 底座 / 上盖外部一致性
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
            }
            for k, m in meshes.items()
        },
        "volumeDeltaPct": round(vol_diff_pct, 5),
        "pocketMinWallMm": round(min_pocket_wall, 2),
        "trimSupportedFaces": int(len(tris_c)),
        "trimUnsupportedFaces": int(unsupported),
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
    print("\nRESULT:", "ALL PASS" if passed else "HAS FAILURES")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
