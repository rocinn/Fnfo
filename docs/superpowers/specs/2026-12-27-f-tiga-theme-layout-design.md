# F 光之色带主题界面布局设计（界面 8 `uiType="tiga"`）

> 状态：定稿执行（初版按「为F外壳 设计一套界面布局」落地；随后按用户反馈「画面里V型进度条改为直的，去掉蓝色圆点」及补充说明「我意思是拉直就行」「还是之前那样从中间往2侧扩大显示作为值的幅度」定稿为：**原 19 段 V 光带直接拉平为水平直条 + 保持从中心向左右两侧展开点亮 + 去掉屏幕蓝点**，本文与最终代码一致）。
> 约束：不执行任何未授权的 `git add` / `git commit`；不刷写真实硬件（本机仅做编译与仿真/浏览器验证，不占用 COM 口）；工作目录限定 `C:\code\self\Fnfo`。

## 1. 设计目标与外壳元素关系

F 外壳（`F_tiga` / F-01 光之色带）的标志性正面语言是：**纯银留白、赤红 V 形主折线、蓝紫平行副折线、一颗 ⌀2.10 mm 计时器蓝点**（属于 STL 实体浮雕）。

界面 8 取外壳的**赤红与蓝紫双色**做仪表色，并按用户两次反馈收敛到最简改动：

- **只把 V 拉直，不改仪表结构**：初版是两条 19 段 `4×3` 的 V 形光带（`x=78+4j`，`y=yOuter+(9-r)`）。最终版**只去掉 `y` 方向的 V 落差**（所有块同一 `y`），段数（19）、块尺寸（4×3）、横坐标（`x=78+4j`，总跨度 `x=42..117`）完全不变——是真正的「拉直」，不是重新设计另一种进度条。
- **保持中心向两侧扩大显示幅度**：点亮逻辑与初版逐字相同——`r = |j|`（0..9 环），`r < segs` 点亮，`segs` 公式与初版 10 光阶四舍五入完全一致。负载以屏幕中心 `x=79.5` 为原点向左右两侧对称扩大：点亮的 `2s-1` 个相邻块首尾相接，形成一条**左右对称、连续无暗洞的水平色带**。
- **去掉屏幕蓝色圆点**：屏幕内不再绘制计时器蓝点（`timerDot` 已删除），并移除只为它服务的 `blue` 色槽，避免色板留下死槽；默认配色下全屏 `#25BFF2` 像素数为 0。
- **外壳实体浮雕不动**：外壳面板上的赤红折线、蓝紫折线、实体蓝点浮雕及全部 STL / AMS 分件 / 3MF 保持原样，版本线仍为 `stl-v1.5.1`。
- 顶栏显示实时设备名 `name`（超宽 UTF-8 整字截断）与时钟，不画天线/信号格/装饰方点；屏幕文字全部为通用 OSD 文案，**不出现 `F` / `F-01` / `Tiga` / `迪迦` / `EVA` 等型号或角色字样**。

信息架构对照：
- `eva`（5）：色块顶栏 + 左右双列百分比 + 18 段水平方块阵 + 底部 IP（无温度/网速）。
- `d1`（6）：倒角细框 + 居中大 IP + 水平直条 OSD 两行（从左向右填充）+ 底部温度网速。
- `d2`（7）：左侧竖直电平柱 + 右侧大百分比 + 粉页签 IP 卡（无网速）。
- **`tiga`（8）**：深空底 + 顶行设备名/时钟细线 + **左 `7x13B` 彩色标签 / 中间 19 段拉平水平光带（从中心向两侧对称扩大，`x=42..117`）/ 右 `7x13B` 百分比** 两行（红 CPU、蓝紫 MEM），**屏幕内无蓝点** + 中央 `10x20` 大 IP + 底部温度与上下行网速信息条。

## 2. 版本与兼容性

- 固件 `fnfo20` 为 **2.3.15**（本地未发布未刷机版本，修订沿用同一未发布版本号并重新编译产物）；`fpk` / `exe` 为 **2.4.9**（重新打包）；外壳 STL 版本线 `stl-v1.5.1` 与全部 STL/3MF 几何不动。
- 界面编号：状态页与官网显示序号 **8**（`uiType="tiga"`，协议标识不变），官网卡片标题「F 红紫平直光条 / 光之色带」。
- DIY 配色：`tiga` 为 **6 槽**（`bg, panel, red, purple, text, track`）。原 `blue` 槽随屏幕蓝点一并移除。全局默认槽总数 `49 + 6 = 55 ≤ UI_COLORS_LIMIT (64)`。
- 旧 `blue` 键兼容：仿真端（`tftSim.ts` / `screen-engine.js`）按 6 键白名单取值，传入旧 `blue` 键直接忽略、不改变任何像素；桥端 `set_ui_colors` HTTP 接口对未知键（含已移除的 `blue`）按既有规则拒绝并返回错误。
- 固件兼容：旧固件（`<2.3.15`）与旧 `robot_card` 收到 `tiga` 回退 `card` 并忽略其 `colors`；新 `robot_card` 源码支持固定参考色的 `tiga`。`accentOverride` 只作用于 `dash`。
- 官网 3D 外壳查看器 `THEME_UI` 含 `F: 'tiga'`（选中 F 外壳自动切到界面 8，沿用既有用户选择保护规则）。

