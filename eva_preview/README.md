# E 紫绿撞色纯配色工作台（基于 A_shape_only，只要配色不要初号机外形）

本目录为 E 型号的 HTML 配色与打印预览工作台（按约定保留），当前定稿方向为：**不要初号机的外形，只要参考图的配色**。

- **零初号机外形**：前面板几何回到 A 原版纯平 **40×42 R4 平板**（0.6mm 倒角），没有独角、肩甲凸台、面甲框、`01` 图案或任何正面刻字，正面零新增孔洞；底座与上盖外部几何与 A **0 改动**（仅内侧版本刻为 `E`）。
- **配色参考用户提供的色块面板图**：
  - 外壳黑框：炭黑 `#222226`（底座 + 上盖）；
  - 主面板：明亮紫罗兰 `#9659E3`（`body`）；
  - 四块角块：翠绿 `#18C96B`（`trim`，左右两列上下各一块）；
  - 两条侧条：浅灰 `#D2D5D8`（`core`，夹在左右上下绿块之间的中部）；
  - 对角点缀：暖橙 `#F59216`（`signal`，两枚小三角，斜边朝屏、关于视窗中心 `(20,22)` 点对称）；
  - 屏幕内框：黑色内框（约 1.3mm 黑边贴图 / 屏幕黑边），内屏为紫顶栏 + 翠绿 CPU + 暖橙内存。
- **齐平嵌件结构**：所有色块为 **0.4mm** 厚齐平嵌件，顶面与紫面统一在局部 `z=-0.4`；每块色件四周由 **0.4mm 宽 × 0.4mm 深**沟槽分隔，沟槽底精确止于 A 原正面 `z=0`（不削薄背板，背坑前最小连续壁厚 **1.40mm** 与 A 持平）。相邻色区外框之间保持 **≥1.2mm 连续紫桥**，紫面板为单一连通体。
- **打印方式**：
  - **AMS 四色**：`ams_parts/`（或本目录 `stl/parts/`）下 `body`/`trim`/`core`/`signal` 四件作为同一对象多零件导入，普通 **4 槽 AMS** 正好够用，所有色块同高顶面无悬空换色层、无需 Z 暂停；
  - **单色一体 + 补色**：只打 `stl/display_shim.stl` 一体件，靠 0.4mm 沟槽框线成形，也可晾干后用丙烯笔在框内补涂绿/灰/橙并擦平表面余漆。

## 唯一界面配色参考（已删 P1 / P2，无 EVA/01 字样）

`P1 初号机面甲`、`P2 使徒警报` 及眨眼、触发暴走、内部电源倒计时控件均已删除。只保留一套 **160×80 战术数据屏**配色参考：紫罗兰顶栏（白字 `fnOS`、`SYS` 与时钟）+ 翠绿 CPU 分段条 + 暖橙内存分段条 + IP 与 `SYNC OK`（不出现 EVA / 01 字样）。

- C++ 参考实现：`firmware/ui_eva01_reference.h` 的 `fnfo_eva_ui::drawEvaData(Arduino_GFX* g, EvaPal pal, EvaData d)`（通过 ESP32-C3 `riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror` 语法检查）。
- 网页同源：`concept/generate_screen_assets.py` 从该头文件机械生成；文本渲染与仓库 `tftSim` 在 297 组样本下像素 0 差异，192 组状态矩阵 0 重叠 / 0 缺字 / 0 越界。
- **正式固件源码未改动，界面未在真机刷写**，仅作后续界面布局与配色改造参考。

## 正式目录与版本

E 是仓库正式型号第 6 款（另有第 7 款 F 光之色带，互不影响），正式文件位于 `../esp32_screen/esp32c3_mini_0.96tft/case/variants/E_eva/`（本地版本线 **`stl-v1.5.0`**）：

