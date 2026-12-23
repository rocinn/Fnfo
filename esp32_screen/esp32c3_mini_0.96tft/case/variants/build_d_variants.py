"""导出正式 D1_tv / D2_tv 三件套二进制 STL、官网分色预览辅助层与 AMS 双色分件。

用法（Windows 默认 OpenSCAD 路径，其他平台用环境变量 OPENSCAD 指定）：
    python esp32_screen/esp32c3_mini_0.96tft/case/variants/build_d_variants.py

约束：
- stl/ 下每版严格只有三件打印 STL；render/display_shim_trim.stl 只供三维查看器分色预览（与主体有饰圈 0.10mm / 天线帽 0.05mm 咬合重叠，不单独打印、不叠打）。
- ams_parts/ 下 body.stl（part="body"）与 trim.stl（part="ams_trim"）互不重叠，供 AMS 作为同一对象的多个零件导入；
  脚本自检两分件体积和等于一体 display_shim.stl 体积，且均为封闭流形。
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import math
import os
import shutil
import struct
import subprocess

HERE = Path(__file__).resolve().parent
DIRS = ("D1_tv", "D2_tv")
AMS_PARTS = ("body", "trim")


def find_openscad() -> str:
    env = os.environ.get("OPENSCAD")
    if env:
        return env
    found = shutil.which("openscad")
    if found:
        return found
    win_default = Path(r"C:\Program Files\OpenSCAD\openscad.exe")
    if win_default.exists():
        return str(win_default)
    raise SystemExit("未找到 OpenSCAD，请设置环境变量 OPENSCAD")


def run_export(openscad: str, scad: Path, out: Path, part: str = "all") -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        openscad, "--export-format", "binstl",
        "-o", str(out), f'-Dpart="{part}"', str(scad),
    ]
    print(f"导出 {out.relative_to(HERE)}", flush=True)
    subprocess.run(cmd, check=True)


def load_stl(path: Path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0]
    assert 84 + n * 50 == len(data), f"{path} 二进制 STL 长度异常"
    tris = []
    off = 84
    for _ in range(n):
        vals = struct.unpack_from("<12f", data, off)[3:]
        tris.append((vals[0:3], vals[3:6], vals[6:9]))
        off += 50
    return tris


def mesh_stats(tris) -> tuple[float, list[float], list[float], int]:
    vol = 0.0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    edge_count: dict[tuple, int] = {}
    edge_dir: dict[tuple, int] = {}
    adj: dict[int, set[int]] = {}
    tri_edges = []
    vmap = {}
    verts = []
    for tri in tris:
        ids = []
        for p in tri:
            key = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
            if key not in vmap:
                vmap[key] = len(verts)
                verts.append(key)
            ids.append(vmap[key])
            for k in range(3):
                lo[k] = min(lo[k], p[k])
                hi[k] = max(hi[k], p[k])
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
        vol += ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)
        te = [(ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[0])]
        tri_edges.append(te)
        for u, v in te:
            k = (min(u, v), max(u, v))
            edge_count[k] = edge_count.get(k, 0) + 1
            edge_dir[k] = edge_dir.get(k, 0) + (1 if u < v else -1)
    # 封闭可定向 2-流形：每条无向边恰好 2 个三角形且方向相反
    nonmanifold = sum(1 for k, c in edge_count.items() if c != 2 or edge_dir[k] != 0)
    assert nonmanifold == 0, f"非封闭流形边数: {nonmanifold}"

    # 通过共享边统计连通分量
    edge_to_tris: dict[tuple, list[int]] = {}
    for ti, te in enumerate(tri_edges):
        for u, v in te:
            edge_to_tris.setdefault((min(u, v), max(u, v)), []).append(ti)
    seen = set()
    comps = 0
    for start in range(len(tris)):
        if start in seen:
            continue
        comps += 1
        stack = [start]
        seen.add(start)
        while stack:
            cur = stack.pop()
            for u, v in tri_edges[cur]:
                for nb in edge_to_tris[(min(u, v), max(u, v))]:
                    if nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
    vol = abs(vol / 6.0)
    assert math.isfinite(vol) and vol > 0
    # 逐连通壳体有向体积：正数为外实体壳，负数为内部封闭空腔壳
    edge_to_tris_all = edge_to_tris
    seen2 = set()
    n_pos = 0
    n_neg = 0
    for start in range(len(tris)):
        if start in seen2:
            continue
        stack = [start]
        seen2.add(start)
        sv = 0.0
        while stack:
            cur = stack.pop()
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tris[cur]
            sv += ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)
            for u, v in tri_edges[cur]:
                for nb in edge_to_tris_all[(min(u, v), max(u, v))]:
                    if nb not in seen2:
                        seen2.add(nb)
                        stack.append(nb)
        if sv > 0:
            n_pos += 1
        else:
            n_neg += 1
    return vol, lo, hi, comps, n_pos, n_neg


def main() -> None:
    openscad = find_openscad()
    jobs = []
    for dirname in DIRS:
        vdir = HERE / dirname
        for part in ("esp32c3_base", "esp32c3_cover", "display_shim"):
            jobs.append((openscad, vdir / "parts" / f"{part}.scad", vdir / "stl" / f"{part}.stl", "all"))
        jobs.append((openscad, vdir / "parts" / "display_shim.scad", vdir / "render" / "display_shim_trim.stl", "trim"))
        jobs.append((openscad, vdir / "parts" / "display_shim.scad", vdir / "ams_parts" / "body.stl", "body"))
        jobs.append((openscad, vdir / "parts" / "display_shim.scad", vdir / "ams_parts" / "trim.stl", "ams_trim"))

    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(run_export, o, s, out, part) for o, s, out, part in jobs]
        for fut in futs:
            fut.result()

    for dirname in DIRS:
        vdir = HERE / dirname
        stl_files = sorted(p.name for p in (vdir / "stl").glob("*.stl"))
        assert stl_files == ["display_shim.stl", "esp32c3_base.stl", "esp32c3_cover.stl"], f"{dirname} stl/ 文件异常: {stl_files}"
        ams_files = sorted(p.name for p in (vdir / "ams_parts").glob("*.stl"))
        assert ams_files == ["body.stl", "trim.stl"], f"{dirname} ams_parts/ 文件异常: {ams_files}"
        render_files = sorted(p.name for p in (vdir / "render").glob("*.stl"))
        assert render_files == ["display_shim_trim.stl"], f"{dirname} render/ 文件异常: {render_files}"

        v_all, lo_all, hi_all, c_all, npos_all, nneg_all = mesh_stats(load_stl(vdir / "stl" / "display_shim.stl"))
        vb, lob, hib, cb, npos_b, nneg_b = mesh_stats(load_stl(vdir / "ams_parts" / "body.stl"))
        vt, lot, hit, ct, npos_t, nneg_t = mesh_stats(load_stl(vdir / "ams_parts" / "trim.stl"))
        diff_pct = abs(v_all - (vb + vt)) / v_all * 100.0
        assert diff_pct < 0.01, f"{dirname} AMS 两分件体积和不守恒: {v_all} vs {vb + vt} ({diff_pct}%)"
        # 下巴浅槽刀具起点 z=-0.87 略高于机身浮雕面 z=-0.90，官方一体件本就含 3 个封闭内腔壳；要求与一体件完全一致
        assert npos_all == 1 and npos_b == 1 and npos_t == 1 and nneg_b == nneg_all == 3 and nneg_t == 0, (
            npos_all, nneg_all, npos_b, nneg_b, npos_t, nneg_t,
        )
        assert ct == 1 and cb == c_all, (cb, ct, c_all)
        assert abs(lo_all[2] - (-1.6)) < 1e-3 and abs(lot[2] - (-1.6)) < 1e-3 and abs(hit[2] - (-0.9)) < 1e-3, (lot, hit)
        assert abs(lob[2] - (-1.2)) < 1e-3 and abs(hib[2] - 3.2) < 1e-3, (lob, hib)
        exp_y_max = 42.0 if dirname == "D1_tv" else 46.0
        assert abs(hi_all[1] - exp_y_max) < 0.01 and abs(hi_all[0] - 40.0) < 1e-3 and abs(hi_all[2] - 3.2) < 1e-3
        print(
            f"{dirname} 自检通过：stl/ 严格三件；一体 {v_all:.3f} mm³，"
            f"AMS body {vb:.3f} + trim {vt:.3f}（差 {diff_pct:.5f}%），两分件均封闭流形、单一正向外壳且零重叠互补",
            flush=True,
        )


if __name__ == "__main__":
    main()
