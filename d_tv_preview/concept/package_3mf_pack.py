"""把正式 D1_tv / D2_tv 双色 3MF 镜像到 d_tv_preview/downloads/ 并生成完整打印包 ZIP。

用法：
    python d_tv_preview/concept/package_3mf_pack.py

只复制正式产物，不改动 case/variants/ 下任何文件；每次运行校验镜像与正式 3MF 的 SHA-256 完全一致。
"""
from pathlib import Path
import hashlib
import zipfile

ROOT = Path(__file__).resolve().parents[2]
VARIANTS = ROOT / "esp32_screen/esp32c3_mini_0.96tft/case/variants"
PREVIEW = ROOT / "d_tv_preview"
DL = PREVIEW / "downloads"
DL_3MF = DL / "3mf"
ZIP_OUT = DL / "D12_AMS_3MF_print_pack.zip"

CONFIGS = {
    "D1_tv": {
        "label": "D1 · 内嵌小电视（内嵌 V 天线，外廓 40×42 mm）",
        "body": "#23ADE5（小电视蓝）",
        "trim": "#F7FBFF（白）",
        "palette": "#23ADE5;#F7FBFF",
        "front_file": "D1_tv_front_2color.3mf",
        "full_file": "D1_tv_fullset_2color.3mf",
        "front_main": "4.2547 / 0.1039 g",
        "front_total": "5.101 / 0.368 g",
        "full_main": "4.2547 / 21.0805 g",
        "full_total": "9.442 / 25.936 g",
        "vol": "body 4370.756 mm³ + trim 101.420 mm³ = 4472.176 mm³（一体 4472.177 mm³，差 0.00000%）",
        "bbox_front": "40 × 42 × 4.8 mm",
        "theme": "小电视蓝（蓝青面板 + 白色饰圈/天线帽 + 白壳）",
    },
    "D2_tv": {
        "label": "D2 · 外伸小电视（顶边 +4 mm 短粗 V 天线，含天线包络 40×46 mm）",
        "body": "#FB7299（品牌粉）",
        "trim": "#FFF8FA（白）",
        "palette": "#FB7299;#FFF8FA",
        "front_file": "D2_tv_front_2color.3mf",
        "full_file": "D2_tv_fullset_2color.3mf",
        "front_main": "4.3916 / 0.1131 g",
        "front_total": "5.237 / 0.378 g",
        "full_main": "4.3916 / 21.0920 g",
        "full_total": "9.579 / 25.947 g",
        "vol": "body 4462.314 mm³ + trim 109.058 mm³ = 4571.372 mm³（一体 4571.372 mm³，差 0.00000%）",
        "bbox_front": "40 × 46 × 4.8 mm",
        "theme": "小电视粉（品牌粉面板 + 白色饰圈/天线帽 + 白壳）",
    },
}