- `stl/`：严格三件打印 STL（`esp32c3_base.stl`、`esp32c3_cover.stl`、`display_shim.stl`）。
- `ams_parts/`：`body`（紫）、`trim`（翠绿）、`core`（浅灰）、`signal`（暖橙）四色 AMS 分件。
- `render/`：`display_shim_trim.stl`、`display_shim_core.stl`、`display_shim_signal.stl` 三个分色预览辅助层（供官网查看器与 `assembly.scad` 使用，**不是额外打印件**）。
- `3mf/`（正式目录 `E_eva/3mf/`，本工作台镜像在 `downloads/3mf/`）：三份经 Bambu Studio 原生引擎（02.09.02.65）生成回写并经 CLI 实切片验证（零警告）的多色工程——`E_eva_front_4color.3mf`（仅四色前面板，1 紫 / 2 翠绿 / 3 浅灰 / 4 暖橙）、`E_eva_fullset_4slot.3mf`（三件套单 4 槽版，侧条并入炭黑）、`E_eva_fullset_5color.3mf`（三件套五色完整版）。工作台页面下载区与 `downloads/E01_concept_pack.zip` 均已收录。

## 预览运行

```bash
cd eva_preview
npm run dev            # 默认 http://127.0.0.1:7100/
npm run dev -- --port 7200 --host 127.0.0.1
```

也可用任意静态 HTTP 服务器托管本目录（ES Module 与 fetch STL 需要 HTTP，不建议 `file://` 直开）。无构建步骤、无外部 CDN 请求；WebGL 不可用时自动切换 `assets/` 静态后备渲染图。

## 重建与验证

```bash
python concept/build_eva_concept.py          # 1. OpenSCAD 导出全部 STL（body/trim/core/signal + all）
python concept/verify_eva.py                # 2. 18 项几何与 A 兼容性校验 -> mesh-report.js
python concept/export_slices.py             # 3. STL 截交轮廓与两个真实剖面 -> blueprint-data.js
python concept/generate_screen_assets.py    # 4. C++ 头文件 -> screen-scenes.js + 交叉编译检查
python concept/package_release.py           # 5. 打包下载 ZIP
```

正式目录导出：`python ../esp32_screen/esp32c3_mini_0.96tft/case/variants/build_e_variant.py`（内含 `stl/` 三件集检查与四件体积守恒自检，当前差 `0.00000%`）；官网几何分包与七版射线检查：在 `case/color-preview/` 运行 `python build_variants_data.py`，仓库根目录运行 `python ray_check.py`。非默认路径 OpenSCAD 用环境变量 `OPENSCAD` 指定。

## 技术要点

- **坐标与贴图方向**：局部 `(x,y,z)` 装配映射为设备 `(x, 48-z, y)`；正视观察时图像右方向为局部 `-x`，3D 屏幕 UV 的 `u=0` 放在局部 `x1` 端保证文字不镜像；蓝图 SVG 使用 `matrix(-11,0,0,-11,540,518)` 与 3D 物理正视严格一致。
- **体积守恒与流形**：2D 层面先精确布尔出紫层多边形（`top_plate_2d` 扣除全部色块外框 `P_*`）与内缩 `0.4mm` 的嵌件多边形，分别拉伸到精确 `z ∈ [-0.4, 0]` 区间并集；四件两两交集为零体积面接触，CGAL 布尔结果封闭流形（非流形边 0）且四件体积和与一体件差 `0.00000%`。
- **校验证据**：`mesh-report.js` 18 项检查全部 PASS，其中正面纯平校验统计全部朝正前方三角面顶高仅出现在 `{z=-0.40 齐平色面, z=0.00 沟槽底/平环, z=1.21 A 沉孔底}` 三个高度，从网格层面证明无立体造型残留。

## 权利说明

纯色彩组合与几何色块排布的原创参数化演绎，非官方联名或授权商品；公开售卖或量产前请自行评估相关知识产权风险。详见 `CREDITS.md`。
