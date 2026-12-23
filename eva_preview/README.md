# E 初号机拘束装甲 · 四色/AMS 与界面参考工作台（基于 A_shape_only）

基于仓库当前 A 版外壳（`A_shape_only`）设计的初号机主题版本：底座与上盖外部几何、屏幕 25.5×14.1 视窗、屏幕阶梯与背坑、屏幕固定圆坑、四角 ⌀2.3 通孔 + ⌀3.5×1.2 沉孔全部沿用 A；前面板正面加入中央独角、双肩拘束器、怒眉目镜、绿色面颊、橙进气口、红核心与警示浅刻。所有浮雕收在 40×42 核心外廓内（最高局部 y=41.25），最大浮雕高 1.6mm（含浮雕世界包络 40×49.6×42mm）。

**E 已正式收录为第 6 款外壳型号**：正式三件套、导出脚本与官网卡片位于 `esp32_screen/esp32c3_mini_0.96tft/case/variants/E_eva`（版本线 `stl-v1.3.0`）。按用户约定，本目录的 HTML 工作台完整保留，继续作为四色/AMS 预览与**后续固件界面布局改造参考**；正式固件源码本轮未改动，外壳与界面仍待实物试打/真机刷写验证。

## 预览运行

```bash
cd eva_preview
npm run dev            # 默认 http://127.0.0.1:7100/
npm run dev -- --port 7200 --host 127.0.0.1
```

也可直接用任意静态 HTTP 服务器托管 `eva_preview/`（ES Module 与 fetch STL 需要 HTTP，不建议 file:// 直开）。无构建步骤、无外部 CDN 请求，Three.js 与字库均为本地文件。

## 目录结构

- `index.html` / `styles.css` / `app.js`：交互展示页（3D 装甲台、配色/打印模式、实时屏幕、物理正视工程图、像素屏实验室、打印路线与校验报告）。
- `concept/parts/display_shim.scad`：E-01 前面板主模型（`part="all"|"body"|"trim"|"signal"|"core"`）。
- `concept/parts/esp32c3_base.scad` / `esp32c3_cover.scad`：复制自 A，仅内侧版本刻 `A`→`E`。
- `concept/assembly.scad`：四色装配预览（导入 `../stl/` 中网格）。
- `stl/`：三件标准打印 STL（`esp32c3_base.stl`、`esp32c3_cover.stl`、`display_shim.stl`）及 A 对照 `a_*.stl`。
- `stl/parts/`：四色分件参考 STL（与 `display_shim.stl` 坐标对齐、互不重叠），用于 AMS 多零件导入或 3D 分色显示，**不可各自落床叠打**。
- `firmware/ui_eva01_reference.h`：160×80 界面 C++ 参考实现（已通过 `riscv32-esp-elf-g++ -Wall -Wextra -Werror` 语法检查）。
- `screen-engine.js` / `screen-scenes.js` / `tft-fonts-data.js`：RGB565 像素缓冲与同源 U8g2 点阵；`screen-scenes.js` 由 C++ 头文件机械生成。
- `blueprint-data.js` / `mesh-report.js`：由真实 STL 切片和校验脚本生成的页面数据。
- `assets/`：WebGL 不可用时的静态后备渲染图。
- `downloads/E01_concept_pack.zip`：完整概念包（含打印说明）。
- 正式 E 变体与 AMS 分件：`../esp32_screen/esp32c3_mini_0.96tft/case/variants/E_eva/`（用 `build_e_variant.py` 导出；官网几何分包用 `case/color-preview/build_variants_data.py` 刷新）。

## 重建与验证

```bash
python concept/build_eva_concept.py          # 1. OpenSCAD 导出全部 STL
python concept/verify_eva.py                # 2. 16 项几何与 A 兼容性校验 -> mesh-report.js
python concept/export_slices.py             # 3. STL 截交轮廓 -> blueprint-data.js
python concept/generate_screen_assets.py    # 4. C++ 头文件 -> screen-scenes.js + 交叉编译检查
python concept/package_release.py           # 5. 打包下载 ZIP
```

非默认路径 OpenSCAD 用环境变量 `OPENSCAD` 指定。

## 技术要点

- **坐标与贴图方向**：局部 `(x,y,z)` 装配映射为设备 `(x, 48-z, y)`；正前方观察（+Y 看 -Y、Z 向上）时屏幕右方向为 `-X`，所以 3D 屏幕 UV 的 `u=0` 放在局部 `x1` 端，保证文字不镜像；正面 `EVA-01` 浅刻在 SCAD 中先做水平 `mirror([1,0,0])` 再定位。
- **四色体积守恒**：`body` 在 `z=0` 以下让出 `signal`/`core` 外扩 0.45mm 的沟槽，四个分件只在分界面相接，`all` 内部布尔合并后体积与四件之和严格相等（实测差 0.00000%）。
- **换色层零悬空**：`trim_clean_2d` 被裁切在紫甲连续承托区之内并扣除全部刻线与沟槽，确保第 23–24 层（4.4→4.8mm）每一处绿甲下方都有实体支撑。
