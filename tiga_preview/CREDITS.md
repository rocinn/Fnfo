# 组件与素材来源（CREDITS）

## 本目录生成 / 仓库内派生
- `concept/parts/display_shim.scad`：F-01「光之色带」极简前面板原创模型；`esp32c3_base.scad`、`esp32c3_cover.scad` 源自本仓库 `A_shape_only`，外部几何 0 改动，仅内侧版本刻改为 `F`。
- `stl/` 下 STL：由上述 SCAD 在本机通过 OpenSCAD 2021.01 导出；`stl/a_*.stl` 复制自 A 原目录作对照。
- `blueprint-data.js`、`mesh-report.js`：分别由 `concept/export_slices.py`、`concept/verify_tiga.py` 从真实 STL 生成。
- `screen-engine.js` 与 `tft-fonts-data.js`：仅用于在 3D 上显示 A 原版数据布局示意；字库点阵来自本仓库 `app/src/lib/u8g2Fonts.ts`（u8g2 2.36.19），字符仅含 A 数据布局所用字符，不含任何自定义界面主题代码。仓库自身代码遵循根目录 MITNC-1.0（MIT + No Claude）`LICENSE`。

## 第三方组件
- **Three.js**（含 `OrbitControls`）：位于 `vendor/`，MIT License，许可证见 `vendor/LICENSE`，本地引用，无 CDN 请求。

## 配色灵感参考（未内嵌第三方图片）
- Tsuburaya Productions 圆谷官方英文站《Ultraman Tiga》：https://en.tsuburaya-prod.co.jp/heroes/ultraman-tiga —— 用于确认复合型红/紫/银配色及 Multi、Power、Sky 三种形态线色变化的公开设定。本方案仅借用色彩比例与流线印象，不复制角色头部或皮套造型。

## 免责声明
本目录为独立个人概念预研，与圆谷制作无关联，非官方联名或授权商品。迪迦奥特曼 / Ultraman Tiga 等相关权利归 ©TSUBURAYA PRODUCTIONS / 圆谷制作等原权利方所有。
