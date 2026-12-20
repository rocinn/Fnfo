# 生成 app 3D 查看器用的 A/B/C 外壳变体几何数据
# 读取 ../variants/{A_shape_only,B_full,C_retro}/stl/ 下的 STL（ASCII 或二进制均可），
# 按装配关系变换到设备坐标系（与 build_data.py 一致），
# 量化为 0.01mm 精度的 int16 后 base64，输出 app/src/lib/caseVariantsData.ts
# 用法: python build_variants_data.py
import base64
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # case/
OUT = ROOT.parents[2] / "app" / "src" / "lib" / "caseVariantsData.ts"

# 装配坐标(设备系): X 0..40, Y 0..48(前为 +Y), Z 0..42, 整体再减去 (20, 24, 21) 居中
#   base : 原样(X 0..40, Y 0..45, Z 0..6.3)
#   cover: 原样(Z 6.3..42, Y 0..44.8,立于 base 顶面)
#   shim : 局部 (x, y, z) -> 设备 (x, 48 - z, y)  竖立为前面板,背面贴 Y=44.8
CENTER = (20.0, 24.0, 21.0)
PARTS = [("cover", "esp32c3_cover.stl"), ("base", "esp32c3_base.stl"), ("shim", "display_shim.stl")]
VARIANTS = [("A", "A_shape_only"), ("B", "B_full"), ("C", "C_retro")]


def load_tris(path: Path):
    """读取 STL（ASCII / 二进制自动识别），返回三角形顶点列表"""
    head = path.open("rb").read(512)
    if head.lstrip().startswith(b"solid") and b"facet" in head:
        verts = []
        for line in open(path, encoding="ascii", errors="ignore"):
            line = line.strip()
            if line.startswith("vertex "):
                verts.append(tuple(map(float, line[7:].split())))
        if len(verts) % 3:
            raise SystemExit(f"{path.name}: 顶点数 {len(verts)} 不是 3 的倍数")
        return [verts[i:i + 3] for i in range(0, len(verts), 3)]
    # 二进制 STL：80 字节头 + uint32 三角形数 + 每三角形 50 字节
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    if 84 + n * 50 > len(data):
        raise SystemExit(f"{path.name}: 二进制 STL 长度不符（{n} 个三角形）")
    tris = []
    off = 84
    for _ in range(n):
        off += 12  # 法线
        tri = [struct.unpack("<fff", data[off + j * 12:off + j * 12 + 12]) for j in range(3)]
        tris.append(tri)
        off += 38  # 3 顶点 + uint16 attribute
    return tris


def encode(part: str, path: Path) -> str:
    def to_device(v):
        x, y, z = v
        return (x, 48.0 - z, y) if part == "shim" else (x, y, z)

    out = bytearray()
    for tri in load_tris(path):
        for v in tri:
            for k in range(3):
                q = round((to_device(v)[k] - CENTER[k]) * 100)
                if not -32768 <= q <= 32767:
                    raise SystemExit(f"{path.name}: 量化超出 int16 范围: {q}")
                out += (q & 0xFFFF).to_bytes(2, "little")
    return base64.b64encode(bytes(out)).decode()


data = {}
for key, dirname in VARIANTS:
    stl_dir = ROOT / "variants" / dirname / "stl"
    data[key] = {part: encode(part, stl_dir / name) for part, name in PARTS}

ts = (
    "// A/B/C 外壳变体几何数据：由 case/color-preview/build_variants_data.py 生成，请勿手改\n"
    "// 来源 esp32_screen/esp32c3_mini_0.96tft/case/variants/*/stl（量化 int16，0.01mm 精度）\n"
    "// 编码与 caseData.ts 一致：base64(int16 LE)，每顶点 3 个 int16，三角形连续存放\n"
    "export type CaseVariantKey = 'A' | 'B' | 'C'\n\n"
    "export const CASE_VARIANTS: Record<CaseVariantKey, Record<string, string>> = "
    + json.dumps(data)
    + "\n"
)
OUT.write_text(ts, encoding="utf-8", newline="\n")
print("已更新", OUT, f"({', '.join(f'{k}: {sum(len(v) for v in parts.values()) // 1024}KB' for k, parts in data.items())})")
