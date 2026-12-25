# D1 / D2 小电视外壳与专属主题界面工作台（`d_tv_preview/`）

本目录最初是 D 版（小电视前面板）造型与双色 AMS 打印预研工作台；现同时承载 **D1 / D2 专属主题数据屏**（固件界面 6 `uiType="d1"` 与界面 7 `uiType="d2"`）的同源像素预览与配色展示。

## 本地预览

```bash
cd d_tv_preview
npm run dev                 # 等价于 node serve.mjs，默认 http://127.0.0.1:7100/
npm run dev -- --port 7101 --host 127.0.0.1
```

## 页面里的两套屏幕入口

1. **3D 与小预览（左侧面板「屏幕预览」）**
   - `小电视表情` / `fnOS 状态` / `弹幕氛围`：原有示意画面（`fnOS 状态` 为旧示意非真机字库布局；A 对照组固定显示它）。
   - `主题数据屏`：像素级绘制当前型号的专属布局——`D1（relief）` → **界面 6 `d1`**，`D2（ears）` → **界面 7 `d2`**，切 D1/D2 标签即时换屏；3D 屏幕贴图、小预览与导出的正视 SVG 同步使用这帧像素。160×80 像素按整数倍最近邻放大居中，不拉伸像素。
   - 同时修复了工作台原有的 **3D 屏幕贴图水平镜像**问题（`makeScreenMesh` 的 UV `u` 方向翻转，正面相机位于 +Y 时文字左到右正常）。
2. **`#screen-lab`「D1 / D2 专属主题界面布局」区块**
   - 并排展示界面 6 与界面 7 的 640×320 大图（640×320 精确 4 倍）、`uiType`、固件/应用版本要求、配色色板（D1 6 槽 / D2 7 槽，含槽位键、中文名、默认 HEX）与「投到上方 3D 屏幕」联动按钮。

## 与正式固件同源（不手改生成物）

- **唯一绘制源码（规范源）**：
  - `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_d1_tv.h`（`fnfo_d1_ui::drawD1Data`）
  - `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_d2_tv.h`（`fnfo_d2_ui::drawD2Data`）
  - `fnfo20`（≥2.3.10，7 槽 DIY）与 `robot_card`（固定参考色）直接包含这两份头文件。
- **本目录镜像**：`firmware/ui_d1_tv.h`、`firmware/ui_d2_tv.h` 由脚本从规范源逐字节复制，不要手改。
- **生成文件（请勿手改）**：
  - `screen-d1-scenes.js` / `screen-d2-scenes.js`：从上述 C++ 头文件机械翻译 `inline` 绘制函数（共享的 `textL/R/C`、`measureInk`、`box` 度量公式与 `fnfo20.ino` / `tftSim.ts` 一致）。
  - `tft-fonts-data.js`：由 `app/src/lib/u8g2Fonts.ts`（U8g2 2.36.19 原始字库，与固件链接点阵同源）解码生成，含 ASCII 32–126 与 `°`；生成时自动与已验证的 `eva_preview/tft-fonts-data.js` 共享字形逐点阵比对。
  - `screen-engine.js`：手写维护的 `PixelCanvas`（RGB565 缓冲、U8g2 点阵绘制、`getTextBounds`/`print`/`setTextWrap` 规则与 `tftSim.ts` 一致）及默认色板 `D1_DEFAULTS` / `D2_DEFAULTS`。

修改固件布局后重新生成并验证：

```bash
python d_tv_preview/concept/generate_screen_assets.py
python source_data_app/fpk/tools/check_ui_colors.py
python source_data_app/fpk/tools/test_d_layout.py
node source_data_app/fpk/tools/test_d_sim.mjs
node source_data_app/fpk/tools/sync_tft_sim.js --check
```

## 版本与兼容边界

- 界面 6 / 7 自固件 `fnfo20` **2.3.10** 起提供；状态页缩略图与 DIY 配色面板（D1 6 槽 / D2 7 槽）需应用（fpk / exe）**2.4.2+**。旧固件收到 `d1`/`d2` 回退 `card` 并忽略其配色键。
- 官网首屏 7 款布局平铺卡第 6/7 张即 `d1`/`d2`；官网 3D 查看器选中 D1/D2/E 外壳分别自动联动 `d1`/`d2`/`eva`（不覆盖用户手动改过的布局）。
- 本机已完成 `arduino-cli` 全量编译、仿真逐像素比对与真机验证：固件 **2.3.10** 已刷入 COM4（ESP32-C3），串口推送并回读界面 6/7 共 **17 组** RGB565 帧缓冲（默认色、D1 6 槽 / D2 7 槽 DIY、已移除 `pink` 键忽略、非法 hex 回默认、IP 字号档位与电平阈值边界），与仿真 **17/17 帧逐像素 0 差异**、截图 CRC32 全部通过。

## 许可与致谢

- 3D 引擎：Three.js（MIT），见 `vendor/`。
- U8g2 字体点阵：u8g2 2.36.19（与固件同源）；绘制坐标与配色为本仓库原创，仓库自身代码遵循根目录 `LICENSE`（MITNC-1.0，MIT + No Claude）。
- 小电视造型意象为原创外观创作，非 bilibili 官方联名或授权产品。
