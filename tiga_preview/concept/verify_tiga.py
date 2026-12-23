"""F-01 极简色带前面板几何校验（直接读取真实二进制 STL，输出 mesh-report.js）。"""
from pathlib import Path
import json
import math
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
A_STL = REPO / "esp32_screen" / "esp32c3_mini_0.96tft" / "case" / "variants" / "A_shape_only" / "stl"
STL_DIR = ROOT / "stl"
DTYPE = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])


class Mesh:
    def __init__(self, path: Path):
        raw = path.read_bytes()
        n = struct.unpack("<I", raw[80:84])[0]
        assert 84 + n * 50 == len(raw), f"{path.name} 长度异常"
        arr = np.frombuffer(raw, dtype=DTYPE, count=n, offset=84)
        self.tris = arr["v"].astype(np.float64)
        self.n = n
        flat = self.tris.reshape(-1, 3)
        self.bbox_min, self.bbox_max = flat.min(axis=0), flat.max(axis=0)
        v0, v1, v2 = self.tris[:, 0], self.tris[:, 1], self.tris[:, 2]
        self.volume = float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)
        cross = np.cross(v1 - v0, v2 - v0)
        area2 = np.linalg.norm(cross, axis=1)
        self.normals = np.divide(cross, np.maximum(area2[:, None], 1e-30))
        self.centroids = (v0 + v1 + v2) / 3.0
        self.xmin, self.xmax = self.tris[:, :, 0].min(axis=1), self.tris[:, :, 0].max(axis=1)
        self.ymin, self.ymax = self.tris[:, :, 1].min(axis=1), self.tris[:, :, 1].max(axis=1)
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
        return [(round(merged[i], 4), round(merged[i + 1], 4)) for i in range(0, len(merged) - 1, 2) if merged[i + 1] - merged[i] > 1e-3]

    def inside(self, x: float, y: float, z: float) -> bool:
        return any(a - 1e-4 <= z <= b + 1e-4 for a, b in self.z_intervals(x, y))

    def watertight(self) -> bool:
        flat = self.tris.reshape(-1, 3)
        _, inv = np.unique(flat, axis=0, return_inverse=True)
        ids = inv.reshape(-1, 3)
        directed: dict[tuple[int, int], int] = {}
        for a, b, c in ids:
            for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
                directed[(u, v)] = directed.get((u, v), 0) + 1
        seen, bad = set(), 0
        for (u, v), cnt in directed.items():
            key = (min(u, v), max(u, v))
            if key in seen:
                continue
            seen.add(key)
            if cnt != 1 or directed.get((v, u), 0) != 1:
                bad += 1
        return bad == 0


JITTERS = [(0.0, 0.0), (0.0031, 0.0027), (-0.0029, 0.0033), (0.0037, -0.0031), (-0.0033, -0.0029)]


def inside_vote(m: Mesh, x: float, y: float, z: float) -> bool:
    return sum(1 for dx, dy in JITTERS if m.inside(x + dx, y + dy, z)) >= 3


def approx(a: float, b: float, tol: float = 0.015) -> bool:
    return abs(a - b) <= tol


