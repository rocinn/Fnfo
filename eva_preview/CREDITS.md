# 组件与素材来源（CREDITS）

## 本目录原创生成
- `concept/parts/*.scad`、`concept/assembly.scad`：E-01 前面板与 E 版底座/上盖参数化模型（底座/上盖结构源自本仓库 `A_shape_only` 的 MIT 代码，外部几何 0 改动，内侧版本刻改为 `E`）。
- `stl/*.stl`、`stl/parts/*.stl`：由上述 SCAD 在本机通过 OpenSCAD 2021.01 导出的二进制 STL。
- `firmware/ui_eva01_reference.h`：本目录编写的 160×80 界面参考代码；`screen-scenes.js` 由 `concept/generate_screen_assets.py` 从该头文件机械生成。
- `blueprint-data.js`：由 `concept/export_slices.py` 对真实导出 STL 做平面截交生成。
- `mesh-report.js`：由 `concept/verify_eva.py` 对真实 STL 做几何校验后生成。

## 第三方 / 复用组件
- **Three.js**（含 `OrbitControls`）：位于 `vendor/`，MIT License，许可证原文见 `vendor/LICENSE`。沿用仓库 `d_tv_preview/vendor/` 中的本地副本，无运行时 CDN 请求。
- **U8g2 字体点阵**：`tft-fonts-data.js` 由本仓库 `app/src/lib/u8g2Fonts.ts`（u8g2 2.36.19，与 ESP32 固件链接字库同源）解码并仅截取本界面用到的字符生成；文本度量与绘制算法对齐 `app/src/lib/tftSim.ts` 与固件 `fnfo20.ino`。本仓库自身代码遵循根目录 MIT `LICENSE`。
- **造型参考（未内嵌图片）**：
  - Good Smile Company, MODEROID Evangelion Unit-01 官方商品页与产品图（https://www.goodsmile.com/en/product/59101，©カラー / GOOD SMILE COMPANY）：用于核对紫/绿/灰/黑/红/橙六色构成、独角、肩拘束器绿芯与胸甲配色。
  - EvaWiki《Evangelion Unit-01》（https://wiki.evageeks.org/Evangelion_Unit-01）：用于核对头盔角与角犀式头冠、怒目面甲、鬼（Oni）灵感等设定描述。

## 免责声明
本目录是独立概念预研，非官方 EVA 联名或授权产品。EVA / 新世纪福音战士相关商标、角色与作品权利归原权利方所有。本页不内嵌任何第三方参考照片。
