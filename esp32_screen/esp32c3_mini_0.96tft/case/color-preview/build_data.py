# 重新生成 index.html 内嵌的三个零件几何数据
# 读取 ../stl/ 下的 ASCII STL(OpenSCAD 导出),按装配关系变换到设备坐标系,
# 量化为 0.01mm 精度的 int16 后 base64 内嵌进 index.html 的 var DATA = {...};
# 用法: python build_data.py
import base64
import json
import re
from pathlib import Path

STL_DIR = Path(__file__).resolve().parent.parent / "stl"
INDEX = Path(__file__).resolve().parent / "index.html"

# 装配坐标(设备系): X 0..40, Y 0..48(前为 +Y), Z 0..42, 整体再减去 (20, 24, 21) 居中
#   base : 原样(X 0..40, Y 0..45, Z 0..6.3)
#   cover: 原样(Z 6.3..42, Y 0..44.8,立于 base 顶面)
#   shim : 局部 (x, y, z) -> 设备 (x, 48 - z, y)  竖立为前面板,背面贴 Y=44.8
CENTER = (20.0, 24.0, 21.0)
PARTS = [("cover", "esp32c3_cover.stl"), ("base", "esp32c3_base.stl"), ("shim", "display_shim.stl")]


def load_tris(path):
    verts = []
    for line in open(path):
        line = line.strip()
        if line.startswith("vertex "):
            x, y, z = map(float, line[7:].split())
            verts.append((x, y, z))
    if len(verts) % 3:
        raise SystemExit(f"{path.name}: 顶点数 {len(verts)} 不是 3 的倍数")
    return [verts[i:i + 3] for i in range(0, len(verts), 3)]


def encode(part, filename):
    def to_device(v):
        x, y, z = v
        return (x, 48.0 - z, y) if part == "shim" else (x, y, z)

    out = bytearray()
    for tri in load_tris(STL_DIR / filename):
        for v in tri:
            for k in range(3):
                q = round((to_device(v)[k] - CENTER[k]) * 100)
                out += (q & 0xFFFF).to_bytes(2, "little")
    return base64.b64encode(bytes(out)).decode()


data = {part: encode(part, name) for part, name in PARTS}
html = INDEX.read_text(encoding="utf-8")
html, n = re.subn(r"var DATA = \{.*?\};", "var DATA = " + json.dumps(data) + ";", html, count=1, flags=re.S)
if n != 1:
    raise SystemExit("index.html 中未找到 var DATA = {...} 占位")
INDEX.write_text(html, encoding="utf-8", newline="\n")
print("已更新", INDEX.name, f"({', '.join(f'{p}: {len(v) // 1024}KB' for p, v in data.items())})")
