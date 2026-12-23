"""把 E-01 概念打印件、分色参考件、参数化源文件与固件界面参考打包为单个 ZIP（写入 eva_preview/downloads/）。"""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "downloads" / "E01_concept_pack.zip"

README_TEXT = """E-01 · 初号机拘束装甲 概念包（基于 A_shape_only）
====================================================

一、这是什么
- 基于 FNFO 当前 A 版外壳的三件套概念变体：底座与上盖的外部结构、屏幕视窗、安装孔位与定位结构 0 改动。
- 前面板正面新增初号机风格装甲浮雕：中央独角、双肩拘束器、怒眉目镜框、绿色面颊、橙色进气口、红色核心、底部警示浅刻。
- E 已正式收录为第 6 款外壳型号：正式目录为 esp32_screen/esp32c3_mini_0.96tft/case/variants/E_eva/（版本线 stl-v1.3.0）。
- 本 ZIP 保留在 eva_preview/ 供直接下载四色/AMS 分件与界面参考；正式三件套与构建脚本请以 case/variants/E_eva/ 为准（两者几何同源一致）。
- 当前状态：已完成 OpenSCAD 网格生成与自动几何校验，未做实物 FDM 试打；屏幕界面仅作后续固件布局参考，未刷写真机。

二、打印文件怎么选（二选一，不要叠打！）
方式 A：单喷头一次换色（推荐首打）
- 只打印以下三件：
  1) display_shim.stl          —— 一体前面板（已包含背板与全部浮雕）
  2) esp32c3_base.stl          —— 底座（外部与 A 完全一致，内侧版本刻为 E）
  3) esp32c3_cover.stl         —— 上盖（外部与 A 完全一致，内侧版本刻为 E）
- 前面板方向：局部 z=3.2 的背面外框贴床，正面浮雕朝上（切片软件里旋转到“垫板前面朝上”）。
- 换色参数（0.2mm 首层与层高）：在第 23 层开始前、打印高度 Z=4.40mm 暂停换色（主色建议 EVA 紫）。
  第 23–24 层（4.40→4.80mm）只会打印荧光绿顶甲。
- 后补色：正面橙色进气口和红核心顶面与紫甲齐平（1.2mm），四周有 0.45mm 宽沟槽，双色打印后可用丙烯笔/珐琅漆点涂，再擦掉平面余漆。

方式 B：AMS 四色（或三/四色多耗材）
- 底座/上盖同方式 A（外壳可打深炭黑做拘束框色，或直接沿用 A 白壳）。
- 前面板把 parts/ 下 body.stl、trim.stl、signal.stl、core.stl 作为“同一对象的多个零件”一起导入，保持相对坐标，切勿各自自动落床。
  分别指定：body=紫、trim=荧光绿、signal=橙、core=红。四个分件互不重叠，体积和与 display_shim.stl 完全一致。
- 不要把这四个分件再与一体 display_shim.stl 叠在一起打印。

三、螺丝与装配（与 A 完全相同）
- 合壳：M2×8 自攻螺丝（长边 4 颗 + 底面 2 颗，共 6 颗）。前面板四角为 ⌀2.3 通孔 + ⌀3.5×深 1.2 沉孔。
- 若你的 M2 螺丝头径大于 3.5mm，会部分露边；可在 SCAD 中将 front_cbore_dia 改为实测头径+0.2mm 后重新导出。
- 屏幕固定：背面 4×⌀1.8×深 1.0mm 圆坑，用 4 颗 M2×3 自攻。屏幕排针、背坑位置与 A 完全一致。

四、屏幕界面参考（未在真机刷写）
- 文件 ui_eva01_reference.h：160×80 RGB565 主题界面（战术数据 / 初号机面甲 / 使徒警报）。
- 已通过 ESP32-C3 riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror 语法检查。
- 在 fnfo20.ino 包含 Arduino_GFX 与 U8g2 之后 #include 本文件，准备 fnfo_eva_ui::EvaPal / EvaData 后调用
  fnfo_eva_ui::drawEvaFrame(canvas, page, pal, d)（page: 0=数据, 1=面甲, 2=警报）。
- 动画相位沿用原固件：blink = ((t + 700) % 2400) < 160，beat = (t % 900) < 450。集成后请真机编译验证色彩与刷新。

五、重新生成（可选）
- 导出 STL：python concept/build_eva_concept.py
- 校验：python concept/verify_eva.py（16 项检查）
- 工程图切片数据：python concept/export_slices.py
- 屏幕同源 JS 与交叉编译检查：python concept/generate_screen_assets.py
- 本 ZIP：python concept/package_release.py
OPENSCAD 环境变量可指定非默认路径的 openscad。

六、权利与免责声明
- 本设计为个人同人风格外观概念预研，与 khara / GAINAX / 版权方无任何关联，非官方联名或授权商品。
- 新世纪福音战士、EVA、初号机相关角色与作品权利归原权利方（©カラー等）所有。公开售卖、量产或商业使用前请自行取得授权并评估知识产权风险。
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = [
        (ROOT / "stl" / "display_shim.stl", "stl/display_shim.stl"),
        (ROOT / "stl" / "esp32c3_base.stl", "stl/esp32c3_base.stl"),
        (ROOT / "stl" / "esp32c3_cover.stl", "stl/esp32c3_cover.stl"),
    ]
    for part in ("body", "trim", "signal", "core"):
        files.append((ROOT / "stl" / "parts" / f"{part}.stl", f"stl/parts/{part}.stl"))
    for scad in ("esp32c3_base.scad", "esp32c3_cover.scad", "display_shim.scad"):
        files.append((ROOT / "concept" / "parts" / scad, f"concept/parts/{scad}"))
    for name in ("assembly.scad", "build_eva_concept.py", "verify_eva.py", "export_slices.py", "generate_screen_assets.py", "package_release.py"):
        files.append((ROOT / "concept" / name, f"concept/{name}"))
    files.append((ROOT / "firmware" / "ui_eva01_reference.h", "firmware/ui_eva01_reference.h"))

    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("README_打印说明.txt", README_TEXT)
        for src, arc in files:
            if not src.exists():
                raise SystemExit(f"缺少文件: {src}")
            zf.write(src, arc)
    print(f"已打包 {OUT}（{OUT.stat().st_size / 1024:.1f} KB，{len(files) + 1} 个条目）")


if __name__ == "__main__":
    main()
