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

def crossings(tris, p, d=(1, 0, 0)):
    """射线与网格的交点数（去重），用于奇偶内外判定"""
    p = np.array(p, dtype=np.float64)
    d = np.array(d, dtype=np.float64)
    ts = []
    e1 = tris[:, 1] - tris[:, 0]
    e2 = tris[:, 2] - tris[:, 0]
    pv = np.cross(d, e2)
    det = (e1 * pv).sum(1)
    mask = np.abs(det) > 1e-12
    inv = np.zeros_like(det)
    inv[mask] = 1.0 / det[mask]
    tv = p - tris[:, 0]
    u = (tv * pv).sum(1) * inv
    qv = np.cross(tv, e1)
    v = (d * qv).sum(1) * inv
    t = (e2 * qv).sum(1) * inv
    hit = mask & (t > 1e-6) & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
    ts = np.sort(t[hit])
    uniq = [ts[0]] if len(ts) else []
    for x in ts[1:]:
        if x - uniq[-1] > 1e-4:
            uniq.append(x)
    return len(uniq)

BASE_CASES = [
    ('腔内开口(2.5,37,5.5) 应腔外', (2.5, 37, 5.5), 'out'),
    ('槽内(1.0,37,5.5) 应腔外', (1.0, 37, 5.5), 'out'),
    ('槽外壁内(0.3,37,5.5) 应实体内', (0.3, 37, 5.5), 'in'),
    ('旧位置(1.25,22.4,5.8) 应实体内', (1.25, 22.4, 5.8), 'in'),
    ('远处实体(20,40,3) 应实体内', (20.0, 40.0, 3.0), 'in'),
    ('槽底壁内(1.0,37,3.5) 应实体内', (1.0, 37, 3.5), 'in'),
]
COVER_CASES = [
    ('旧位置(0.25,22.4,5.0) 应腔外', (0.25, 22.4, 5.0), 'out'),
    ('凸台内(0.9,37,5.0) 应实体内', (0.9, 37, 5.0), 'in'),
    ('凸台内右(39.1,37,5.0) 应实体内', (39.1, 37, 5.0), 'in'),
    ('壁内(1.25,22.4,20) 应实体内', (1.25, 22.4, 20.0), 'in'),
    ('壁腔侧(3.0,22.4,20) 应腔外', (3.0, 22.4, 20.0), 'out'),
]

total = 0
for v in ['A_shape_only', 'B_full', 'C_retro', 'D1_tv', 'D2_tv', 'E_eva', 'F_tiga']:
    for part, cases in [('base', BASE_CASES), ('cover', COVER_CASES)]:
        tris = load_stl(f'esp32_screen/esp32c3_mini_0.96tft/case/variants/{v}/stl/esp32c3_{part}.stl')
        print(f'== {v} {part}')
        for name, p, expect in cases:
            c = crossings(tris, p)
            state = 'in' if c % 2 == 1 else 'out'
            ok = state == expect
            total += 0 if ok else 1
            print(f'  {name}: 穿越 {c} 次 -> {state}  {"✓" if ok else "✗"}')
print('全部通过' if total == 0 else f'{total} 项异常')
