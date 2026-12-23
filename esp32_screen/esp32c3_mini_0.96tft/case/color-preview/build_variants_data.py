# 生成 app 3D 查看器用的 A/B/C/D1/D2/E/F 外壳变体几何数据
# 读取 ../variants/{A_shape_only,B_full,C_retro,D1_tv,D2_tv,E_eva,F_tiga}/stl/ 下的三件打印 STL（ASCII 或二进制均可），
# 以及可选的 render/ 分色预览辅助层（D/E 用 trim/signal/core，F 用 red/purple/dot；均不是额外打印件）。
# 按装配关系变换到设备坐标系（与 build_data.py 一致），
# 量化为 0.01mm 精度的 int16 后 base64，输出 app/src/lib/caseVariantsData.ts
# 用法: python build_variants_data.py
import base64
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # case/
OUT_DIR = ROOT.parents[2] / "app" / "src" / "lib"
OUT = OUT_DIR / "caseVariantsData.ts"
PART_OUT_DIR = OUT_DIR / "caseVariants"

# 装配坐标(设备系): X 0..40, Y 0..48(前为 +Y), Z 0..42, 整体再减去 (20, 24, 21) 居中
#   base : 原样(X 0..40, Y 0..45, Z 0..6.3)
#   cover: 原样(Z 6.3..42, Y 0..44.8,立于 base 顶面)
#   shim : 局部 (x, y, z) -> 设备 (x, 48 - z, y)  竖立为前面板,背面贴 Y=44.8
CENTER = (20.0, 24.0, 21.0)
PARTS = [("cover", "esp32c3_cover.stl"), ("base", "esp32c3_base.stl"), ("shim", "display_shim.stl")]
RENDER_LAYERS = [
    ("trim", "display_shim_trim.stl"), ("signal", "display_shim_signal.stl"), ("core", "display_shim_core.stl"),
    ("red", "display_shim_red.stl"), ("purple", "display_shim_purple.stl"), ("dot", "display_shim_dot.stl"),
]
VARIANTS = [
    ("A", "A_shape_only"), ("B", "B_full"), ("C", "C_retro"),
    ("D1", "D1_tv"), ("D2", "D2_tv"), ("E", "E_eva"), ("F", "F_tiga"),
]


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
PART_OUT_DIR.mkdir(parents=True, exist_ok=True)
for key, dirname in VARIANTS:
    stl_dir = ROOT / "variants" / dirname / "stl"
    entry = {part: encode(part, stl_dir / name) for part, name in PARTS}
    for field, fname in RENDER_LAYERS:
        overlay_stl = ROOT / "variants" / dirname / "render" / fname
        if overlay_stl.exists():
            entry[field] = encode("shim", overlay_stl)
    data[key] = entry
    part_ts = (
        "// 由 case/color-preview/build_variants_data.py 生成，请勿手改\n"
        "import type { CaseVariantGeometry } from '../caseVariantsData'\n\n"
        f"export const DATA: CaseVariantGeometry = {json.dumps(entry)}\n"
    )
    (PART_OUT_DIR / f"{key}.ts").write_text(part_ts, encoding="utf-8", newline="\n")

ts = (
    "// A/B/C/D1/D2/E/F 外壳变体几何加载器：由 case/color-preview/build_variants_data.py 生成，请勿手改\n"
    "// 每款独立分包，按所选款式按需动态加载；trim/signal/core/red/purple/dot 为分色预览辅助层（非独立打印件）\n"
    "export type CaseVariantKey = 'A' | 'B' | 'C' | 'D1' | 'D2' | 'E' | 'F'\n\n"
    "export interface CaseVariantGeometry {\n"
    "  cover: string\n"
    "  base: string\n"
    "  shim: string\n"
    "  trim?: string\n"
    "  signal?: string\n"
    "  core?: string\n"
    "  red?: string\n"
    "  purple?: string\n"
    "  dot?: string\n"
    "}\n\n"
    "export function loadCaseVariant(key: CaseVariantKey): Promise<{ DATA: CaseVariantGeometry }> {\n"
    "  switch (key) {\n"
    + "\n".join(f"    case '{key}': return import('./caseVariants/{key}')" for key, _ in VARIANTS)
    + "\n  }\n}\n"
)
OUT.write_text(ts, encoding="utf-8", newline="\n")
print("已更新", OUT, "及", PART_OUT_DIR, f"({', '.join(f'{k}: {sum(len(v) for v in parts.values()) // 1024}KB' for k, parts in data.items())})")