COMBINED_README = """# D1 / D2 小电视 双色 AMS 3MF 使用说明（正式几何 · 仅 2 槽）

本目录汇总了正式收录的两款小电视外壳 **D1（`D1_tv` 内嵌天线）** 与 **D2（`D2_tv` 外伸天线）** 的双色 AMS `.3mf` 工程。
全部工程均由 **Bambu Studio 原生引擎（02.09.02.65）生成、回写并实际 CLI 切片验证（`return_code=0` 且 `warning_message` 为空）**。
模型几何与仓库 `case/variants/D1_tv/stl`、`D2_tv/stl` 完全一致（`stl-v1.5.0`：上盖已去除前上角二级加固角块以避让屏幕，前面板及 `ams_parts/` 分件未改动）。

## 1. 四个 3MF 怎么选

| 型号 | 文件 | 热床内容 | 默认耗材槽（2 槽） | 切片实测主体用料（槽1 / 槽2） | 换料次数 |
| --- | --- | --- | --- | --- | --- |
| D1 内嵌小电视 | `D1_tv_front_2color.3mf` | **仅双色前面板**（1 组合对象、2 分件） | 1 蓝青 `#23ADE5` / 2 白 `#F7FBFF` | 4.2547 / 0.1039 g | **1 次** |
| D1 内嵌小电视 | `D1_tv_fullset_2color.3mf` | **三件套同盘**（底座 + 上盖 + 双色前面板，3 个对象） | 1 蓝青（前板主体）/ 2 白（饰圈天线帽 + 底座 + 上盖） | 4.2547 / 21.0805 g | 23 次 |
| D2 外伸小电视 | `D2_tv_front_2color.3mf` | **仅双色前面板**（1 组合对象、2 分件） | 1 品牌粉 `#FB7299` / 2 白 `#FFF8FA` | 4.3916 / 0.1131 g | **1 次** |
| D2 外伸小电视 | `D2_tv_fullset_2color.3mf` | **三件套同盘**（底座 + 上盖 + 双色前面板，3 个对象） | 1 品牌粉（前板主体）/ 2 白（饰圈天线帽 + 底座 + 上盖） | 4.3916 / 21.0920 g | 23 次 |

- **只想先打双色前板**：选 `front_2color`。底座/上盖沿用现有 A 白壳或单独白色单色打；普通 4 槽 AMS 只用前两个槽即可，而且整盘**只换料 1 次**，省料省时间。
- **只有一台 4 槽 AMS、想一盘打完白壳三件套**：选 `fullset_2color`。底座和上盖绑在 2 号白色槽，与白色饰圈/天线帽共用白色料（推荐色中的云朵白 `#ECE9E2` / 柔白 `#F1EFEA` 实物都是白色耗材）。
- 排布预览图见同目录 `D1_tv_plate_layout_preview.png` 与 `D2_tv_plate_layout_preview.png`（由最终 3MF 网格直接渲染）。

## 2. 打开方式（重要）

1. 在 Bambu Studio 中**双击 `.3mf`** 或 **「文件 → 打开项目 / Open Project」**。
2. 弹出提示时选 **「加载项目配置 / 使用 3MF 中的配置」**，**不要选“仅导入模型几何”**——否则分件耗材绑定会丢，饰圈与主体并成一种颜色。
3. 默认机型与工艺：**`Bambu Lab P1S 0.4 nozzle` + PLA + 0.2 mm 层高/首层 + 3 层壁 + 15% 填充 + 免支撑 + 擦拭塔**。
   换 A1 / P1P / X1C / P2S 等机型时在左上角切换打印机预设即可（`upward_compatible_machine` 已包含主流 BBL 机型）。
4. 请保持已预置的贴床姿态与对象位置（不要点“排列”把组合对象的分件拆散，也不要再叠加一体 `display_shim.stl`）。

## 3. 分件原理与手动 AMS 导入

- 前面板两个分件来自各版 `ams_parts/`：
  - `body.stl`（SCAD `part="body"`）：3.2 mm 背板 + 机身/短脚浮雕 + 天线杆身，绑**槽 1**；
  - `trim.stl`（SCAD `part="ams_trim"`）：电视饰圈环 + 天线帽，已扣除与主体的咬合重叠（饰圈 0.10 mm、天线帽 0.05 mm），绑**槽 2**。
- 两分件**零重叠、平面贴合**：`trim` 饰圈坐在 `body` 的 `Z=4.1 mm` 机身面上，`trim` 天线帽坐在 `body` 的 `Z=4.4 mm` 天线顶上；总高 4.8 mm，100% 有承托、免支撑。
- 体积守恒（与官方一体 `stl/display_shim.stl` 完全一致）：
  - D1：body 4370.756 mm³ + trim 101.420 mm³ = 4472.176 mm³（一体 4472.177 mm³，差 `0.00000%`）。
  - D2：body 4462.314 mm³ + trim 109.058 mm³ = 4571.372 mm³（一体 4571.372 mm³，差 `0.00000%`）。
- **不要**把 `render/display_shim_trim.stl` 拿来打印或叠打：那是含重叠层的官网 3D 预览辅助层。
- 若使用 PrusaSlicer / OrcaSlicer 等非 Bambu 软件，可从完整打印包 ZIP 的 `ams_parts/` 导入 `body.stl` 与 `trim.stl` 作为**同一对象的多个零件**并勾选保持相对坐标，分别指派两种颜色即可。

## 4. 换配色与壳色注意事项

- **蓝青换粉 / 粉换蓝**：直接在 Bambu Studio 耗材面板改槽 1/槽 2 的颜色值即可（D1 也可以直接用粉 `#FB7299` + 白 `#FFF8FA`，D2 也可以用蓝青 `#23ADE5` + 白 `#F7FBFF`），模型不用动。
- **非白壳方案（暗夜霓虹、奶油复古）要注意壳色**：
  - 暗夜霓虹：壳 `#2B313B`、面板 `#202632`、饰圈 `#FB7299`；奶油复古：壳 `#DED5C4`、面板 `#F3EFE6`、饰圈 `#E76F51`。
  - 这两种方案壳色与饰圈色不同，请用 **`front_2color`** 单独打前板、壳体另用对应颜色料打；或在 `fullset_2color` 中手动把底座/上盖改派到第 3 个空槽并指定壳色（否则壳会跟饰圈同色）。

## 5. 切片验证摘要与边界

- 切片预设：`Bambu Lab P1S 0.4 nozzle`、`0.20mm Standard`（0.2 mm 层高与首层、`wall_loops=3`、PLA、擦拭塔开启、支撑关闭）。
- 逐层 G-code 核验（前板 XY 区域内）：G-code `Z_top ≤ 4.2` 的第 1–21 层槽 2 挤出量为 **0.00 mm**（100% 槽 1 主体色）；第 22 层一次切到槽 2；`Z_top ≥ 4.6` 的第 23–24 层槽 1 挤出量为 **0.00 mm**（100% 槽 2 白色饰圈与天线帽）。G-code 头 `filament_colour` 与上表色值顺序完全一致。
- **尚未实物 FDM 试打**。首打建议 PLA 或 PETG、3 层壁、15%–20% 填充；若改 PETG 请把两个槽同时切到 PETG 预设。
- **D2 使用提示**：外伸天线短粗且与面板全板厚一体成形，但拿取整机请捏两侧壳体、勿捏天线；顶部摆放需比 A/D1 多留 4 mm。
- **装配螺丝**：合壳 **M2×8 自攻 ×6**（四角 ⌀2.3 通孔 + ⌀3.5×深 1.2 沉孔，头径 >3.5 mm 时先试插），屏幕 **M2×3（头径 4）×4**（背面圆坑）。
- 各型号更详细说明见 ZIP 内 `D1_tv/3mf/README_打印说明.md` 与 `D2_tv/3mf/README_打印说明.md`。
- **IP 边界**：小电视与 V 天线造型意象创作，非 bilibili 官方联名或授权产品；公开发售或量产前请自行评估商标与外观授权边界。
"""

