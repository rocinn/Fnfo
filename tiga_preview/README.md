# F-01 光之色带 · 迪迦色彩风格外壳（基于 A_shape_only）

这是一版**只提取迪迦核心颜色与线条气质**的极简外壳概念，**不是**迪迦角色面甲还原：

- **保留**：顶部大面积纯银留白、银色 0.6 mm 低浮雕托台、一道赤红斜切折线、一道蓝紫平行折线、一颗 `⌀2.10 mm` 计时器蓝点。
- **去掉**：头冠、眼睛、额头水晶包、颈环、三色斜纹、复杂金环、多层胸甲分块和正面文字；正面零新增刻字、零新增孔洞。
- **尺寸**：正面最大浮雕仅 **0.6 mm**（局部 z=-0.6..0），顶部无任何凸起；含浮雕总包络约 **40 × 48.6 × 42 mm**（A 为 40 × 48 × 42 mm）。
- **兼容 A**：底座/上盖外部几何、25.5×14.1 视窗、右侧背阶梯、背坑、4 个屏幕固定盲孔和四角沉孔全部沿用 A；分色沟槽止于 `z=0`，水晶与沟槽均不削薄 `z≥0` 背板，**不削薄 A 的 3.2 mm 背板**。顶部纯银留白，不增加任何分件或浮雕包。仅内侧版本刻由 `A` 改为 `F`。
- **正式收录状态**：F 已正式收录为第 **7** 款外壳型号 **F**（`esp32_screen/esp32c3_mini_0.96tft/case/variants/F_tiga`，当前外壳几何版本线 `stl-v1.5.1`），官网外壳展示与几何分包已同步；本目录保留为同源外壳 HTML 设计工作台。
- **专属屏幕界面（2026-12-27 新增落地）**：F 现有专属主题界面 **8**（`uiType="tiga"`，随固件 `fnfo20` **2.3.15** 与应用 `fpk/exe` **2.4.9** 提供，设计契约见 `docs/superpowers/specs/2026-12-27-f-tiga-theme-layout-design.md`）：取外壳赤红与蓝紫双色做成两条 **19 段平直光带**（原 19 段 V 光带直接拉平成同一水平线，`4×3` 段块与横坐标不变，**仍由中心向左右两侧对称展开点亮**），**屏幕内不画蓝点**（外壳实体折线/蓝点保留），配实时设备名/时钟 + `10x20` 大 IP + 温度/网速底条，支持 **6 槽 `colors` DIY 配色**（`bg/panel/red/purple/text/track`）；外壳 STL 与 `stl-v1.5.1` 几何完全未改。
  - 3D 外壳与正视工程图默认在 F-01 上显示界面 8 主题屏，也可在「屏幕画面」卡切换到 **A 原版示意**（A 对照组固定为 A 示意）；
  - 页面 `#screen-lab`「主题界面」区块提供 640×320 与生产头文件同源的大图、**复合型 / 强力型 / 空中型三形态屏幕配色预设**（只覆盖 `colors` 不改几何，对应外壳换耗材不换模型）、6 槽生效色板、可一键复制的 `colors` JSON 片段与「在 3D 上查看主题屏」联动按钮。

## 屏幕界面同源生成与验证

规范绘制源码为 `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_tiga.h`（命名空间 `fnfo_tiga_ui`，**请勿手改生成物**）：

- `tiga_preview/firmware/ui_tiga.h`、`esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/ui_tiga.h`：头文件逐字节镜像；
- `tiga_preview/screen-tiga-scenes.js`：由头文件 `inline` 函数机械翻译的网页场景（`runTigaScene`）；
- `tiga_preview/tft-fonts-data.js`：从 `app/src/lib/u8g2Fonts.ts` 解码的 U8g2 原始点阵（含 ASCII、`°` 与 A 示意「内存」，与 D/E 预览字库共享字形交叉校验）。

在仓库根目录执行：

```bash
python tiga_preview/concept/generate_screen_assets.py          # 同步镜像 + 生成场景 JS 与字库 + RISC-V -Werror 交叉语法检查
node source_data_app/fpk/tools/test_tiga_sim.mjs               # 官网/状态页仿真与头文件机械场景 746 帧逐像素 0 差异测试
python source_data_app/fpk/tools/test_tiga_layout.py           # 桥端切换/持久化/6 槽配色/静态接入测试
python source_data_app/fpk/tools/check_ui_colors.py            # 三套默认表 + D/F 工作台表 + 8 份镜像 + tft_sim.py 同步校验
```

官网/状态页仿真侧 `app/src/lib/tftSim.ts` 的同坐标实现由 `node source_data_app/fpk/tools/sync_tft_sim.js` 同步到 `tft_sim.py`；官网 3D 查看器选中 **F** 外壳会自动联动界面 8（沿用不覆盖用户手改的规则）。`tiga_preview` 的打印 STL、`3mf` 下载与概念包 ZIP 仍仅对应外壳几何，不含固件 BIN。

## 本地预览

```bash
cd tiga_preview
npm run dev                                    # 默认 http://127.0.0.1:7100/
npm run dev -- --port 7200 --host 127.0.0.1    # 参数转发给 serve.mjs
```

无构建步骤、无外部 CDN；ES Module 与 STL `fetch` 需要 HTTP 服务。**正式三件套打印请优先使用 `case/variants/F_tiga/stl/` 与 `case/variants/F_tiga/ams_parts/`**；本工作台导出的 STL 与正式目录经无序三角形多重集核对为同一几何。

## 打印方式（二选一，勿叠打）

1. **四色 AMS（推荐）**：`stl/parts/` 下正好四个文件 `body.stl`、`red.stl`、`purple.stl`、`accent.stl`，以「同一对象的多个零件」一起导入并保持坐标。四个分件互不重叠，体积和与一体件差 `0.00000%`。
   - 复合型：依次指定银、红、紫、蓝。
   - 强力型：把 red、purple（可选 accent）都指派给同一个红色耗材即可，无需改模型。
   - 空中型：red、purple 指派同一蓝紫耗材，accent 指派浅蓝。
2. **单色 / 后期补色**：只打印 `stl/display_shim.stl`，背面 z=3.2 贴床、正面朝上，无需暂停换色。0.4mm 宽、0.6mm 深沟槽既能给单色件勾边，也便于后期笔涂。

底座与上盖使用 `stl/esp32c3_base.stl`、`stl/esp32c3_cover.stl`（默认配色建议钛银灰，也可直接沿用 A 白壳）。螺丝与 A 完全相同：外壳 **M2×8 自攻 ×6**，屏幕 **M2×3（头径 4）×4**。

## 验证与重建

当前模型通过 `concept/verify_tiga.py` 的 **18 项**实测 STL 检查（封闭流形、四件体积守恒与零重叠、视窗贯通、沉孔压环、背坑/阶梯/盲孔、嵌件贴合与融合、A 背板零削薄、顶部无水晶包实测与下方配色分件独立性、底座/上盖外部一致性）。**尚未实物试打。**

在仓库根目录重建：

```bash
python tiga_preview/concept/build_tiga_concept.py
python tiga_preview/concept/verify_tiga.py
python tiga_preview/concept/export_slices.py
python tiga_preview/concept/package_release.py
```

组件与造型灵感来源见 [CREDITS.md](./CREDITS.md)。非官方联名或授权产品。
