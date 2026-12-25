# D1 / D2 小电视主题界面布局设计

> 状态：自动执行模式定稿（用户请求「为D1、D2设计对应主题的界面布局」，参照 E 型号界面 5 `uiType="eva"` 的全链路落地先例）。
> 约束：不执行任何未授权的 `git add` / `git commit` / 分支操作；不刷写真实硬件；工作目录限定 `C:\pss\Fnfo`。

## 1. 目标与版本

- 新增两个独立 `uiType` 布局，延续状态页纯序号命名（界面编号 = 1..7）：
  - **界面 6 `uiType="d1"`**：D1 内嵌小电视 · 蓝青复古电视 OSD 布局。
  - **界面 7 `uiType="d2"`**：D2 外伸小电视 · 品牌粉信号电平台布局。
- 信息架构刻意拉开差异，不做同布局换色：
  - `eva`（界面 5）：色块顶栏 + 左右双列大百分比 + 12 段方块阵 + 底部 IP 条。
  - `d1`（界面 6）：1px 倒角内嵌细框（呼应 D1 内嵌不越界）+ `fnOS`/时钟 + 纯净居中 `10x20` 大 IP + 两行电视音量条式 OSD 仪表（标签-轨道-百分比同行）+ 底部温度与上下行网速信息条（无天线/方点装饰）。
  - `d2`（界面 7）：左侧两根 10 段竖直 LED 电平柱（底向上点亮，CPU 品牌粉 / MEM 信号青）+ 右侧同色系大号百分比、`fnOS`/时钟 + 右下粉色页签 IP 卡 + 左下居中温度读数（无信号格图标/温度小方块）。
- 屏幕文字全部为通用 OSD 文案（`fnOS`、`CPU`、`MEM`、百分比、时钟、IP、`°C` 温度、`B/K/M` 网速），不出现 `D1`/`D2` 型号字样。
- **按用户标注图定稿修订**：去掉 6 处装饰（D1 像素 V 天线、IP 左右粉色方点、温度小方块；D2 顶栏信号格图标、温度小方块；保留 D2 IP 卡左侧粉色页签）。D1 随之移除不再使用的 `pink` 色槽（D1 6 槽 / D2 7 槽，总计 36+13=49 槽），下方坐标与色表已同步为最终版。
- 版本：固件 `fnfo20` 升级为 **2.3.10**；`fpk` / `exe` 统一升级为 **2.4.2**；外壳 STL 版本线 `stl-v1.5.0` 不动。
- 兼容性：旧固件（`<2.3.10`）收到 `d1`/`d2` 按既有白名单回退 `card` 并忽略其 `colors`；`robot_card`（1.x 纯串口固件源码）同步支持 `d1`/`d2` 固定参考色；`accentOverride` 只作用于 `dash`，不污染 `d1`/`d2`。

## 2. 配色槽位（D1 6 槽 + D2 7 槽，总计 36 + 13 = 49 ≤ `UI_COLORS_LIMIT` 64）

### D1（键顺序固定：`bg, panel, cyan, label, text, dim`）
- `bg` `#071C29` 深海蓝背景（也是进度条刻度切口色）
- `panel` `#0E2C40` 底部信息条底色
- `cyan` `#23ADE5` 蓝青主色（内嵌细框、进度条填充、顶部分隔短线）——取自 D1 面板色
- `label` `#7CD6F7` 浅青标签（`CPU`/`MEM` 文字）
- `text` `#F7FBFF` 柔白文字（`fnOS`/时钟/IP/百分比/温度/网速）
- `dim` `#16435C` 暗轨道与分隔线

### D2（键顺序固定：`bg, panel, pink, cyan, label, text, track`）
- `bg` `#1A0D17` 深莓背景
- `panel` `#33172B` 右下 IP 卡片底色
- `pink` `#FB7299` 品牌粉（CPU 电平柱点亮段、CPU 百分比、`fnOS`、IP 左页签）——取自 D2 面板色
- `cyan` `#23ADE5` 信号青（MEM 电平柱点亮段、MEM 百分比）
- `label` `#F3B8CB` 淡粉标签（柱顶 `CPU`/`MEM` 标签）
- `text` `#FFF8FA` 亮白文字（时钟、IP、温度值）
- `track` `#3D2138` 电平柱暗槽与分隔线

## 3. 像素坐标契约（160×80）

通用原语：`box` 纯整数 `fillRect`；文本统一用 `(0,35)` 探针 `measureInk` 墨迹框的 `textL/textR/textC`；整数除法统一 `divI`（截断向零，与 C++ 一致）；开头 `setTextWrap(false)`、结尾 `setTextWrap(true)` 防异常长串折行。`cpu`/`mem` 为四舍五入整数百分比，分段/进度宽度由该整数计算。