README_TXT = """D1 / D2 小电视正式双色 AMS 打印包（仅 2 槽即可打双色，白壳整套一盘打也只需 2 槽）

目录结构：
- D1_tv/stl/、D2_tv/stl/：官方一体三件 STL（与仓库正式 stl/ 完全一致，单色直接打这三件即可）
- D1_tv/ams_parts/、D2_tv/ams_parts/：零重叠双色 AMS 分件（body.stl 主体 + trim.stl 饰圈与天线帽）
- D1_tv/3mf/、D2_tv/3mf/：Bambu Studio 原生双色 3MF 工程（每版 2 份：仅前面板 front_2color / 整套同盘 fullset_2color），
  已含各版 README_打印说明.md、plate_layout_preview.png、slice_verification_summary.json
- README_3MF_打印说明.md：四份 3MF 的汇总说明、槽位映射、换配色建议与实切片数据

最快上手：
1. Bambu Studio 选择“打开项目”打开需要的 .3mf，弹窗选“加载项目配置”（不要选仅导入几何）。
2. 只打前板选 *_front_2color.3mf（整盘仅换料 1 次）；底座上盖沿用 A 白壳。
3. 想单 4 槽 AMS 一盘打完白壳三件套，选 *_fullset_2color.3mf（底座/上盖与白色饰圈共用 2 号白色槽）。

默认槽位：
- D1_tv：1 蓝青 #23ADE5（body）/ 2 白 #F7FBFF（trim + 整套底座上盖）
- D2_tv：1 品牌粉 #FB7299（body）/ 2 白 #FFF8FA（trim + 整套底座上盖）

注意：
- 上盖已去除前上螺丝坑下方二级加固以避让屏幕；前面板几何不变；底座装配几何不变（底面新增 ESP32-C3 Super Mini 型号凹刻），尚未实物试打。
- 不要把 stl/display_shim.stl（一体件）与 ams_parts/ 叠在一起打印；render/display_shim_trim.stl 是预览层，不可打印。
- 装配：合壳 M2×8 自攻 ×6（⌀3.5×深1.2 沉孔），屏幕 M2×3（头径4）×4。
"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    DL_3MF.mkdir(parents=True, exist_ok=True)

    # 清理旧的镜像（只限本脚本管理的文件，避免残留）
    for p in DL_3MF.glob("*.3mf"):
        p.unlink()
    for name in ("D1_tv_plate_layout_preview.png", "D2_tv_plate_layout_preview.png", "README_3MF_打印说明.md"):
        (DL_3MF / name).unlink(missing_ok=True)

    for vname, v in CONFIGS.items():
        vdir = VARIANTS / vname
        for fname in (v["front_file"], v["full_file"]):
            src = vdir / "3mf" / fname
            dst = DL_3MF / fname
            dst.write_bytes(src.read_bytes())
            assert sha256(src) == sha256(dst)
        png_dst = DL_3MF / f"{vname}_plate_layout_preview.png"
        png_dst.write_bytes((vdir / "3mf" / "plate_layout_preview.png").read_bytes())

    (DL_3MF / "README_3MF_打印说明.md").write_text(COMBINED_README, encoding="utf-8")

    # 打完整打印包 ZIP（含正式三件 STL、AMS 分件、完整 3mf 目录与说明）
    zip_entries: list[tuple[Path, str]] = []
    for vname, v in CONFIGS.items():
        vdir = VARIANTS / vname
        for stl_name in ("esp32c3_base.stl", "esp32c3_cover.stl", "display_shim.stl"):
            zip_entries.append((vdir / "stl" / stl_name, f"{vname}/stl/{stl_name}"))
        for part_name in ("body.stl", "trim.stl"):
            zip_entries.append((vdir / "ams_parts" / part_name, f"{vname}/ams_parts/{part_name}"))
        for fname in (
            v["front_file"], v["full_file"], "README_打印说明.md",
            "plate_layout_preview.png", "slice_verification_summary.json",
        ):
            zip_entries.append((vdir / "3mf" / fname, f"{vname}/3mf/{fname}"))

    with zipfile.ZipFile(ZIP_OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr("README_打印说明.txt", README_TXT)
        zf.writestr("README_3MF_打印说明.md", COMBINED_README)
        for src, arc in zip_entries:
            assert src.exists(), f"missing {src}"
            zf.write(src, arc)

    with zipfile.ZipFile(ZIP_OUT) as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        assert len(names) == 2 + len(zip_entries), (len(names), len(zip_entries))
        for fname in (CONFIGS["D1_tv"]["front_file"], CONFIGS["D1_tv"]["full_file"],
                      CONFIGS["D2_tv"]["front_file"], CONFIGS["D2_tv"]["full_file"]):
            vname = "D1_tv" if fname.startswith("D1_tv") else "D2_tv"
            formal_bytes = (VARIANTS / vname / "3mf" / fname).read_bytes()
            assert zf.read(f"{vname}/3mf/{fname}") == formal_bytes
            assert zf.read(f"{vname}/stl/display_shim.stl") == (VARIANTS / vname / "stl/display_shim.stl").read_bytes()

    print(f"已镜像 4 份 3MF + 2 张排布图 + 汇总说明到 {DL_3MF}")
    print(f"已生成完整打印包 {ZIP_OUT}（{ZIP_OUT.stat().st_size/1024:.1f} KB，{2 + len(zip_entries)} 个文件，SHA-256 校验通过）")


if __name__ == "__main__":
    main()
