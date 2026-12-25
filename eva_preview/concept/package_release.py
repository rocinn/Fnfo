"""把 E 纯配色四色打印件、分色参考件、参数化源文件与单套界面参考打包为单个 ZIP（写入 eva_preview/downloads/）。"""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "downloads" / "E01_concept_pack.zip"

README_TEXT = """E · 紫绿撞色纯配色外壳 概念包（基于 A_shape_only，stl-v1.5.1）
================================================================

一、这是什么（只要配色，不要初号机外形）
- 设计方向按“不要初号机的外形，只要配色就行”定稿：提取参考图的配色关系——炭黑外壳包边、明亮紫罗兰主面板、
  加宽的四角四块翠绿块与两条浅灰侧条、正视左上/右下对角两枚暖橙三角（长底边在外侧与色块顶边齐平、顶角朝屏留距），以及黑色屏幕内框。
- 几何完全回到 A 原版纯平 40×42 平板：无独角、无肩甲凸台、无面甲框、无 01 字样、无任何正面刻字、无新增孔洞；
  底座与上盖外部几何与 A 0 改动（仅内侧版本刻为 E）。
- 色块工艺：所有色块为 0.4mm 厚齐平嵌件，顶面与紫罗兰面板统一齐平在局部 z=-0.4；四周 0.4mm 宽 × 0.4mm 深分色沟槽
  精确止于 A 原正面 z=0（沟槽底在 z=0），不向 3.2mm 背板内切削，背坑前最小连续壁厚保持 1.40mm 与 A 完全一致。
- E 正式目录：esp32_screen/esp32c3_mini_0.96tft/case/variants/E_eva/（版本线 stl-v1.5.1），本包与正式 STL 同源一致。
- 上盖说明：stl-v1.5.1 起去除前上螺丝坑下方二级加固角块（避让屏幕装配），螺丝坑与一级加厚块不变；外部轮廓与 A 一致。
- 当前状态：已通过 18 项自动几何与 A 一致性检查、射线检查覆盖七版；尚未实物 FDM 试打。

二、打印文件怎么选（二选一，不要叠打！）
方式 A：AMS 四色直出（推荐，普通 4 槽 AMS 正好够用）
- 前面板：把 stl/parts/ 下 4 个 STL 作为“同一对象的多个零件”一起导入并保持相对坐标（不要各自自动落床）：
  1) body.stl   → 指定紫罗兰（建议 #9659E3，含背板与紫色主面板）
  2) trim.stl   → 指定翠绿（建议 #18C96B，四块加宽角块，嵌件 3.8×5.6mm）
  3) core.stl   → 指定浅灰（建议 #D2D5D8，左右两条加宽侧条，嵌件 3.8×10.4mm）
  4) signal.stl → 指定暖橙（建议 #F59216，正视左上/右下两枚加大三角，长底边 8.8mm）
- 四个分件两两互不重叠，四件体积和与一体 display_shim.stl 严格相等（差 0.00000%）。
- 所有色块顶面同高（局部 z=-0.4，对应打印高度 Z=3.6mm，即最后 2 层），无需任何 Z 暂停，嵌件底部 100% 坐在背板上。
- 底座和上盖（esp32c3_base.stl、esp32c3_cover.stl）用炭黑/黑色料打印，形成参考图的黑色外壳包边；也可直接沿用 A 白壳。

方式 B：单喷头单色一体打印 + 顺沟槽补色（无 AMS 最省料）
- 只打印三件：
  1) stl/display_shim.stl  —— 一体前面板（part="all"，用紫罗兰或黑色整板一次打完，无需暂停换色）
  2) stl/esp32c3_base.stl  —— 底座
  3) stl/esp32c3_cover.stl —— 上盖
- 前面板切片方向：背面（局部 z=3.2）贴床、正面朝上，无需支撑。
- 补色：0.4mm 宽 × 0.4mm 深的沟槽已把四块绿、两条灰、两枚橙三角完整框出。打印晾干后用丙烯马克笔/珐琅漆在框内
  点涂对应颜色，平面余漆用刮片或湿棉签擦净即可（顶面全平，擦漆不伤色面）；不补色直接单色用也完全成立。

三、螺丝与装配（与 A 完全相同）
- 合壳：M2×8 自攻螺丝 6 颗（长边 4 + 底面 2）。四角为 ⌀2.3 通孔 + ⌀3.5×深 1.2 沉孔，沉孔外 R2.5 禁布区连色层都不进入，
  压环精确在 z=0 平面（0.75mm 宽）。若螺丝头径大于 3.5mm，可在 SCAD 把 front_cbore_dia 改为实测头径 + 0.2mm 后重导。
- 屏幕固定：背面 4×⌀1.8×深 1.0mm 圆坑，用 4 颗 M2×3 自攻。25.5×14.1 视窗、背坑与右侧阶梯位置与 A 完全一致。

三补充、现成多色 3MF 工程（zip 内 3mf/ 目录，Bambu Studio 原生引擎生成并实切片验证）
- 3mf/E_eva_front_4color.3mf：仅四色前面板（1 紫 / 2 翠绿 / 3 浅灰 / 4 暖橙，4 槽，最推荐首打）。
- 3mf/E_eva_fullset_4slot.3mf：三件套同盘单 4 槽版（底座上盖与侧条合并用 4 号炭黑槽，单台 4 槽 AMS 直接打）。
- 3mf/E_eva_fullset_5color.3mf：三件套同盘五色完整版（1 紫 / 2 翠绿 / 3 浅灰 / 4 暖橙 / 5 炭黑，需 ≥5 槽或手动映射）。
- 打开方式：Bambu Studio 选“打开项目”并选“加载项目配置”（不要选“仅导入模型几何”）。默认 P1S 0.4 + PLA + 0.2mm 层高 + 擦拭塔。
  详细槽位、切片克数与注意事项见包内 3mf/README_3MF_打印说明.md 及 eva_preview/downloads/3mf/README_3MF_打印说明.md。

四、唯一参考数据屏（界面 5：uiType=eva，已接入正式固件，未在真机刷写）
- 已删除旧版 P1（初号机面甲）、P2（使徒警报）及眨眼/暴走/内部电源倒计时控件；屏幕文字只有 fnOS、时钟、CPU/内存标签与百分比、IP。
- 只保留一套 160×80 战术数据屏：紫罗兰顶栏（左 fnOS / 右时钟）+ 翠绿 CPU 分段条 + 暖橙内存分段条 + 底部 IP 与橙色小方块指示。
- 文件 firmware/ui_eva01_reference.h：与正式固件规范源字节一致，已通过 ESP32-C3 riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror 检查。
- 已作为界面 5（uiType="eva"）集成进 fnfo20 2.3.9（支持 7 槽 DIY 配色）与 robot_card（固定参考色），状态页/官网布局编号为 5。
  旧固件收到 uiType="eva" 回退 card；本布局尚未在真机刷写，首次上机后建议用状态页「抓取当前屏幕」确认色彩偏移。
- 源码调用方式：在包含 Arduino_GFX 与 U8g2 之后 #include 本头文件，准备 fnfo_eva_ui::EvaPal 与 fnfo_eva_ui::EvaData 后调用
  fnfo_eva_ui::drawEvaData(canvas, pal, data);（调用方负责 flush 与面板极性）。

五、重新生成（可选）
- 导出 STL：python concept/build_eva_concept.py
- 校验：python concept/verify_eva.py（18 项检查，输出 mesh-report.js）
- 工程图切片数据：python concept/export_slices.py
- 屏幕同源 JS 与交叉编译检查：python concept/generate_screen_assets.py
- 本 ZIP：python concept/package_release.py
OPENSCAD 环境变量可指定非默认路径的 openscad。

六、使用与知识产权说明
- 本设计为纯色彩组合与几何色块排布演绎，不复制角色五官、头角或标识；非官方联名或授权商品。
- 公开售卖、量产或商业使用前，请自行评估外观、色彩近似与相关知识产权风险。
"""


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = [
        (ROOT / "stl" / "display_shim.stl", "stl/display_shim.stl"),
        (ROOT / "stl" / "esp32c3_base.stl", "stl/esp32c3_base.stl"),
        (ROOT / "stl" / "esp32c3_cover.stl", "stl/esp32c3_cover.stl"),
    ]
    for part in ("body", "trim", "core", "signal"):
        files.append((ROOT / "stl" / "parts" / f"{part}.stl", f"stl/parts/{part}.stl"))
    for scad in ("esp32c3_base.scad", "esp32c3_cover.scad", "display_shim.scad"):
        files.append((ROOT / "concept" / "parts" / scad, f"concept/parts/{scad}"))
    for name in ("assembly.scad", "build_eva_concept.py", "verify_eva.py", "export_slices.py", "generate_screen_assets.py", "package_release.py"):
        files.append((ROOT / "concept" / name, f"concept/{name}"))
    files.append((ROOT / "firmware" / "ui_eva01_reference.h", "firmware/ui_eva01_reference.h"))
    for name in ("E_eva_front_4color.3mf", "E_eva_fullset_4slot.3mf", "E_eva_fullset_5color.3mf", "plate_layout_preview.png", "README_3MF_打印说明.md"):
        files.append((ROOT / "downloads" / "3mf" / name, f"3mf/{name}"))

    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("README_打印说明.txt", README_TEXT)
        for src, arc in files:
            if not src.exists():
                raise SystemExit(f"缺少文件: {src}")
            zf.write(src, arc)
    print(f"已打包 {OUT}（{OUT.stat().st_size / 1024:.1f} KB，{len(files) + 1} 个条目）")


if __name__ == "__main__":
    main()