### D1 `drawD1Data`
- 背景铺满 `bg`；`innerFrame` 画 1px 倒角框（顶/底 y=1/78 x=2..157，左/右 x=1/158 y=2..77，四角 2×2 补角块 `(2,2),(157,2),(2,77),(157,77)` 起点处 1×1——即四角各补 1 像素形成 1px 斜角阶梯环）。
- 顶行：`fnOS` `7x13B` `text` 左对齐 x=10，band `(4,11)`；时钟 `6x13B` `text` 右对齐 x=150，band `(4,11)`（不画像素 V 天线）。
- 分隔线 y=17：`dim` x=10..149（w=140），左段 `cyan` x=10..33（w=24）。
- 大 IP：`heroIpFont`（`10x20` 墨迹宽 ≤148 → `10x20`；否则 `6x13B` ≤140 → `6x13B`；再超 → `5x8`），`textC` 于 `(x0=0,w=160,y0=20,h=21)` 纯净居中，`text` 色，不画两侧方点。所有合法 IPv4（含 `255.255.255.255` 宽 148px）均保留 `10x20` 大字。
- 两行 OSD 仪表 `osdMeterRow`（`label` 在 x=10 用 `6x10` `label` 色；值在右对齐 x=150 用 `6x13B` `text` 色，band 高 10；轨道 `x=34, w=86, h=6` 于 `barY`，`dim` 底 + `cyan` 填充宽 `divI(86*clamp(pct,0,100)+50,100)`，并在 x=56/77/98 画 1px `bg` 刻度切口）：
  - `CPU`：`yBand=43, barY=45`
  - `MEM`：`yBand=55, barY=57`
- 底部信息条 `box(4,66,152,11,panel)`：
  - 温度：`tempText` `6x10` `text` 色左对齐 x=10，band `(66,11)`（不画小方块）。
  - 网速（`5x8`）：先设 `5x8` 字体测 `rb.w/tb.w`，`netX = 150 - rb.w - tb.w - 19`；`netX` 处画 5×8 下箭头，`netX+8` 画 `rxText`（band `(66,11)`），`upX = netX+8+rb.w+4` 处画 5×8 上箭头，`upX+8` 画 `txText`（右端墨迹恰在 x=150，最宽 5 字符速率下净组左端 ≥83，与温度右端 ≤38 留 ≥45px 净空）。

### D2 `drawD2Data`
- 背景铺满 `bg`。
- 左区双竖直 10 段电平柱：
  - 标签 `textC`：`CPU` 于 `(x0=0,w=30)`（中心 15）、`MEM` 于 `(x0=22,w=30)`（中心 37），band `(4,11)`，`5x8` `label` 色。
  - 电平柱：第 1 柱 x=9（w=13，`pink`），第 2 柱 x=31（w=13，`cyan`）；行 `i=0..9` 的 `y=16+i*5`（高 4px，间距 1px，y=16..64）；`fromBottom = 9 - i`，`fromBottom < segs` 点亮为对应色，否则 `track` 色；`segs = clamp(divI(clamp(pct,0,100)*10+50, 100), 0, 10)`（四舍五入、底向上点亮）。
  - 温度：`tempText` `6x10` `text` 色 `textC` 居中于 `(x0=0,w=52,y0=67,h=11)`（中心 x=26，不画温度小方块）。
  - 竖分隔线 `box(53,5,1,71,track)`。
- 右区顶行：`fnOS` `7x13B` `pink` 左对齐 x=60，band `(4,12)`；时钟 `6x13B` `text` 右对齐 x=156，band `(4,12)`；不画顶栏信号格图标。分隔线 `box(60,18,97,1,track)`。
- 右侧大读数：`cpuText` `10x20` `pink` 左对齐 x=60，band `(22,20)`（墨迹 y=25..37）；`memText` `10x20` `cyan` 左对齐 x=60，band `(43,20)`（墨迹 y=46..58）。
- 右下 IP 卡：`box(58,65,100,14,panel)` + 左页签 `box(58,65,3,14,pink)`；IP `6x13B` 墨迹宽 `≤90`（含 `192.168.1.6` 66px、`192.168.100.200` 90px）用 `6x13B`，否则 `5x8`；`text` 色左对齐 x=64，band `(65,14)`（`6x13B` 时右端 ≤153，距卡右缘 157 至少 4px）。

## 4. 源码同源与防漂移架构

- **规范源（唯一绘制源码）**：`esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_d1_tv.h` 与 `ui_d2_tv.h`（命名空间分别为 `fnfo_d1_ui` / `fnfo_d2_ui`，互不冲突，可同时包含）。
  - `fnfo20` 与 `robot_card` 直接 `#include` 并持有经脚本同步的逐字节镜像；`check_ui_colors.py` 校验镜像字节一致。
  - `build.sh` 把两份新头文件一并复制进临时 sketch。
- **网页/工作台同源生成**：`d_tv_preview/concept/generate_screen_assets.py`
  1. 同步 `robot_card` 与 `d_tv_preview/firmware/` 头文件镜像；
  2. 从两份规范头文件机械翻译 `inline` 绘制函数生成 `d_tv_preview/screen-d1-scenes.js` 与 `screen-d2-scenes.js`；
  3. 从 `app/src/lib/u8g2Fonts.ts` 解码所需 U8g2 字库生成 `d_tv_preview/tft-fonts-data.js`（ASCII + `°`），并用已验证的 `eva_preview/tft-fonts-data.js` 共享字形逐字比对自校验；
  4. 用 `riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only` 对同时包含两份头文件的测试 TU 做交叉语法检查。
