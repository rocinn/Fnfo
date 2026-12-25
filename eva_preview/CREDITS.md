# 组件与素材来源（CREDITS）

## 本目录原创生成
- `concept/parts/*.scad`、`concept/assembly.scad`：E 纯配色平板前面板（0.4mm 齐平四色嵌件 + 0.4mm 分色沟槽）与 E 版底座/上盖参数化模型（底座/上盖源自本仓库 `A_shape_only` 的 MIT 代码，外部几何 0 改动，内侧版本刻改为 `E`）。
- `stl/*.stl`、`stl/parts/*.stl`：由上述 SCAD 在本机通过 OpenSCAD 2021.01 导出的二进制 STL（分件 `body`/`trim`/`core`/`signal` 对应紫罗兰/翠绿/浅灰/暖橙）。
- `firmware/ui_eva01_reference.h`：本目录原创的 160×80「紫绿战术数据屏」唯一参考布局代码（`drawEvaData`，屏幕无 EVA/01 字样），现已升级为正式固件共享实现；规范源位于 `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_eva01_reference.h`，本文件与 `robot_card` 副本由 `concept/generate_screen_assets.py` 自动同步，网页屏幕场景亦由同一文件机械生成。
- `blueprint-data.js`：由 `concept/export_slices.py` 对真实导出 STL 做平面截交生成。
- `mesh-report.js`：由 `concept/verify_eva.py` 对真实 STL 做 18 项几何校验后生成。

## 第三方 / 复用组件
- **Three.js**（含 `OrbitControls`）：位于 `vendor/`，MIT License，许可证原文见 `vendor/LICENSE`。沿用仓库 `d_tv_preview/vendor/` 中的本地副本，无运行时 CDN 请求。
- **U8g2 字体点阵**：`tft-fonts-data.js` 由本仓库 `app/src/lib/u8g2Fonts.ts`（u8g2 2.36.19，与 ESP32 固件链接字库同源）解码并仅截取本界面用到的字符生成；文本度量与绘制算法对齐 `app/src/lib/tftSim.ts` 与固件 `fnfo20.ino`。本仓库自身代码遵循根目录 MITNC-1.0（MIT + No Claude）`LICENSE`。

## 配色参考说明
- 外壳配色关系参考用户在对话中提供的色块面板图片（黑外框、紫底、绿角块、灰侧条、对角橙点）；**本仓库与 HTML 页面均不内嵌该参考照片**，仅将其色彩构成转化为几何分色嵌件与十六进制色值。
- 应用户明确要求，定稿不使用初号机的头角、肩甲、面部轮廓、01 编号等角色造型或标识；屏幕顶栏文字亦已去除 `EVA-01` 改为 `fnOS`，并进一步去掉 `SYS` 与 `SYNC OK` 字样。

## 免责声明
本目录是独立配色与结构预研，非官方联名或授权产品。如计划公开售卖或量产，请自行评估外观近似与相关知识产权风险。