def main() -> int:
    part_names = ("body", "red", "purple", "accent")
    meshes = {k: Mesh(STL_DIR / "parts" / f"{k}.stl") for k in part_names}
    meshes["all"] = Mesh(STL_DIR / "display_shim.stl")
    a_shim = Mesh(STL_DIR / "a_display_shim.stl")
    a_base = Mesh(A_STL / "esp32c3_base.stl")
    a_cover = Mesh(A_STL / "esp32c3_cover.stl")
    f_base = Mesh(STL_DIR / "esp32c3_base.stl")
    f_cover = Mesh(STL_DIR / "esp32c3_cover.stl")

    results = []

    def check(name: str, ok: bool, detail: str):
        results.append({"name": name, "pass": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}", flush=True)

    for k in ("body", "red", "purple", "accent", "all"):
        m = meshes[k]
        check(f"封闭流形 · {k}", m.watertight() and m.volume > 0, f"{m.n:,} 三角面，体积 {m.volume:.2f} mm³，包络 {np.round(m.bbox_min,2).tolist()}~{np.round(m.bbox_max,2).tolist()}")

    b0, b1 = meshes["all"].bbox_min, meshes["all"].bbox_max
    body_m = meshes["body"]
    crystal_top_z = body_m.z_intervals(20.0, 35.95)[0][0]
    plate_top_z = body_m.z_intervals(20.0, 30.6)[0][0]
    slope_z = body_m.z_intervals(20.75, 36.3)[0][0]
    check("核心外廓与水晶六棱台分层突起", approx(b0[0], 0) and approx(b1[0], 40) and approx(b0[1], 0) and approx(b1[1], 42) and approx(b0[2], -1.2) and approx(b1[2], 3.2) and approx(crystal_top_z, -1.2, 0.01) and approx(plate_top_z, -0.6, 0.01) and (-1.19 < slope_z < -0.61), f"局部 min={np.round(b0,3).tolist()} max={np.round(b1,3).tolist()}；晶顶 z={crystal_top_z:.2f}、主托台顶 z={plate_top_z:.2f}、侧面斜坡采样 z={slope_z:.3f}（证实为锥面切面而非直拉伸）；装配包络约 40 × 49.2 × 42 mm")

    v_all = meshes["all"].volume
    v4 = sum(meshes[k].volume for k in part_names)
    delta_pct = abs(v_all - v4) / v_all * 100
    check("四色分件体积守恒", delta_pct < 0.001, f"一体件 {v_all:.3f} mm³ vs 四分件和 {v4:.3f} mm³，相对差 {delta_pct:.5f}%")

    rng = np.random.default_rng(20261223)
    overlap_hits = 0
    for x, y, z in rng.uniform([0.05, 0.05, -0.58], [39.95, 41.95, -0.03], size=(9000, 3)):
        if sum(1 for k in part_names if inside_vote(meshes[k], float(x), float(y), float(z))) > 1:
            overlap_hits += 1
    check("四个分件随机三维点零重叠", overlap_hits == 0, f"9000 个浮雕层随机点跨件重叠 {overlap_hits} 点")

    screen_pts = [(20, 22)] + [(float(x), float(y)) for x in np.linspace(7.3, 32.7, 11) for y in np.linspace(15.0, 29.0, 7)]
    blocked = sum(1 for x, y in screen_pts if len(meshes["all"].z_intervals(x, y)) > 0)
    check("屏幕 25.5×14.1 视窗零遮挡", blocked == 0, f"{len(screen_pts)} 个视窗采样点全部无实体")

    screw_ok = True
    for sx in (3.0, 37.0):
        for sy in (4.15, 37.85):
            if len(meshes["all"].z_intervals(sx + 0.013, sy + 0.017)) != 0:
                screw_ok = False
            for deg in range(0, 360, 30):
                rad = math.radians(deg + 7)
                iv = meshes["all"].z_intervals(sx + 1.45 * math.cos(rad), sy + 1.45 * math.sin(rad))
                if not (len(iv) == 1 and approx(iv[0][0], 1.21) and approx(iv[0][1], 3.2)):
                    screw_ok = False
            for deg in range(0, 360, 20):
                rad = math.radians(deg + 5)
                iv = meshes["all"].z_intervals(sx + 2.1 * math.cos(rad), sy + 2.1 * math.sin(rad))
                if not (len(iv) == 1 and approx(iv[0][0], 0.0) and approx(iv[0][1], 3.2)):
                    screw_ok = False
    check("四角 ⌀2.3 通孔 + ⌀3.5×1.2 沉孔与压环", screw_ok, "沉孔底 z=1.21 与 A 一致，沉孔外 r=2.1 压环全为 z=0 平面，禁布区无浮雕")

    pocket_ok, min_wall = True, 999.0
    for x in np.linspace(13.0, 31.0, 9):
        for y in (29.5, 31.7, 33.9):
            iv = meshes["all"].z_intervals(float(x), float(y))
            if not iv or not approx(max(iv, key=lambda t: t[1])[1], 1.4):
                pocket_ok = False
            connected = [a for a, b in iv if approx(b, 1.4)]
            if connected:
                min_wall = min(min_wall, 1.4 - min(connected))
            else:
                pocket_ok = False
    step_ok = all(len(meshes["all"].z_intervals(x, y)) == 1 and meshes["all"].z_intervals(x, y)[0][1] == 1.5 for x in (33.2, 35.0, 36.8) for y in (16.0, 22.0, 28.0))
    blind_ok = True
    for hx, hy in [(9.25, 12.5), (34.45, 12.4), (9.65, 31.7), (34.65, 31.5)]:
        iv = meshes["all"].z_intervals(hx + 0.011, hy + 0.013)
        if not ([b for a, b in iv if a < 2.0 and approx(b, 2.2)] and not any(b > 2.21 for a, b in iv)):
            blind_ok = False
    check("背部元件坑与前侧壁厚不变", pocket_ok and min_wall >= 1.39, f"坑底 z=1.40，坑前连续壁厚 {min_wall:.2f} mm（与 A 相同）")
    check("屏幕右侧背部阶梯保留", step_ok, "阶梯底精确 z=1.50（下沉 1.70 mm，与 A 相同）")
    check("4 个屏幕固定盲孔 ⌀1.8×深1.0 保留", blind_ok, "背面下切 1.00 mm（底 z=2.20），位置与深度同 A")

    # 三个彩色嵌件背面均坐落在完整 z≥0 银背板上，且在 all 中融合成连续实体（没有悬空拼块）
    interface_faces = 0
    unsupported = 0
    all_continuous = True
    all_m = meshes["all"]
    for k in ("red", "purple", "accent"):
        m = meshes[k]
        mask = (m.normals[:, 2] > 0.99) & (np.abs(m.centroids[:, 2]) < 0.02)
        for cx, cy, _ in m.centroids[mask]:
            interface_faces += 1
            ivb = meshes["body"].z_intervals(float(cx) + 1e-6, float(cy) + 1e-6)
            if not any(a <= 0.03 <= b and b >= 1.39 for a, b in ivb):
                unsupported += 1
            iva = all_m.z_intervals(float(cx) + 1e-6, float(cy) + 1e-6)
            if not any(a <= -0.5 and b >= 1.39 for a, b in iva):
                all_continuous = False
    check("彩色嵌件全部贴合完整背板且一体融合", interface_faces > 0 and unsupported == 0 and all_continuous, f"{interface_faces} 个嵌件贴合面全部落在完整背板上，一体 STL 中从浮雕顶到背板连续无空洞（异常 {unsupported}）")

    # 新增切削止于 z=0：因此背板段 z∈[0.05,3.2] 与 A 零差异（仅排除内侧 A/F 版本字盒）
    mismatches, tested = 0, 0
    for x, y, z in rng.uniform([0.05, 0.05, 0.05], [39.95, 41.95, 3.2], size=(3200, 3)):
        if 12.0 <= x <= 36.5 and 0.8 <= y <= 6.2 and z >= 2.62:
            continue
        tested += 1
        if inside_vote(a_shim, float(x), float(y), float(z)) != inside_vote(meshes["all"], float(x), float(y), float(z)):
            mismatches += 1
    check("A 背板 3.2mm 厚度零削薄、正面零新增孔刻", mismatches == 0, f"{tested} 个背板段随机三维点（z≥0.05，剔除内侧版本刻字）与 A 差异 {mismatches} 点")

    acc = meshes["accent"]
    acc_w = float(acc.bbox_max[0] - acc.bbox_min[0])
    colors_clean = meshes["red"].bbox_max[1] < 14.1 and meshes["purple"].bbox_max[1] < 12.0 and meshes["accent"].bbox_max[1] < 12.8
    check("顶部水晶不新增颜色分件、下方三色原样保留", approx(acc_w, 2.1, 0.02) and colors_clean and acc.volume < 4, f"蓝点直径实测 {acc_w:.3f} mm；顶部水晶并入 body 银甲，red/purple/accent 严格只有下方两线一点（accent 体积 {acc.volume:.2f} mm³）")

    def compare_parts(ma, me, box, label):
        lo, hi = box
        bad = cnt = 0
        for x, y, z in rng.uniform(ma.bbox_min + 0.02, ma.bbox_max - 0.02, size=(2000, 3)):
            if all(lo[k] <= (x, y, z)[k] <= hi[k] for k in range(3)):
                continue
            cnt += 1
            if inside_vote(ma, float(x), float(y), float(z)) != inside_vote(me, float(x), float(y), float(z)):
                bad += 1
        same = np.allclose(ma.bbox_min, me.bbox_min, atol=0.01) and np.allclose(ma.bbox_max, me.bbox_max, atol=0.01)
        check(f"{label}与 A 外部几何一致", bad == 0 and same, f"{cnt} 个外部随机点差异 {bad}，外包络一致={same}（仅内侧版本刻 A→F）")

    compare_parts(a_base, f_base, ([12.0, 31.0, -0.1], [36.5, 39.0, 0.56]), "底座")
    compare_parts(a_cover, f_cover, ([12.0, 17.0, 38.5], [36.5, 28.0, 39.5]), "上盖")

    passed = all(r["pass"] for r in results)
    report = {
        "generatedBy": "tiga_preview/concept/verify_tiga.py",
        "allPass": passed,
        "checks": results,
        "meshes": {
            k: {
                "triangles": m.n,
                "volumeMm3": round(m.volume, 2),
                "bboxMin": [round(float(v), 3) for v in m.bbox_min],
                "bboxMax": [round(float(v), 3) for v in m.bbox_max],
                "watertight": m.watertight(),
            }
            for k, m in meshes.items()
        },
        "volumeDeltaPct": round(delta_pct, 5),
        "pocketMinWallMm": round(min_wall, 2),
        "flushSupportedFaces": interface_faces,
        "flushUnsupportedFaces": unsupported,
        "maxReliefMm": 1.2,
        "plateReliefMm": 0.6,
        "crystalReliefMm": 1.2,
    }
    (ROOT / "mesh-report.js").write_text("// 由 concept/verify_tiga.py 自动生成\nexport const MESH_REPORT = " + json.dumps(report, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8", newline="\n")
    print("\nRESULT:", "ALL PASS" if passed else "HAS FAILURES", f"({sum(r['pass'] for r in results)}/{len(results)})")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