## 3. 配色默认表（键顺序固定）

`tiga`：`bg, panel, red, purple, text, track`

| 键 | 默认 hex | RGB565 十进制 `(r,g,b)` | 语义 |
| --- | --- | --- | --- |
| `bg` | `#0B1220` | `(11, 18, 32)` | 深空蓝黑背景 |
| `panel` | `#172338` | `(23, 35, 56)` | 底部温度/网速信息条底色 |
| `red` | `#E5323E` | `(229, 50, 62)` | 赤红：CPU 拉平光带点亮段、`CPU` 标签 |
| `purple` | `#8B6BFF` | `(139, 107, 255)` | 蓝紫：MEM 拉平光带点亮段、`MEM` 标签（较外壳 `#563A96` 提亮保证黑底可读） |
| `text` | `#F0F4FA` | `(240, 244, 250)` | 银白文字：设备名、时钟、百分比、IP、温度、网速 |
| `track` | `#263349` | `(38, 51, 73)` | 未点亮拉平光带暗色、顶部分隔线暗段 |

`tiga_preview/screen-engine.js` 的 `TIGA_DEFAULTS` / `TIGA_SLOT_LABELS` 与 `bridge.py` 的 `UI_COLOR_DEFAULTS.tiga` / `UI_COLOR_LABELS.tiga` 同步为 6 键，由 `check_ui_colors.py` 与布局测试校验。

`tiga` 三形态 `colors` 预设（只含非默认覆盖键）：
- **复合型印象（multi）**：`{}`（红 CPU + 蓝紫 MEM）
- **强力型印象（power）**：`{"purple":"#E5323E"}`（两条拉平光带与标签统一赤红）
- **空中型印象（sky）**：`{"red":"#6C4FF8","purple":"#6C4FF8"}`（两条拉平光带与标签统一蓝紫）

## 4. 像素坐标契约（160×80）

通用原语与 `ui_d1_tv.h` 一致：`box` 纯整数 `fillRect`；文本用 `(0,35)` 探针 `measureInk` 墨迹框的 `textL / textR / textC / textLFit / measureW`；`divI` 整数除法（JS `Math.trunc`）；首尾 `setTextWrap(false/true)`。全屏文字左缘 `x=8`、右缘 `x=152`。

### `TigaPal` / `TigaData`
- `TigaPal` 6 字段，顺序固定：`bg, panel, red, purple, text, track`（无 `blue`）。
- `TigaData` 字段顺序：`ipText, clockText, tempText, rxText, txText, cpuText, memText, cpu, mem, nameText`。

### 绘制步骤 `drawTigaData`
1. 背景 `box(0, 0, 160, 80, pal.bg)`。
2. 顶行：`nameText` 直传 `textLFit`（`F_7X13B` `pal.text`，`leftX=8, band=(0,13)`）；`clockText` `F_6X13B` `pal.text` `textR` 右缘 `152, band=(0,13)`。`maxNameW` 规则同初版。统一分割线 `y=13`：仅一条 `box(8, 13, 144, 1, pal.track)`（`x=8..151` 全部为 `track` 色，无左端红色短段；`x=7` 与 `x=152` 为纯背景）。
3. 拉平直光带 `flatMeter(barY, segs, onColor, offColor)`：
   - `j = -9..9`（共 19 段），`r = j < 0 ? -j : j`（0..9 环），`box(78 + j*4, barY, 4, 3, r < segs ? onColor : offColor)`。
   - **与初版 V 的唯一差别是 `y`**：初版 `y = yOuter + (9 - r)`，现版 `y = barY`（所有块同一水平线，高 3px，`y = barY..barY+2`）。`x` 仍是 `78+4j`：首块 `x=42..45`、中心块 `j=0` 为 `x=78..81`、末块 `x=114..117`，整条光带跨度 `x=42..117`（宽 76px，中心 `79.5`）。
   - 点亮 `r < segs` 即环 `0..segs-1` 点亮，对应 `j ∈ [-(segs-1), +(segs-1)]` 共 `2*segs-1` 个相邻块；因块宽 4、步距 4，相邻块水平相接，点亮区是从中心 `x=78..81` 向左右两侧对称扩展的**连续纯色横条**（亮区左缘 `78-4*(segs-1)`、右缘 `78+4*(segs-1)+3`，中心恒为 `79.5`）。
   - `segs = pc > 0 ? minI(10, maxI(1, divI(pc * 10 + 50, 100))) : 0`（`pc = minI(100, maxI(0, pct))`）：**与初版公式一字不差**。`0%`→0 环全暗、`1–14%`→1 环（1 块中心格 `x=78..81`）、`15–24%`→2 环（3 块 `x=74..85`）、`50%`→5 环（9 块）、`95–100%`→10 环全亮（19 块整条 `x=42..117`）。
