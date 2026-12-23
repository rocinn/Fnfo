"""打包 F-01 极简色带外壳概念包（仅外壳与几何脚本，不含自定义固件界面）。"""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "downloads" / "F01_concept_pack.zip"

README_TEXT = """F-01 · 光之色带 外壳概念包（迪迦色彩风格，基于 A_shape_only）
============================================================

一、设计定位
- 顶部装饰为额前水晶造型的切面突起：细长六边晶形、六棱台收束晶顶，用银甲本体表现并直接并入 body.stl，不新增颜色分件。下方仍是赤红主折线、蓝紫副折线与一点计时器蓝。
- 不做头冠、眼睛、五官、复杂胸甲金环或正面文字；正面零新增刻字、零新增孔洞。
- 色带托台浮雕 0.6mm（局部 z=-0.6..0），顶部水晶六棱台突起 1.2mm（局部晶顶 z=-1.2）；分色沟槽底停在 z=0，
  水晶与沟槽均不削薄 A 的 3.2mm 背板。含水晶装配总包络约 40 × 49.2 × 42mm（A 为 40 × 48 × 42mm）。
- 底座、上盖外部几何、屏幕 25.5×14.1 视窗、背阶梯、背坑、屏幕盲孔、四角沉孔全部沿用 A；
  仅内侧版本刻由 A 改为 F。F 已正式收录为第 7 款外壳型号（case/variants/F_tiga，版本线 stl-v1.4.0）；
  正式三件套请优先使用正式目录文件，本 ZIP 为工作台同源打包。
- 屏幕沿用 A 原版数据布局作外观搭配示意，本包不包含也不修改任何固件或屏幕界面代码。

二、怎么打印（二选一，切勿叠打）

方式 A：常规 4 槽 AMS（颜色最完整）
- 前面板使用 stl/parts/ 下正好四个文件：body.stl、red.stl、purple.stl、accent.stl。
- 在切片软件中一起选中，以「同一对象的多个零件」导入并保持相对坐标，不要各自自动落床。
- 复合型配色依次指定：银（body）、赤红（red）、蓝紫（purple）、蓝（accent）。
- 强力型配色：red、purple、accent 可全部指定红色（与 body 银色搭配），或 accent 留蓝色小点。
- 空中型配色：red、purple 指定蓝紫/紫色，accent 指定浅蓝或蓝紫，body 用银。
- 四个分件互不重叠，体积和与一体 display_shim.stl 完全一致（差 0.00000%）。

方式 B：单色一体 + 后期补色（或纯单色浮雕）
- 只打印 stl/display_shim.stl。背面 z=3.2 贴床、正面朝上，无需支撑。
- 单色打印时红/紫折线与蓝点由 0.4mm 宽、0.6mm 深的沟槽清晰勾边，只靠阴影也有几何层次。
- 想补色时，在沟槽框出的平齐色块内用丙烯笔/珐琅漆点涂并擦掉平面余漆即可，不用中途暂停换料。

三、三件套与装配（与 A 完全相同）
- 底座 stl/esp32c3_base.stl、上盖 stl/esp32c3_cover.stl。
- 外壳颜色默认建议钛银灰/银灰色以衬亮银前面板，也可直接沿用现有 A 白壳。
- 合壳螺丝 M2×8 自攻共 6 颗（长边 4 + 底面 2）；屏幕固定 M2×3（头径 4）×4。
- 前面板四角为 ⌀2.3 通孔 + ⌀3.5×深 1.2 沉孔，沉孔外留 0.75mm 平整压环。若螺丝头径 >3.5mm，
  可在 SCAD 将 front_cbore_dia 调为实测头径 +0.2mm 后重导。

四、已做验证与待验证边界
- 已完成 18 项自动检查：封闭流形、四件体积守恒、随机点零重叠、视窗贯通、沉孔与压环、
  背坑/阶梯/盲孔、嵌件全部贴合完整背板并在一体件中融合、A 背板零削薄、水晶锥面分层与蓝点直径实测、底座上盖外部一致。
- 尚未实物 FDM 试打与装机试装；屏幕仅沿用 A 原布局展示，无固件改动。

五、重新生成（在仓库根目录执行）
- 导出 STL：python tiga_preview/concept/build_tiga_concept.py
- 几何校验：python tiga_preview/concept/verify_tiga.py
- 正视切片数据：python tiga_preview/concept/export_slices.py
- 重打 ZIP：python tiga_preview/concept/package_release.py
OPENSCAD 环境变量可指定非默认路径 openscad。

六、权利说明
本设计为个人风格概念预研，与圆谷制作（TSUBURAYA PRODUCTIONS）无关联，非官方联名或授权商品。
奥特曼、迪迦奥特曼、Ultraman Tiga 等相关权利归原权利方所有。公开售卖或量产前请自行评估授权。
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = [
        (ROOT / "stl" / "display_shim.stl", "stl/display_shim.stl"),
        (ROOT / "stl" / "esp32c3_base.stl", "stl/esp32c3_base.stl"),
        (ROOT / "stl" / "esp32c3_cover.stl", "stl/esp32c3_cover.stl"),
    ]
    for part in ("body", "red", "purple", "accent"):
        files.append((ROOT / "stl" / "parts" / f"{part}.stl", f"stl/parts/{part}.stl"))
    for scad in ("esp32c3_base.scad", "esp32c3_cover.scad", "display_shim.scad"):
        files.append((ROOT / "concept" / "parts" / scad, f"concept/parts/{scad}"))
    files.append((ROOT / "concept" / "assembly.scad", "concept/assembly.scad"))
    for name in ("build_tiga_concept.py", "verify_tiga.py", "export_slices.py", "package_release.py"):
        files.append((ROOT / "concept" / name, f"concept/{name}"))

    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("README_打印说明.txt", README_TEXT)
        for src, arc in files:
            if not src.exists():
                raise SystemExit(f"缺少文件: {src}")
            zf.write(src, arc)
    print(f"已打包 {OUT}（{OUT.stat().st_size / 1024:.1f} KB，{len(files) + 1} 个条目）")


if __name__ == "__main__":
    main()
