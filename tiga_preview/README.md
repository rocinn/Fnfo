# F-01 光之色带 · 迪迦色彩风格外壳（基于 A_shape_only）

这是一版**只提取迪迦核心颜色与线条气质**的极简外壳概念，**不是**迪迦角色面甲还原：

- **保留**：顶部一枚**额前水晶造型切面突起**（细长六边晶形六棱台，银甲本体）、银色低浮雕托台、一道赤红斜切折线、一道蓝紫平行折线、一颗 `⌀2.10 mm` 计时器蓝点。
- **去掉**：头冠、眼睛、颈环、三色斜纹标、复杂金环、多层胸甲分块和正面文字；正面零新增刻字、零新增孔洞。
- **尺寸**：色带托台浮雕 **0.6 mm**，顶部水晶六棱台突起 **1.2 mm**（局部晶顶 z=-1.2），含水晶总包络约 **40 × 49.2 × 42 mm**（A 为 40 × 48 × 42 mm）。
- **兼容 A**：底座/上盖外部几何、25.5×14.1 视窗、右侧背阶梯、背坑、4 个屏幕固定盲孔和四角沉孔全部沿用 A；分色沟槽止于 `z=0`，水晶与沟槽均不削薄 `z≥0` 背板，**不削薄 A 的 3.2 mm 背板**。顶部水晶并入 `body.stl`，不加新分件。仅内侧版本刻由 `A` 改为 `F`。
- **正式收录状态**：F 已正式收录为第 **7** 款外壳型号 **F**（`esp32_screen/esp32c3_mini_0.96tft/case/variants/F_tiga`，版本线 `stl-v1.4.0`），官网外壳展示与几何分包已同步；**固件与 160×80 界面布局未改动**。本目录保留为同源纯外壳 HTML 设计工作台。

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

当前模型通过 `concept/verify_tiga.py` 的 **18 项**实测 STL 检查（封闭流形、四件体积守恒与零重叠、视窗贯通、沉孔压环、背坑/阶梯/盲孔、嵌件贴合与融合、A 背板零削薄、水晶锥面与下方配色分件独立性、底座/上盖外部一致性）。**尚未实物试打。**

在仓库根目录重建：

```bash
python tiga_preview/concept/build_tiga_concept.py
python tiga_preview/concept/verify_tiga.py
python tiga_preview/concept/export_slices.py
python tiga_preview/concept/package_release.py
```

组件与造型灵感来源见 [CREDITS.md](./CREDITS.md)。非官方联名或授权产品。