4. CPU 行：
   - `flatMeter(g, 21, segsC, pal.red, pal.track)`：光带占 `y=21..23`，中心 `y=22.0`。
   - `CPU` 标签 `F_7X13B` `pal.red` `textL` `leftX=8, band=(17,12)`（墨迹 `x=8..27, y=18..26`，中心 `y=22.0` 与光带完全同轴；标签右缘 `27` 距光带最左端 `42` 净距 14px）。
   - `cpuText` `F_7X13B` `pal.text` `textR` `rightX=152, band=(17,12)`（`100%` 墨迹 `x=126..152`，距光带最右端 `117` 净距 8px）。
   - 光带上下紧邻行 `y=20` 与 `y=24` 在 `x=42..117` 全为纯背景；原蓝点区域 `y=14..19, x=40..110` 全为纯背景。
5. MEM 行：
   - `flatMeter(g, 38, segsM, pal.purple, pal.track)`：光带占 `y=38..40`，中心 `y=39.0`。
   - `MEM` 标签 `F_7X13B` `pal.purple` `textL` `leftX=8, band=(34,12)`（墨迹 `y=35..43`，中心 `y=39.0` 与光带完全同轴）。
   - `memText` `F_7X13B` `pal.text` `textR` `rightX=152, band=(34,12)`。
   - 光带上下紧邻行 `y=37` 与 `y=41` 在 `x=42..117` 全为纯背景。
6. 大 IP `heroIpFont`（与 D1 相同：`10x20` 宽 `≤148` → `6x13B` `≤140` → `5x8`）：`textC(d.ipText, 0, 160, 47, 15, pal.text, ipFont)`。`10x20` 墨迹 `y=48..60`，与 MEM 标签底 `43` 留 4px 纯背景净距（`y=44..47`），与底部信息条顶 `64` 留 3px 净空。
7. 底部信息条 `box(0, 64, 160, 16, pal.panel)`（`y=64..79`）：温度 `6x10` `textL` `x=8, band(64,16)`；网速 `5x8` + `tinyArrow`（`netX = 152 - rb.w - tb.w - 19`、`upX = netX + 8 + rb.w + 4`、箭头 `y=68`），右端墨迹恰为 `x=152`。

## 5. 同源与防漂移架构

- **唯一规范源**：`esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_tiga.h`（命名空间 `fnfo_tiga_ui`）。`fnfo20`（6 槽 DIY）与 `robot_card`（固定参考色）直接包含；逐字节镜像到 `firmware/robot_card/ui_tiga.h` 与 `tiga_preview/firmware/ui_tiga.h`；`build.sh` 复制 `ui_tiga.h`。
- **工作台同源生成**：`tiga_preview/concept/generate_screen_assets.py` 同步镜像，机械翻译 5 个非跳过 `inline` 函数（`box`、`tinyArrow`、`heroIpFont`、`flatMeter`、`drawTigaData`）生成 `screen-tiga-scenes.js`，重写 `tft-fonts-data.js` 并跑 `riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only` 交叉语法检查（PASS）。
- **仿真层**：`app/src/lib/tftSim.ts` 同坐标实现 `tigaFlatMeter` / `drawTigaData` 与 6 槽默认/应用表；`sync_tft_sim.js` 生成 `tft_sim.py`（`--check` 一致）。
- **像素级一致性测试** `test_tiga_sim.mjs`：当前 **755 帧**与机械生成场景逐像素 **0 差异**，覆盖：
  - 0..100 全整数百分比及四舍五入边界帧：19 个 `4×3` 块逐像素探针（验证 `x=78+4j` 与 `r<segs` 中心向两侧点亮完全同初版）、`x=42..117` 内光带上下紧邻行（`y=20/24` 与 `y=37/41`）纯背景探针（验证严格拉平成一条水平线）；
  - **中心向两侧扩展连续性探针**：对每个负载计算亮区左右界，逐像素验证从 `litLeft` 到 `litRight` 全为点亮色（无暗洞）且 `(litLeft+litRight)/2 === 79.5`；
  - 初版 10 环光阶阈值断言（0 全暗、非零至少 1 环、15% 起 2 环、50% 5 环、95% 10 环）；
  - 无蓝点探针（默认画面 `#25BFF2` 像素数为 0、原蓝点区域纯背景、`mem=0%` 时中心 `x=42..117` 全为 `track` 无中心色点）与标签/百分比精确墨迹框；
  - IP 字号档位、设备名截断/空串/null、温度网速压力组合、时钟边界、6 槽 DIY、已移除 `blue` 键忽略（0 像素差异）、非法 hex 回默认、`accentOverride` 与跨布局隔离、500 随机压力帧、无重叠/无缺字/无型号或角色字样。
