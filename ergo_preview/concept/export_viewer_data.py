#!/usr/bin/env python3
"""生成 3D 预览工作台数据 model-data.js 与同源像素仿真 screen-sim.js。

- screen-sim.js 由 esbuild 从 app/src/lib/tftSim.ts 打包（与官网/固件同源 U8g2 字库像素绘制）
- model-data.js 导出 SPECS（含全部 4×4 行主序矩阵、配色方案、参考来源）、A 对照模型矩阵、VERIFY 摘要
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from design_spec import (  # noqa: E402
    build_variants_spec, mat_place_panel, mat_Rx, mat_T, plate_local_from_print,
    WIN_CY, PLATE_T,
)

OUT_DIR = REPO / "ergo_preview"


def round_mat(m):
    return [round(float(x), 7) for x in np.asarray(m).reshape(-1).tolist()]


SCHEMES = {
    "R1_shanlan": [
        {"name": "米家暖白", "note": "参考小米家庭屏 Mini：暖白机身 + 深黑内嵌大面板，屏幕最聚焦，百搭书桌/床头",
         "base": "#E4E1D8", "shell": "#F2F0EA", "plate": "#181A1F", "accent": "#4F8CFF", "uiType": "dash"},
        {"name": "燕麦奶杏", "note": "低饱和奶杏壳配浅砂底座与深咖面板，柔和奶油桌搭风",
         "base": "#D8CAB6", "shell": "#EFE5D7", "plate": "#25201C", "accent": "#E59A4C", "uiType": "card"},
        {"name": "玄青暗夜", "note": "深藏青灰壳体一体，低调融进深色显示器与桌面设备",
         "base": "#232B36", "shell": "#2E3A48", "plate": "#14181E", "accent": "#56B6F7", "uiType": "dash"},
        {"name": "全白素瓷", "note": "通体暖白统一色调，只靠面板与光影分层，极简干净",
         "base": "#E6E3DB", "shell": "#F3F1EB", "plate": "#F3F1EB", "accent": "#3B82C4", "uiType": "card",
         "platePanelSameAsShell": True},
    ],
    "R2_fangtang": [
        {"name": "硬糖橄榄", "note": "制糖工厂硬糖 35W 配色关系：复古米白壳 + 橄榄绿底座与框圈 + 一颗朱红圆点",
         "base": "#6E7B5B", "shell": "#EFECE2", "plate": "#23262B", "ring": "#6E7B5B", "bar": "#6E7B5B", "dot": "#CF2E20", "accent": "#E07A2F", "uiType": "bars"},
        {"name": "4239C 暖麦", "note": "闪极 Retro 同款暖麦米白 CMF（Pantone 4239C 意象）+ 焦糖框圈与暖橙点",
         "base": "#D6C9AC", "shell": "#E7DDC5", "plate": "#2B2620", "ring": "#C9B690", "bar": "#B99655", "dot": "#E07A2F", "accent": "#F0A03C", "uiType": "default"},
        {"name": "天青奶白", "note": "雪漫天式的低饱和天青框圈与底座，配奶白壳与一点朱红，清爽复古",
         "base": "#8FB2BE", "shell": "#F2EFE7", "plate": "#1F2930", "ring": "#8FB2BE", "bar": "#8FB2BE", "dot": "#DE4B3E", "accent": "#23A7E0", "uiType": "d1"},
        {"name": "芝麻奶糖", "note": "暖白壳 + 深炭底座/框圈 + 红点，博朗式黑白灰加一点红",
         "base": "#3A3B3F", "shell": "#EFECE4", "plate": "#1B1D21", "ring": "#3A3B3F", "bar": "#3A3B3F", "dot": "#CF2E20", "accent": "#E0483E", "uiType": "dash"},
    ],
    "R3_tingsong": [
        {"name": "宣纸白瓷", "note": "宣纸暖白大圆角宽框 + 浅砂托盘底座，小画芯在留白中点亮",
         "base": "#E9E5DA", "shell": "#F4F1E9", "plate": "#222428", "seal": "#C22B1F", "accent": "#4F8CFF", "uiType": "default"},
        {"name": "宋瓷天青", "note": "低饱和宋瓷青釉色相框配暖白底座，取自东方青瓷与雪漫天天青色灵感",
         "base": "#EFECE3", "shell": "#A4C0BA", "plate": "#22302E", "seal": "#C22B1F", "accent": "#2FB8A3", "uiType": "bars"},
        {"name": "原木暖沙", "note": "浅原木暖沙色相框 + 胡桃咖底座，适合木质桌面与书房",
         "base": "#5B483B", "shell": "#DCC5A4", "plate": "#2C251F", "seal": "#B0281D", "accent": "#E8A33D", "uiType": "card"},
    ],
    "R4_weicang": [
        {"name": "暖白钛灰舱", "note": "暖白主机舱 + 钛灰底座与旋钮，像一台微缩桌面仪器",
         "base": "#7B828C", "body": "#F2F0EA", "shell": "#F2F0EA", "plate": "#202328", "knob": "#D8D2C4", "accent": "#4F8CFF", "uiType": "dash"},
        {"name": "奶油甜橙钮", "note": "奶油白舱体配暖沙底座与甜橙小手拧钮，复古又俏皮",
         "base": "#C9B79B", "body": "#F4EFE4", "shell": "#F4EFE4", "plate": "#26282E", "knob": "#E8893A", "accent": "#FF9F2E", "uiType": "card"},
        {"name": "石墨专业灰", "note": "深灰舱体与炭黑底座配银灰旋钮，配深色桌搭设备最协调",
         "base": "#2E3238", "body": "#4A505A", "shell": "#4A505A", "plate": "#17191D", "knob": "#AEB6C2", "accent": "#37C8EC", "uiType": "dash"},
    ],
}

NOTES = {
    "R1_shanlan": {
        "subtitle": "米家风圆润楔形 · 大面板内嵌",
        "refs": "小米智能家庭屏 Mini",
        "summary": "把 40×45×42 的竖直方盒子改成后倾 25° 的圆润楔形：白壳里嵌一整块深色圆角面板，屏幕像从黑玻璃里浮出来。底座前唇藏 7 道斜格栅进风，后壁 5 条竖槽排热。",
        "features": [
            "25° 后倾（与桌面 65°），屏心离地约 30.1mm（现款 A 为 22mm）",
            "正面 0 螺丝：取消 A 前面板 4 颗 ⌀3.5 大沉孔，底部 4×M2×8 深井藏头锁付",
            "屏托板正面直接作为深色大面板，前唇与导槽压住边缘，无双重框线",
            "底座前唇斜格栅进风 → 腔内上升 → 后壁竖槽排热，前进后出自然对流",
            "侧壁无散热孔，外观干净；顶面微向后下倾的小斜面（65° 自立面）",
        ],
        "print_note": "三件主体 + 屏幕内托板（四款通用同一屏幕孔位界面）。全部平底/背面贴床免支撑；框体导槽顶为 25° 缓角，内槽无需支撑。",
    },
    "R2_fangtang": {
        "subtitle": "制糖工厂×闪极暖白 · 硬糖复古",
        "refs": "制糖工厂硬糖 35W · 闪极 Retro 暖白与细竖槽",
        "summary": "挺括小 R 方糖楔形体，屏幕后倾 28°。复古米白壳配一圈独立撞色圆角框圈，下巴一条细横条平片嵌件与一颗朱红圆点，侧翼藏三组细竖槽节奏。",
        "features": [
            "框圈 ring、细横条 bar、圆点 dot 都是 0.8mm 平片（4 层），平放异色打印后嵌入盲槽即齐平，无 AMS 也能玩分色",
            "细横条 bar.stl 与朱红圆点 dot.stl 同为 0.8mm 平片嵌入盲槽：斜面图案全靠平打件保证锐利，不受层纹锯齿影响",
            "左右侧壁后翼各 3 条 1.4mm 细竖槽：全部位于导槽后方与螺丝柱之外的实心区，不伤导槽强度",
            "28° 后倾比 R1 更直立一点，细横条嵌件与红点形成博朗式不对称平衡",
            "底座前立面一条 0.8mm 细水平腰线凹槽，呼应机身腰线",
        ],
        "print_note": "base / shell / plate 三件主体 + ring / bar / dot 三个 4 层平片嵌件。外圈单边留 0.08mm、圆点留 0.06mm 间隙，嵌入后点一点白胶或双面胶即牢。ring/bar 同色、dot 朱红，只需两卷料。",
    },
    "R3_tingsong": {
        "subtitle": "中式留白装裱 · 宋瓷小画框",
        "refs": "中式宽框装裱留白 · 宋瓷天青 · 猫王式温润圆角",
        "summary": "把 0.96 寸小屏当作一枚微缩画芯，用 R11 大圆角宽边画框裱起来：外框再套一圈内凹装裱卡纸台阶（mat step），27.6×16.6 小视窗藏在内层，下巴右下一枚细方章底款，立在鹅卵石托盘上。",
        "features": [
            "30° 后倾（与桌面 60°），四款固定角里最斜，适合放在键盘前沿最近距离读屏",
            "三层框景：R11 大圆角外框 → 0.7mm 深内凹装裱卡纸圈 → 小画芯视窗，正面 0 字标 0 螺丝",
            "下巴右下一枚可换色朱砂方印 seal.stl（0.8mm 平片嵌入齐平）；不打嵌件时壳面自留 4.2mm 小方框暗款，一样雅致",
            "鹅卵石托盘底座（R12）带底面脚垫槽，重心低；后壁 5 个 ⌀2.2 圆孔隐蔽散热",
            "视窗比内屏窗口略大一圈，形成细内影缝，有效像素 0 遮挡",
        ],
        "print_note": "base / shell / plate 三件主体（屏幕界面与 A 同源）+ 可选 seal.stl 方印平片。全部免支撑；单色玩家只打三件主体即带小方框暗款。",
    },
    "R4_weicang": {
        "subtitle": "双旋钮阻尼轴 · 远近都正对眼",
        "refs": "桌面中控屏俯仰结构 · 复古收音机对称侧旋钮意象",
        "summary": "固定倾角只能照顾一个距离，R4 直接把仰角做成可手调的：屏幕与 ESP32 都装在斜面主机舱里绕后下横轴转动，18°–38° 之间单手拧侧面小手拧钮即可调阻尼。",
        "features": [
            "18°–38° 无极俯仰：近放键盘前拧到 34°–38°，放显示器旁拧到 20°–24°，随时让屏幕法线正对视线",
            "ESP32 主板与屏幕同舱转动：内部 8 根杜邦线两端相对位置永远不变、不弯折疲劳，只有外部 USB-C 线微弯",
            "左右对称手拧旋钮 knob.stl（只需打 2 个同款件）：内六角卡槽卡住 M3 外六角螺丝头，单手拧旋钮即调松紧，无需扳手",
            "阻尼来自机身侧墩端面与底座立耳端面的面摩擦；旋钮与底座耳留 0.3mm 间隙不磨底座",
            "底座薄底盘 2.6mm 避让 18° 下摆回转区，底面带 35×20 配重凹槽（可放硬币/螺母增稳）",
        ],
        "print_note": "打印 base×1、body×1、plate×1、knob×2（共 5 件打印件，knob 同一 STL 打两次）。五金另需 M3×16 外六角头螺丝×2 + M3 六角螺母×2（约几毛钱）。STL 按 28° 名义角导出。",
    },
}

REFERENCES = [
    {
        "title": "Xiaomi 智能家庭屏 Mini",
        "brand": "小米（北京）",
        "tags": ["圆润楔形", "暖白磨砂", "大黑面板", "下巴斜格栅"],
        "what": "全新的楔形设计配合白色机身、小巧百搭；通体白色磨砂机身 + 正面大圆角黑色面板，屏幕斜靠后便于桌面近看；底部硅胶脚垫与前下沿斜格栅开孔，USB-C 供电。",
        "use": "R1「山岚」直接取楔形后倾比例、白框内嵌大黑面板与底座前唇斜格栅风道意象；R3/R4 的圆角边框与温润外壳也参考了这一克制语言。",
        "links": [
            ("小米有品商品页", "https://www.xiaomiyoupin.com/detail?gid=171034"),
            ("IT之家发布（尺寸 113×78×54 / 楔形描述见报道）", "https://www.ithome.com/0/807/956.htm"),
            ("什么值得买桌搭开箱（硅胶脚垫/格栅）", "https://post.smzdm.com/p/a2xqrrk2/"),
        ],
    },
    {
        "title": "制糖工厂 CANDYSIGN 硬糖系列",
        "brand": "制糖工厂（广州爱范儿旗下）",
        "tags": ["博朗秩序", "橄榄绿+米白", "一颗红点", "可变倾角"],
        "what": "硬糖 35W 采用博朗设计风格、橄榄绿+米白配色、圆形点状/线条元素与一颗红呼吸灯；品牌主张「LESS, BUT BETTER」，支架配件强调「可变倾角，让设备与视线保持恰到好处的距离」，WatChic 手表座采用 80° 倾角与复古白配色。",
        "use": "R2「方糖」取米白+橄榄绿+朱红点配色关系、独立圆角框圈与下巴细线/圆点的克制构成；R4 的可调倾角理念呼应其「让设备与视线保持恰当距离」。",
        "links": [
            ("制糖工厂官网（博朗设计/可变倾角）", "https://thecandysign.com/"),
            ("硬糖 35W 拆解外观（EDN：橄榄绿+米白+红点）", "https://www.ednchina.com/technews/18130.html"),
            ("WatChic 手表充电座（复古白 / 倾角）", "https://faq.thecandysign.com/234"),
            ("硬糖小电拼与蛙架（爱范儿）", "https://www.ifanr.com/1559527"),
        ],
    },
    {
        "title": "闪极 SHARGE Retro 系列暖白款",
        "brand": "闪极（深圳）",
        "tags": ["4239C 暖麦白", "斜面屏", "三组细槽节奏", "细腰线"],
        "what": "复古暖白（4239C）配色，侧面看屏幕面倾斜设计，底座/侧壁有三排长条凹槽的秩序节奏，正面只留极少量细槽与色块点缀。",
        "use": "只取国产品牌的暖白 CMF、细竖槽节奏与细腰线手法用于 R2；明确避开麦金塔软驱口、笑脸、苹果标识等国外原型符号与外观专利特征。",
        "links": [
            ("充电头网 Retro 35W 拆解（斜面屏+底座长槽）", "https://www.chongdiantou.com/archives/180653.html"),
            ("EDN Retro 67 拆解（侧面三排长槽装饰）", "https://www.ednchina.com/technews/21669.html"),
            ("B站 35W 拆解笔记（4239C 暖白）", "https://www.bilibili.com/opus/762103472589897783"),
        ],
    },
    {
        "title": "飞傲雪漫天 SNOWSKY Echo Mini",
        "brand": "飞傲 FiiO 子品牌（广州）",
        "tags": ["低饱和复古色", "天青/暖粉", "横向构图", "顶部一点缀"],
        "what": "复古磁带意象的横向小屏机身，配色饱和度低（黑、天青蓝、复古粉等），正面屏幕框与下方横条分割线层次清晰，金属漆/细磨砂质感。",
        "use": "为 R2「天青奶白」、R3「宋瓷天青」等低饱和国内配色提供参考，以及 R3 屏幕与框体之间用细线/影缝分割的手法。",
        "links": [
            ("中关村在线 Echo Mini 评测（低饱和三色）", "https://dcdv.zol.com.cn/955/9554721.html"),
            ("雪漫天 ECHO 官方新闻（复古视觉）", "https://www.fiio.com/newsinfo/1115292.html"),
        ],
    },
    {
        "title": "立创开源硬件社区桌面小屏结构",
        "brand": "国内创客开源社区",
        "tags": ["分件免支撑", "标准螺丝", "大圆角防割手", "可维护拆装"],
        "what": "立创开源社区大量 ESP32 桌面摆件/小电视/Dock 项目采用分件打印、标准 M2/M2.5 自攻或螺母铜柱、大圆角防割手、接口避位与天线净空等结构经验。",
        "use": "共同结构平台坚持「分件大平面贴床免支撑、屏幕孔位沿用实测件、底部藏螺丝易拆维护、Type-C 走线拱顶免桥接塌陷」。",
        "links": [
            ("立创开源广场", "https://oshwhub.com/explore"),
            ("HachimoDock（热熔螺母与分件打印参考）", "https://oshwhub.com/eda_gqvzlprk/project_cnbmkbjc"),
        ],
    },
]


def build_screen_sim() -> None:
    entry = REPO / "working_files" / "ergo_sim_entry.ts"
    entry.parent.mkdir(parents=True, exist_ok=True)
    tft = (REPO / "app" / "src" / "lib" / "tftSim.ts").as_posix()
    entry.write_text(
        f'import {{ drawTftFrameToCanvas, preloadTftFonts }} from "{tft}"\n'
        "preloadTftFonts()\n"
        ";(window as any).TftSim = { draw: drawTftFrameToCanvas }\n"
        ";(window as any).TftSimReady = true\n",
        encoding="utf-8",
    )
    exe = REPO / "app" / "node_modules" / "@esbuild" / "win32-x64" / "esbuild.exe"
    exe_cmd = str(exe) if exe.exists() else (shutil.which("esbuild") or str(exe))
    out = OUT_DIR / "screen-sim.js"
    cmd = [exe_cmd, str(entry), "--bundle", "--format=iife", "--platform=browser", f"--outfile={out}"]
    env = dict(os.environ)
    env["NODE_PATH"] = str(REPO / "app" / "node_modules")
    subprocess.run(cmd, cwd=str(REPO), env=env, check=True)
    print(f"screen-sim.js bundled: {out.stat().st_size} bytes")


def main() -> int:
    build_screen_sim()

    # 复制现款 A 三件 STL 作为对照基准（自包含、不改动原目录）
    a_src = REPO / "esp32_screen/esp32c3_mini_0.96tft/case/variants/A_shape_only/stl"
    a_dst = OUT_DIR / "stl" / "baseline_A"
    a_dst.mkdir(parents=True, exist_ok=True)
    for fn in ("esp32c3_base.stl", "esp32c3_cover.stl", "display_shim.stl"):
        shutil.copy2(a_src / fn, a_dst / fn)

    specs = build_variants_spec()
    vreport = json.loads((REPO / "working_files/ergo_check/verify_report.json").read_text(encoding="utf-8"))
    slice_path = REPO / "ergo_preview" / "slice-report.json"
    sreport = json.loads(slice_path.read_text(encoding="utf-8")) if slice_path.exists() else {}

    out_specs = {}
    for key, sp in specs.items():
        item = {k: v for k, v in sp.items() if not k.endswith("_mats") and k not in ("part_files", "world_files")}
        item["dirName"] = sp["dirName"]
        item["partFiles"] = sp["part_files"]
        item["partLabels"] = sp["part_labels"]
        item["printMats"] = {k: round_mat(v) for k, v in sp["print_mats"].items()}
        item["platePlaceMat"] = round_mat(mat_place_panel(sp["alpha"], sp["y_wc"], sp["z_wc"]))
        item["plateLocalFromPrint"] = round_mat(plate_local_from_print())
        # 主板 PCB 模型矩阵：放在 print_mats 对应的承载件局部系（base 或 body）
        pfz, pcy = sp["pfz"], sp["pcb_cy"]
        carrier_key = "body" if key == "R4_weicang" else "base"
        carrier_mat = np.array(sp["print_mats"][carrier_key])
        pcb_world = mat_T(0, pcy, pfz)
        item["pcbCarrier"] = carrier_key
        item["pcbMatInCarrier"] = round_mat(np.linalg.inv(carrier_mat) @ pcb_world)
        if key == "R4_weicang":
            yh, zh = sp["hinge"]["y"], sp["hinge"]["z"]
            # partGroup 在 hingeGroup 内（hingeGroup 局部坐标 = 世界坐标 - 铰链轴平移）
            item["hingeChildMats"] = {
                k: round_mat(mat_T(0, -yh, -zh) @ np.array(v)) for k, v in sp["print_mats"].items()
            }
        item["schemes"] = SCHEMES[key]
        item["notes"] = NOTES[key]
        item["verify"] = vreport["variants"][key]
        if sreport:
            item["slice"] = {
                "plate": sreport["variants"].get(key),
                "parts": sreport.get("parts", {}).get(key, {}),
                "preset": sreport.get("preset"),
            }
        out_specs[key] = item

    # 现款 A 对照（原 A STL 坐标：X 0..40, Y 0..48, Z 0..42，正面朝 +Y）
    # 平移到窗口 X 居中（-20）且底座 Y 居中（-24）：wrapper 变换 T(-20,-24,0)
    a_wrap = mat_T(-20, -24, 0)
    a_mats = {
        "base": round_mat(a_wrap),
        "cover": round_mat(a_wrap),
        # shim 在 assembly.scad 中为 T(0,48,0)*Rx(90)
        "shim": round_mat(a_wrap @ mat_T(0, 48, 0) @ mat_Rx(90)),
        "pcb_in_base": round_mat(np.linalg.inv(a_wrap) @ (mat_T(0, -24, 0) @ mat_T(0, 12.5, 1.8))),
    }

    payload = {
        "SPECS": out_specs,
        "SPECS_ORDER": ["R1_shanlan", "R2_fangtang", "R3_tingsong", "R4_weicang"],
        "A_MATS": a_mats,
        "A_FILES": {
            "base": "./stl/baseline_A/esp32c3_base.stl",
            "cover": "./stl/baseline_A/esp32c3_cover.stl",
            "shim": "./stl/baseline_A/display_shim.stl",
        },
        "REFERENCES": REFERENCES,
        "SHARED_SLICE": (sreport.get("shared", {}).get("supermini_spacer_1p4mm") if sreport else None),
        "VERIFY_SUMMARY": {
            "pass": vreport["pass"], "check_count": vreport["check_count"],
            "baseline_A": vreport["baseline_A"],
        },
    }
    js = "// 自动生成（ergo_preview/concept/export_viewer_data.py），请勿手改\n"
    for name, val in payload.items():
        js += f"export const {name} = " + json.dumps(val, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (OUT_DIR / "model-data.js").write_text(js, encoding="utf-8")
    print("model-data.js written:", (OUT_DIR / "model-data.js").stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