- **像素级一致性测试**：`source_data_app/fpk/tools/test_d_sim.mjs` 对比 `tftSim.ts`（`renderTftFrame`）与由生产头文件机械生成的场景（`PixelCanvas`）：分段/进度全部阈值与四舍五入边界、全部 IPv4 宽度与 IP 降字号阈值、温度有/无与 `°C`、各种 `fmtRate` 边界（含 5 字符 `1000K`）、UTC+8 时钟边界与 `ts<=0` 空时钟、默认/全量/部分/未知键（含已移除的 d1.pink 被忽略）/非法 hex 回默认与跨帧无残留、`accentOverride` 隔离；并断言文字墨迹框无重叠、无字符缺失。
- **官网**：
  - `screenLayout.ts` `UiType` 加 `'d1' | 'd2'`；`MiniScreen.tsx` 布局按钮为 `1..7`（`grid-cols-7`）；`Hero.tsx`、`Protocol.tsx` 文案更新。
  - `CaseViewer.tsx` 用统一 `THEME_UI = { D1: 'd1', D2: 'd2', E: 'eva' }` 自动联动 3D 屏贴图与首屏仿真：只在当前仍保持自动切换的 `uiType` 时于离开主题壳后恢复原布局；用户手动改过布局或进入前已手动选中目标布局时不覆盖用户选择；D1↔D2↔E 之间直接切换保留最初保存的用户布局。
- **状态页（FPK / EXE 共用 `bridge.py`）**：`UI_TYPES`、`UI_COLOR_DEFAULTS`（50 键 ≤64）、7 个中文配色标签、`UI_LAYOUT_NAMES`（`d1:"6"`, `d2:"7"`）、HTML 第 6/7 缩略图按钮（`aria-label="布局 6/7"`）、`UI_COLOR_LABELS`（D1 6 键、D2 7 键）。EXE 默认窗口宽保持 `960`（窄窗用既有圆形悬浮箭头/滚轮/拖拽/方向键横向滚动，支持点击/键盘自动滚入视野），加宽窗口后自动居中全部 7 图且无溢出箭头。`app_helper.sh` 的 `update_conf` 已保留 `UI_TYPE` 与 `UI_COLORS`（测试覆盖 `d1`/`d2` 连续重启不丢）。
- **独立脚本**：`source_data_app/bridge/fnos_bridge.py` 与 `fnos_sim.py` 的 `UI_TYPES` 加入 `d1`/`d2`，`fnos_sim.py` `cycle` 轮播 7 款（每 8 秒）。
- **D1/D2 设计工作台 `d_tv_preview/`**：
  - 新增像素级渲染器 `screen-engine.js`（U8g2 点阵 + 与固件一致的度量/wrap 规则）。
  - 控制面板「屏幕预览」新增 `主题数据屏`（`data-screen="theme"`）：D1（`relief`）渲染 `d1`、D2（`ears`）渲染 `d2`（像素最近邻 4 倍绘制，上下 17px 用主题 `bg` 补齐物理视窗比例，不拉伸像素）；A 保持原 `system` 示意。
  - 新增 `#screen-lab`「D1 / D2 主题界面」区块：并排展示界面 6 与界面 7 大图（640×320，与生产头文件同源场景渲染）、7 槽色板及十六进制值、`uiType`/布局编号/固件与应用版本要求说明（D1 6 槽、D2 7 槽色板），以及「在 3D 上查看」联动按钮。

## 5. 验证与交付边界

- `check_ui_colors.py`、`test_ui_colors.py`、更新后的 `test_eva_layout.py`（适配新 `UI_TYPES` 与版本号，保留 E 布局全部断言）、新增 `test_d_layout.py`、`test_eva_sim.mjs`、新增 `test_d_sim.mjs`、`test_serial_capture.py` 全绿。
- `sync_tft_sim.js` 重新生成 `tft_sim.py` 并通过 `--check`。
- `arduino-cli` 全量编译 `fnfo20`（`build.sh 2.3.10` → `dist/bin-v2.3.10` 及 SHA256 校验）与 `robot_card`。
- `cd app && npm run lint && npm run build`。
- `fpk` 打包（`fnfo-v2.4.2.fpk`）与 EXE 打包（本机 PyInstaller 可行则产出 `dist/exe-v2.4.2/`）。
- Chrome headless CDP 真实页面验证状态页（7 按钮、`d1`/`d2` 切换持久化、7 色 DIY 改色与重置、960 溢出滚动与宽窗单行居中）、官网（按钮 1..7、点击 6/7 像素帧与 JSON 流、D1/D2/E 外壳自动联动与不覆盖用户手改）、`d_tv_preview`（`theme` 模式随 D1/D2 切换、`#screen-lab` 双主题大图与 7 色板、无控制台错误），截图保存到 `working_files/` 并目视检查。全程临时服务在脚本结束时关闭，不遗留后台进程。
- 真机验证已完成：`fnfo20` 2.3.10 已刷入 COM4，界面 6/7 共 17 组回读帧与仿真逐像素 0 差异、CRC32 全通过。