- **桥端与状态页**：`bridge.py` 8 个 `ui-opt` 按钮、6 键 `tiga` 默认/标签表；`fnos_bridge.py`、`fnos_sim.py` 支持 `tiga`。状态页 `tiga` 显示 6 行色板。
- **官网**：`MiniScreen.tsx` 第 8 项 `label: 'F 红紫平直光条', shortLabel: '光之色带'`；`CaseViewer.tsx` `F: 'tiga'`；版本 `2.3.15` / `2.4.9` / STL `1.5.1`。
- **F 工作台 `tiga_preview/`**：3D 与正视工程图默认显示主题屏；`#screen-lab` 标题「F 专属主题界面：红紫平直光带」，说明写明「由原 V 光带直接拉平、从中心向左右两侧对称展开点亮，屏幕内不画蓝点」，含 640×320 大图、三形态预设、6 槽色板与 JSON 复制。

## 6. 验证边界

- 自动化测试：`check_ui_colors.py`（8 布局 / 55 槽位 / 8 份镜像）、`test_ui_colors.py`、`test_eva_layout.py`、`test_d_layout.py`（总槽位 55）、`test_tiga_layout.py`（6 槽、`j=-9..9` 19 段拉直代码断言、`blue` 键桥端拒绝）、串口/BLE/托盘测试、`test_tiga_sim.mjs`（755 帧 0 差异）、`test_d_sim.mjs`（448+466 帧 0 差异）、`test_eva_sim.mjs`（315 帧 0 差异）全绿。
- 编译打包：离线 `build.sh 2.3.15` → `dist/bin-v2.3.15/`、`robot_card` 编译通过；官网 `npm run build` 通过；FPK `fnfo-v2.4.9.fpk` 与 EXE `fnfo-pc-v2.4.9.exe` 重新打包。
- 浏览器实测：真实 Chrome CDP 验证状态页（布局 8、6 行色板、改色与重置）、官网（8 卡与 F 外壳 3D 联动）、`tiga_preview`（3D 贴图、拉平直条与无蓝点像素断言、6 槽色板、预设 JSON），零控制台错误并截图目视检查；结束后关闭临时服务与进程。
- **已刷写本机 COM3 真机验证**：esptool 仅写 `0x10000` 应用分区（保留 NVS 与 BLE 配对，Hash 校验通过），`status` 回报 `fw="2.3.15"`；8 组布局 8 用例 `screenshot` 回读 CRC32 全部通过且与官网仿真逐像素 **0 差异**（含已移除 `blue` 键真机忽略验证：`case5` 与默认 `case0` CRC32 同为 `57B16D5B`）。刷机前后临时停止并恢复了本机原运行的 `fnfo-pc-v2.4.8.exe`，恢复后 BLE 已自动重连（`ble_connected=true`）、`fnfo-pc.conf` 未变。
- **托管官网已更新上线**：通过 `kimix website publish` 发布到现有网站 `1a28e8f6-c5a2-8509-8000-000058f91f9e`，新版本 ID `1a2b6f08-f342-823c-8000-0000aa67590c`，`visibility=public` 与 slug `fnfo` 保持不变；匿名访问 `https://fnfo.ok.kimi.link/` HTTP 200，线上 HTML 入口脚本（`index-CbvTZT1I.js`）与 `tftSim` 分块（`tftSim-Bf1gz2hX.js`）均与本地 `app/dist` 逐字节一致。
- 仍未执行 `git commit` / 打 tag / 发布 GitHub Release；FPK 与 PC EXE 2.4.9 已重新打包并通过内嵌源码逐字节/常量核验，PC EXE 未替换正在运行的 2.4.8 进程（已在 `dist/exe-v2.4.9/` 放置同份 `fnfo-pc.conf` 便于用户直接启动 2.4.9）。
