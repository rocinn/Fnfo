import struct
import numpy as np

def load_stl(path):
    with open(path, 'rb') as f:
        data = f.read()
    n = struct.unpack('<I', data[80:84])[0]
    tris = np.zeros((n, 3, 3), dtype=np.float64)
    for i in range(n):
        off = 84 + i * 50
        vals = struct.unpack('<12f', data[off:off+48])
        tris[i] = np.array(vals[3:]).reshape(3, 3)
    return tris

def point_tri_dist(p, tri):
    a, b, c = tri
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = ab @ ap, ac @ ap
    if d1 <= 0 and d2 <= 0: return np.linalg.norm(ap)
    bp = p - b
    d3, d4 = ab @ bp, ac @ bp
    if d3 >= 0 and d4 <= d3: return np.linalg.norm(bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return np.linalg.norm(ap - ab * (d1 / (d1 - d3)))
    cp = p - c
    d5, d6 = ab @ cp, ac @ cp
    if d6 >= 0 and d5 <= d6: return np.linalg.norm(cp)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return np.linalg.norm(ap - ac * (d2 / (d2 - d6)))
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return np.linalg.norm(bp + (c - b) * w)
    n = np.cross(ab, ac)
    return abs(ap @ n) / np.linalg.norm(n)

def probe(path, cases):
    tris = load_stl(path)
    bad = 0
    for name, p, kind in cases:
        p = np.array(p, dtype=np.float64)
        d = min(point_tri_dist(p, t) for t in tris)
        if kind == 'on': ok = d < 0.05
        elif kind == 'void': ok = d > 0.3
        elif kind == 'deep': ok = 0.05 < d < 0.8   # 在实体内部（距面 0.05~0.8）
        print(f'  {name}: 距表面 {d:.3f}  {"✓" if ok else "✗ 异常"}')
        bad += 0 if ok else 1
    return bad

# 新位置：tab_y = 37，左凸台 x 0.35..2.35，槽轴心 (y=37, z=6.3) r=2.2
COVER = [
    ('左凸台端面(0.35,37,5.0)', (0.35, 37, 5.0), 'on'),
    ('右凸台端面(39.65,37,5.0)', (39.65, 37, 5.0), 'on'),
    ('凸台最低点(1.35,37,4.3)', (1.35, 37, 4.3), 'on'),
    ('凸台旁空隙(1.35,37,4.0)', (1.35, 37, 4.0), 'void'),
    ('旧位置已挪走(0.25,22.4,5.0)', (0.25, 22.4, 5.0), 'deep'),
]
BASE = [
    ('槽内空(1.0,37,5.5)', (1.0, 37, 5.5), 'void'),
    ('槽底(1.0,37,4.1)', (1.0, 37, 4.1), 'on'),
    ('槽内空右(39.0,37,5.5)', (39.0, 37, 5.5), 'void'),
    ('槽底右(39.0,37,4.1)', (39.0, 37, 4.1), 'on'),
    ('旧位置已填实(1.25,22.4,5.8)', (1.25, 22.4, 5.8), 'deep'),
    ('槽外顶面(1.25,15,6.25)', (1.25, 15.0, 6.25), 'on'),
    ('外壁无开口(0,37,5.5)', (0.0, 37, 5.5), 'on'),
    ('腔内开口(2.5,37,5.5)', (2.5, 37, 5.5), 'void'),
]

total = 0
for v in ['A_shape_only', 'B_full', 'C_retro']:
    print(f'== {v} cover')
    total += probe(f'esp32_screen/esp32c3_mini_0.96tft/case/variants/{v}/stl/esp32c3_cover.stl', COVER)
    print(f'== {v} base')
    total += probe(f'esp32_screen/esp32c3_mini_0.96tft/case/variants/{v}/stl/esp32c3_base.stl', BASE)
print('全部通过' if total == 0 else f'{total} 项异常')
