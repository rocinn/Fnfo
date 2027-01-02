# esp32c3_mini_0.96tft：fnOS 状态显示屏方案（ESP32-C3 Super Mini + 0.96 寸彩屏；串口 / 蓝牙 BLE 双通道推送）

> 本文为 `esp32_screen/esp32c3_mini_0.96tft` 硬件子项目的方案说明；项目总览与仓库结构见仓库根 [README](../../README.md)。

> **Fnfo 2.1**：数据通道只有两种——**USB 串口**（第 1 通道，默认，插上即用）与**蓝牙 BLE 加密推送**
> （第 2 通道，乐鑫 protocomm Security 1）。2.0 的 Wi-Fi HTTP 推送、蓝牙配网、设备 HTTP API、mDNS
> 已全部移除：设备不再联网，NAS 配置保持不变即可工作。
> 固件用 `firmware/fnfo20/`（烧录要点见 6.1），串口模式与 1.x 完全兼容；串口 / BLE 两通道
> 独立开关（可同时推送），由状态页切换。

## 1. 方案概述

在 fnOS NAS 上插一块 ESP32-C3 Super Mini 开发板 + 0.96 寸 SPI 彩屏小屏（ST7735S），实时显示 NAS 的 IP 地址、CPU/内存占用、CPU 温度、运行时间、网络速度和当前时间。

```text
┌────────────┐  USB线(供电+数据)   ┌──────────────┐   SPI   ┌───────────────┐
│  fnOS NAS  │ ──────────────────► │    ESP32     │ ──────► │ 0.96寸 彩色TFT │
│            │  ①串口 115200       │  读JSON刷新  │         │ ST7735S 160x80 │
│ bridge脚本 │  每1秒一行JSON      │              │         │               │
│            │  ②蓝牙 BLE          │              │         │               │
└────────────┘  Security 1 加密    └──────────────┘         └───────────────┘
```

**为什么不走 fnOS API**：fnOS 内部接口是 WebSocket + RSA/AES 加密协议，且开启两步验证后程序登录受限。本方案直接读取 Linux 的 `/proc`、`/sys`，零依赖、零账号、抗协议升级。

**为什么默认走 USB 串口**：一根线供电+传数据，不受路由器影响，NAS 重启屏自动恢复，无需任何配网。蓝牙 BLE 作为第 2 通道用于不便走线的场景（Security 1 加密传输，免配网免路由器）。

## 2. 硬件清单

| 物品 | 说明 |
| --- | --- |
| ESP32-C3 Super Mini | 开发板，原生 USB（无外挂串口芯片），自带蓝牙 BLE |
| 0.96 寸 SPI 彩屏 | 8 针 ST7735S，80×160（横向使用），4 线 SPI，65K 色 |
| USB 数据线 | 连 NAS USB 口，建议 2 米内（串口通道必需；BLE 通道也由 USB 供电） |

> **换板提示**：若改用 **ESP32-C3 Pro Mini**（板身 18×24 mm 实测，比 Super Mini 长），原 22.6 mm 板坑放不下；专用 24 mm 板坑底板与装配说明见姊妹目录 [esp32c3_pro_mini_0.96tft](../esp32c3_pro_mini_0.96tft/README.md)，上盖/前面板（A~F）与本节固件、接线均可直接复用。

### 彩屏接线（与烧录时一致）

| 彩屏 | ESP32-C3 Super Mini |
| --- | --- |
| GND | GND |
| VCC | 3V3 |
| SCL | GPIO9 |
| SDA | GPIO8 |
| RES | GPIO10 |
| DC | GPIO4 |
| CS | GPIO5 |
| BLK | GPIO3（丝印 `3`，PWM 调光/真开关，2.3.17+ 固件默认）；也可接 3V3 常亮（需把 `TFT_BL_PIN` 改 `-1`） |

> 注：GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，请勿另作他用。SCL/SDA 与 OLED 版接线相同，可直接换屏。
> 背光位置参考（Type-C 口朝上俯视芯片面）：左侧从上往下为 `5V / G / 3.3 / 4(DC) / 3(BLK)`，GPIO3 在左侧第 5 针、紧挨 DC 下方。`TFT_BL_PIN = 3` 时若 BLK 仍接 3V3，背光 LED 不经过 GPIO 故滑块不能调 LED 亮度，需把 BLK 挪到丝印 `3`；改接 3V3 直供又想保留熄屏功能时把 `TFT_BL_PIN` 设为 `-1`，此时用面板 `DISPON/DISPOFF` 控亮/熄屏（背光 LED 仍有微光）。

## 3. 屏幕布局

数据页由 JSON 的 `uiType` 字段切换（固件缺省/非法值回退 `card`），共 8 款（状态页/官网按 1–8 序号显示）：

> 2.3.1 排版校准：全部数据页文字改用精确墨迹框做左/右/居中对齐（探针 `(0,35)` 避开库 `getTextBounds` 初值偏差），页脚文字墨迹底收在 ≤75 行避开面板底部裁切，修复旧版顶栏 IP 偏出蓝条、个位数百分比偏移、名称与时钟高低不齐等问题；`uiType` 收到后按 `name` 字段显示设备名称（不写死 `fnOS`），`dash` 底部只显 IP 无「在线」字样。
>
> 2.3.14 页脚微调：1 `default` / 2 `card` / 3 `bars` 底部文字行带改为完整底部区域（分隔线以下 `57..79` / 页脚色块 `59..79` / 页脚色块 `65..79`），替代原先偏上的窄行带（`59,17` / `60,15` / `65,13`），左右两段文字在各自底部黑色/深色区域内按墨迹精确上下居中（同步 `tftSim.ts` 与 `robot_card`）。已在 COM3 真机刷写 2.3.14 并回读 11 组用例（中英文名称、长运行时间、15 位 IP、无温度 `--`、DIY 配色）CRC32 全通过且与仿真逐像素 0 差异。

1. **`card` 分区卡片**（固件默认）：

   ```text
    ▓▓▓▓▓▓ 192.168.5.135 ▓▓▓▓▓▓   ← 蓝底白字横条（IP）
   ░ CPU     33% ░│░ 内存   32% ░  ← 白底左右分区：标签灰字 + 彩色数值（CPU 绿 / 内存橙）
    ▓▓▓▓ fnos        9天14时 ▓▓    ← 深灰页脚条：左设备名称（name）/ 右运行时间（2.2.3 起）
   ```

2. **`default` 经典三段式**：顶行 `CPU x%` 居左、`内存 y%` 居右（2.3.4 起，原为居中连排）→ 分隔线 + 大号居中 IP + 分隔线 → 页脚左设备名称右运行时间。
3. **`bars` 进度条卡片（2.3.0 新增）**：顶栏蓝条高 16px / 白底三行区高 49px（三行 16 / 16 / 17px，进度条高 7px）/ 页脚色块高 15px。

   ```text
    ▓▓▓▓▓▓ 192.168.5.135 ▓▓▓▓▓▓   ← 蓝底白字 IP 横条
   ░ CPU [████░░░░░░]  33% ░       ← 白底：CPU 绿进度条 + 绿色百分比
   ░ 内存 [███░░░░░░░] 32% ░       ← 白底：内存蓝进度条 + 蓝色百分比
   ░ 温度 45°C      ↓7.6K ↑51K ░    ← 白底：左温度（cputemp，无传感器显 --）/ 右上下行速率
    ▓▓▓▓ fnos        9天14时 ▓▓     ← 深灰页脚：左设备名（name）/ 右运行时间
   ```

4. **`dash` 深色仪表盘（2.3.0 新增，2.3.1 校准版式，无「在线」字样）**：顶栏名称行高 14px（无圆点、无下方分割线）+ 下方三行大字区与加粗进度条。

   ```text
    fnos                   23:11   ← 深蓝黑底：左设备名（name，左对齐）/ 右时钟（ts 换算，默认 UTC+8，宏 FNFO_UTC_OFFSET_SEC 可调）；无圆点、无分割线
    CPU                   23%      ← 灰蓝标签 + accent 蓝百分比（14px 行带居中）
    [████░░░░░░░░░░░░░░░░]         ← accent 蓝通栏进度条（高 6px，轨道稍亮保证可见）
    内存                  41%
    [██████░░░░░░░░░░░░░░]
    ↓3.2M ↑480K   192.168.5.135    ← 底部大号粗体 6x13B：左上下行速率 / 右 IP（不显示「在线」字样；15 位超长 IP 自动降一档字号保间距）
   ```

5. **`eva` E 型号唯一参考数据屏（2.3.9 新增，`uiType="eva"`，状态页/官网界面 `5`）**：直接调用共享头文件 `ui_eva01_reference.h` 的 `fnfo_eva_ui::drawEvaData`，与 `eva_preview` 同源；屏幕文字为实时设备名（推送 `name`，顶栏左侧替代原写死 `fnOS`，超宽自动截断）、时钟、`CPU`、`内存`、百分比、`IP`（已去掉 `SYS` 与 `SYNC OK`），不出现角色名称或 `01` 编号。

   ```text
   ▮ my-nas                 22:36  ← 紫罗兰 15px 顶栏 + 左 3px 翠绿识别条 + 白字实时设备名 name（左，7x13B）/ 时钟（右，ts + UTC+8）
    CPU                    23%      ← 左列翠绿 CPU 标签（7x13B，2.3.12 起大一号）+ 右对齐大百分比（10x20，右缘 x=75）
   ▪▪▪▪▪▪▪▪▪▪░░░░░░ │ ▪▪▪▪▪▪▪▪░░   ← 18 段 3×7 细颗粒条（步距 4px，y=44..50）：CPU 翠绿、内存暖橙，末两段高负载提醒色；x=80 中缝至 y=50
    内存                   41%      ← 右列暖橙内存标签（WQY14，x=84）+ 百分比（右缘 x=154）
    192.168.1.6                     ← 底部深色信息条（y=56 起 1px 紫分割线 + 24px 高面板）：9x15B IP 墨迹 y=64..74，无右侧方块
   ```

   - IP 字号（2.3.12 起）：量宽时 `setTextWrap(false)` 防折行失真；墨迹宽 `≤138px` 统一用 `9x15B`（墨迹高 11px，含 15 位 `255.255.255.255` 宽 134px 在内的全部 IPv4 均不跳字号）；超长非标准串依次降 `6x13B`（`≤146px`）、`5x8`，均不画右端指示块。
   - DIY 配色 7 槽：`bg`（背景 `#1B1028`）、`panel`（底部状态条 `#2D1A44`）、`purple`（顶栏/分隔线紫 `#9359E2`）、`lime`（翠绿强调 `#18C96B`）、`orange`（暖橙强调 `#F59216`）、`text`（文字/数值/IP `#FFFFFF`）、`dim`（暗槽/中缝 `#422863`），默认色与 `eva_preview` 的 `classic` 完全一致。
   - 同一份 `ui_eva01_reference.h` 也接入纯串口 `robot_card`（固定参考配色，不解析 `colors`）。旧版 `fnfo20` 与旧版 `robot_card` 收到 `uiType="eva"` 会按原有白名单回退 `card` 并忽略 EVA 配色键，不会报错。已在真机（COM7，固件 2.3.12）刷写并通过 `screenshot` 回读 CRC32 校验与逐像素 0 差异确认。

6. **`d1` D1 内嵌小电视「蓝青复古电视 OSD」布局（2.3.10 新增，`uiType="d1"`，状态页/官网界面 `6`）**：直接调用共享规范头文件 `ui_d1_tv.h` 的 `fnfo_d1_ui::drawD1Data`，由 `d_tv_preview/concept/generate_screen_assets.py` 同步镜像并机械生成 `d_tv_preview` 场景；屏幕文字为实时设备名（推送 `name`）与通用 OSD 文案（`CPU`、`MEM`、百分比、时钟、IP、`°C` 温度与网速数值），不含 `D1` 型号字样。

   ```text
   ┄┄┄┄┄┄┄┄┄┄┄┄┄┄ 1px 倒角内嵌细框（cyan，x=1..158 / y=1..78）┄┄┄┄┄┄┄┄┄┄┄┄┄┄
    my-nas                    22:36   ← 左实时设备名 name（x=10，超宽截断）/ 右时钟（右缘 x=150），均 text（band y=4..14）
    ────（左 24px cyan 短线 + dim 分隔线 y=17，x=10..149）
        192.168.1.6                 ← 纯净居中 10x20 大 IP（band x0=0,w=160,y0=20,h=21），无两侧方点
    CPU  [███│░░│░░│░░]     23%      ← 左标签 6x10 label + x=34..119 轨道（dim/cyan + 3 处 bg 刻度切口）+ 右值 6x13B text
    MEM  [██│░░░│░░│░░]     41%      ← 与 CPU 行同构（yBand 分别为 43 / 55）
    45°C                 ↓3.2M ↑480K ← panel 信息条（x=4..155, y=66..76）：左温度（x=10），右箭头+上下行（右墨迹到 x=150）
   ```

   - IP 字号：`10x20` 墨迹宽 `≤148px` 用 `10x20`（含 `255.255.255.255` 宽 148px 在内的**全部合法 IPv4** 均为大字）；否则 `6x13B`（`≤140px`），再超降 `5x8`。屏幕不画像素 V 天线、IP 两侧方点或温度小方块，无粉色色槽。
   - 仪表与底栏：进度填充宽 `divI(86*clamp(pct,0,100)+50,100)`（`pct` 为四舍五入整数百分比）；温度有传感器显四舍五入整数 `°C`、无传感器显 `--`；网速用 `fmtRate` 紧凑格式配 5×8 像素上下箭头，最宽 5 字符速率（如 `1000K`）也不与左侧温度重叠。
   - DIY 配色 6 槽（顺序固定）：`bg`（背景 `#071C29`）、`panel`（底部信息条 `#0E2C40`）、`cyan`（内框/进度条 `#23ADE5`）、`label`（CPU/MEM 标签 `#7CD6F7`）、`text`（文字/数值/IP `#F7FBFF`）、`dim`（轨道/分隔线 `#16435C`）。

7. **`d2` D2 外伸小电视「品牌粉信号电平台」布局（2.3.10 新增，`uiType="d2"`，状态页/官网界面 `7`）**：直接调用共享规范头文件 `ui_d2_tv.h` 的 `fnfo_d2_ui::drawD2Data`（同由生成脚本同步镜像并机械生成网页场景）；屏幕文字同样不含 `D2` 型号字样。

   ```text
    CPU MEM  │ my-nas    22:36       ← 左：6x10 淡粉标签 label（2.3.13 起由 5x8 加大一号）；右：粉色实时设备名 name + 白时钟（右缘 x=156）
    ─  ─     │ ───────────────────
    ─  ─     │ 23%                    ← 两根 25 段细颗粒竖直电平柱（x=9 粉 pink / x=31 青 cyan，w=13，y=16..64，段高1步距2）
    █  █     │                        │   底向上点亮 segs=clamp((pct*25+99)/100,0,25)（单段 4% 向上取整），暗槽 track
    █  █     │ 41%                    ← 右侧同色 10x20 大百分比（CPU pink / MEM cyan）
      45°C   │ ┃192.168.1.6          ← 左下居中温度（无小方块）；右下 IP 卡（panel 底 + 左 3px pink 页签）
   ```

   - 细颗粒与标签微调（2.3.13 起）：`CPU`/`MEM` 标签由 `5x8` 升至 `6x10`（墨迹 17×7，band 不变 `(0,30,4,11)` / `(22,30,4,11)`，两标签净距 ≥3px、底缘距柱顶 ≥3px）；竖直电平柱由 10 段（段高 4、间距 1）细化为 **25 段**（段高 1、间距 1、步距 2，`y=16..64` 总跨度不变），每段对应 4% 向上取整——`0%` 全暗、`1%` 起即亮首格（`1–4%`→1 格、`5–8%`→2 格、`9–12%`→3 格），解决 10 段四舍五入下 `1–4%` 个位数负载一格不亮的问题。已在 COM7 真机刷写 2.3.13 并回读 11 组用例（`0/1/3/4/5/7/8/100%`、四舍五入、15 位 IP、无温度 `--`、7 槽 DIY 配色）逐像素 0 差异且 CRC32 全通过。

   - 左下温度：`textC` 居中于左区 `x0=0, w=52`（中心 x=26），`6x10` `text` 值 `45°C` / `--`，不带小方块；顶栏也不画信号格图标。
   - IP 字号：按 `6x13B` 实际墨迹宽 `≤90px` 保留大字（`192.168.1.6` 66px、`192.168.100.200` 与 `255.255.255.255` 均 90px 均保留大字），超宽降 `5x8`，左对齐 x=64（不与 x=58..60 粉色页签相碰）。
   - DIY 配色 7 槽（顺序固定）：`bg`（背景 `#1A0D17`）、`panel`（IP 卡片底色 `#33172B`）、`pink`（品牌粉/CPU 电平与数值等 `#FB7299`）、`cyan`（信号青/MEM 电平与数值 `#23ADE5`）、`label`（柱顶标签 `#F3B8CB`）、`text`（时钟/IP/温度 `#FFF8FA`）、`track`（暗槽/分隔线 `#3D2138`）。

   - D1/D2 共同说明：两份头文件均已接入 `fnfo20`（D1 6 槽、D2 7 槽 DIY）与纯串口 `robot_card`（固定参考配色、不解析 `colors`），并由 `check_ui_colors.py` 与 `test_d_sim.mjs` 校验镜像与逐像素一致性（含随机压力帧在内 D1 共 448 帧、D2 共 466 帧均 0 差异）。`accentOverride` 只作用于 `dash`，不影响 `d1`/`d2`。旧版固件（`<2.3.10`）收到 `d1`/`d2` 会按原有白名单回退 `card` 并忽略对应配色键，不会报错。已在 COM4 真机刷写 `fnfo20` 2.3.10 并回读界面 6/7 共 17 组帧（含默认色、D1 6 槽 / D2 7 槽 DIY、已移除 `pink` 键忽略、非法 hex 回默认、IP 档位与分段边界），与仿真逐像素 0 差异且截图 CRC32 全通过。

8. **`tiga` F 光之色带平直光条屏（2.3.15 新增，`uiType="tiga"`，状态页/官网界面 `8`）**：直接调用共享规范头文件 `ui_tiga.h` 的 `fnfo_tiga_ui::drawTigaData`（命名空间 `fnfo_tiga_ui`），由 `tiga_preview/concept/generate_screen_assets.py` 同步镜像到 `robot_card` 与 `tiga_preview/firmware` 并机械生成 `tiga_preview/screen-tiga-scenes.js`；屏幕内两条 V 形光翼已按反馈**原样拉平为水平直条并去掉蓝点**（段数、块宽、横坐标与中心向两侧点亮规则不变，外壳面板实体折线与蓝点 STL 不动），取外壳赤红/蓝紫双色做屏幕仪表；屏幕文字全部为通用 OSD 文案，不含 `F` / `F-01` / `Tiga` 等型号或角色名称字样。

   ```text
    fnos               22:36   ← 顶行：左实时设备名 name（7x13B 左 x=8，超宽整字截断）/ 右时钟（6x13B 右缘 x=152）
    ──────────────────         ← y=13 统一分割线（track 一整根，无红色左段）
    CPU      ▮▮▮▮░░░░        23% ← CPU 拉平直光带：原 19 段 4×3（x=42..117，y=21..23）由中心向两侧点亮，red
    MEM      ▮▮▮▮▮▮▮░░        41% ← MEM 拉平直光带：同几何（y=38..40），purple；屏幕内无蓝点
         192.168.1.6           ← 中央大 IP（heroIpFont 10x20 起，居中 band (0,160,47,15)，墨迹 y=48..60）
    45°C            ↓3.2M ↑480K ← 底部信息条 panel y=64..79：左 6x10 温度（x=8），右 5x8 箭头+网速（右端墨迹 x=152）
   ```

   - 拉直光带几何与光阶 `flatMeter(barY, segs, onColor, offColor)`：就是初版 19 段 V 光带直接拉平——`j=-9..9` 共 **19 段**，每段 `4×3` 像素块，横坐标不变 `x=78+4j`（首段 `x=42..45`、末段 `x=114..117`，总跨度 `x=42..117` 共 76px，中心 `79.5` 与屏幕中心一致），唯一变化是所有块 `y=barY` 同一水平线（高 3px，无 V 落差）。点亮规则也与初版完全一致：`r=|j|`（0..9 环），`r < segs` 点亮（**从中心向左右两侧对称展开**），`segs = pc > 0 ? min(10, max(1, (pc*10+50)/100)) : 0`（`pc` 为 0..100 四舍五入整数负载；0% 全暗、非零至少亮中心格、`1–14%`→1 环、`15–24%`→2 环、`50%`→5 环、`95%` 起 10 环全亮）。相邻块宽 4 步距 4，点亮的若干环首尾相接成一条**连续无空洞、左右对称的水平色带**（`segs=s` 时亮 `2s-1` 块），未点亮块画 `track` 暗色。
   - 行坐标与对齐：CPU 直带 `barY=21`（`y=21..23`，中心 `y=22`），`CPU` 标签 `7x13B` `red` 于 `x=8, band(17,12)`（墨迹 `x=8..27, y=18..26`，墨迹中心同为 `y=22`）、`cpuText` `7x13B` `text` 右缘 `x=152`（`100%` 墨迹左缘 `x=126`，与光带右端 `117` 净距 8px）；MEM 直带 `barY=38`（`y=38..40`，中心 `y=39`），`MEM` 标签 `purple` 于 `x=8, band(34,12)`（墨迹 `y=35..43`，中心 `y=39`）、`memText` 右缘 `x=152`。
   - **屏幕内无 V 折线与蓝点**：已移除原 `timerDot` 与 `blue` 色槽；默认配色下全屏 `#25BFF2` 像素数为 0，原蓝点所在 `y=14..19, x=40..110` 区域为纯背景。即使仿真收到旧 `blue` 覆盖键也按未知键忽略（桥端 `set_ui_colors` 接口对未知键拒绝并返回错误）。
   - 大 IP 字号：`heroIpFont` 与 D1 相同（`10x20` 墨迹宽 `≤148` 保留大字，覆盖含 `255.255.255.255` 的全部 IPv4；超宽依次降 `6x13B` `≤140`、`5x8`），`textC` 居中于 `(0, 160, 47, 15)`。
   - DIY 配色 **6 槽**（顺序固定）：`bg`（深空蓝黑背景 `#0B1220`）、`panel`（底部信息条 `#172338`）、`red`（赤红 CPU 光带/标签 `#E5323E`）、`purple`（蓝紫 MEM 光条/标签 `#8B6BFF`，较外壳 `#563A96` 针对黑底提亮保证可读）、`text`（银白文字/百分比/IP/温度/网速 `#F0F4FA`）、`track`（暗轨道/分隔线 `#263349`）。
   - 同源与验证：`fnfo20`（6 槽 DIY）与 `robot_card`（固定参考色）共用 `ui_tiga.h`；`check_ui_colors.py` 校验默认表与镜像一致，`test_tiga_sim.mjs` 将 `tftSim.ts` 与机械生成场景比对（全部 0..100 整数百分比逐段/缝隙/水平边界探针、无蓝点与原蓝点色零像素探针、标签/百分比净距、IP 档位、温度/网速/时钟/设备名边界、6 槽 DIY 与已移除 `blue` 键忽略/非法回退/`accentOverride`/跨布局隔离、500 随机压力帧）全部逐像素 0 差异且无文字重叠/无缺字（非 ASCII 设备名按 7x13B 字库既有规则跳过）。本机 `arduino-cli` 已全量编译 `fnfo20` 2.3.15 与 `robot_card` 通过，并在状态页/官网/F 工作台完成真实浏览器端到端验证；已在 **COM3** 真机刷写 `fnfo20` **2.3.15**（esptool 仅写 `0x10000` 应用分区、Hash 校验通过、保留 NVS 与 BLE 配对，`status` 回报 `fw="2.3.15"`），并通过 **8 组布局 8 用例** `screenshot` 真机回读（CRC32 全部通过、与官网仿真逐像素 **0 差异**，覆盖默认/0% 与 100%/光阶阈值/最长 15 位 IP 与长设备名截断/部分与全 6 槽 DIY/已移除 `blue` 键忽略——`blue` 覆盖帧与默认帧在真机上 CRC32 同为 `57B16D5B`）。旧固件（`<2.3.15`）收到 `tiga` 回退 `card` 并忽略其配色键。设计文档见 `docs/superpowers/specs/2026-12-27-f-tiga-theme-layout-design.md`。

- 速率用紧凑格式显示（`B`、`x.xK`、`xxK`、`xxxK`、`x.xM`、`xxM`，如 `7.6K`、`480K`、`3.2M`），以在 160×80 分辨率下与温度、IP 同行不重叠
- 无数据时播放像素机器人等待动画（天线红灯闪 + 眨眼，顶栏显示唯一广播名 FNFO_+MAC 末 4 位；蓝牙连上后提示“蓝牙已连接”）；机器人整体居中于顶栏（0..15）与底部信息条（59..79）之间，红灯位于 `y=19..24`、距顶栏留 3px 净空不叠入蓝条（2.3.1 校准），底部提示语按精确墨迹居中；超过 3 秒无数据切回该动画页（2.2.2 起不再单独显示“NAS离线，重连中”页）

## 4. 数据协议

桥脚本每 1 秒推送一行 JSON（末尾 `\n`；串口明文，蓝牙经 protocomm Security 1 加密，负载相同）：

```json
{"ip":"192.168.5.135","port":5666,"cpu":4.3,"mem":16.0,"cputemp":43,
 "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true,"uiType":"card","name":"fnos"}
```

| 字段 | 含义 | 来源 |
| --- | --- | --- |
| ip | NAS 局域网 IP | UDP 路由探测 |
| cpu | CPU 使用率 %（1 秒均值） | /proc/stat 双采样差值 |
| mem | 内存使用率 % | /proc/meminfo |
| cputemp | CPU 温度 °C（无传感器为 null） | /sys/class/thermal |
| uptime | 运行秒数 | /proc/uptime |
| rx / tx | 全网卡上下行速率 B/s | /proc/net/dev 差值 |
| ts | 发送时刻 Unix 时间戳 | time.time() |
| online | 桥存活标志 | 固定 true；异常时发 false |
| uiType | 数据显示界面样式 | default（经典三段式，IP 大字居中）/ card（分区卡片式，固件缺省）/ bars（进度条卡片：温度+网速+设备名页脚）/ dash（深色仪表盘：设备名+时钟+双进度条+底部大字号网速与 IP，无圆点/分割线/「在线」字样）/ eva（E 唯一参考数据屏：紫顶栏设备名 name/时钟+翠绿/暖橙 18 段细颗粒条+底部 9x15B IP，2.3.9 起；2.3.11 起顶栏改实时设备名，2.3.12 起标签加大与布局收紧）/ d1（D1 蓝青复古电视 OSD 屏：内嵌细框+大 IP+OSD 仪表+温度网速，顶栏实时设备名，2.3.10 起）/ d2（D2 品牌粉信号电平台：双竖直电平柱+同色大百分比+粉页签 IP 卡，顶栏实时设备名，2.3.10 起；2.3.13 起标签升 6x10、电平柱细化 25 段 4% 粒度）/ tiga（F 光之色带平直光条屏：红/蓝紫 19 段拉直光带从中心向两侧展开点亮，屏幕内无蓝点 + 大 IP + 底部温度网速，顶栏实时设备名，2.3.15 起）；bars/dash 自 2.3.0 起、2.3.1 校准对齐，1/2/3 页脚自 2.3.14 起在底部整带墨迹居中，固件收到缺失或非法值回退 card（旧固件收到未支持的新布局同样回退 card） |
| name | 设备名称（主机名，截断 20 字符） | socket.gethostname()；card/default/bars 页脚左侧与 dash/eva/d1/d2/tiga 顶栏显示（card/default 左名称右时间自 2.2.3 起，bars/dash 自 2.3.0 起），旧固件忽略该字段不受影响 |
| colors | 数据界面配色覆盖（可选，2.3.5 起） | 当前 uiType 布局的 `#RRGGBB` 键值对象（键见状态页各布局色板）；缺省/未知键/非法值回默认，待机页不受影响；`{"cmd":"status"}` 以 `colors_set` 回报生效键数 |

固件多通道优先级：**串口(0) > 蓝牙(1)**。高优先级通道 3 秒内有数据 = 活跃，期间忽略低优先级数据；高优先级通道停止推送 3 秒后（拔线/断连/关开关），低优先级通道自动接管（故障自动转移）。

串口诊断命令（每行一条 JSON，115200）：

- `{"cmd":"status"}` → 回报固件版本、通道状态、heap、背光状态（`backlight` / `level` / `bl_pin`）等单行 JSON
- `{"cmd":"backlight","on":true/false,"level":0..100}`（2.3.16 起串口支持，亮度 `level` 自 2.3.17 起且可省略；2.3.18 起 BLE `fnfo-push` 端点同样支持并立即返回同样 JSON 确认）→ 控制背光开关与亮度并回报 `{"ok":true,"backlight":...,"level":...,"bl_pin":...}`。`TFT_BL_PIN` 指向有效 GPIO 时用 5kHz LEDC PWM 调背光 LED 亮度并同步面板 `DISPON/DISPOFF`；`-1` 时仅用面板 `DISPON/DISPOFF`。应用侧在状态页独立的「屏幕背光」卡片提供开关与亮度滑块（`POST /api/backlight`，跟随当前推送通道：串口开启优先 USB 串口，串口关闭时走 BLE 加密通道，由推送主循环安全点下发并等固件确认；配置写入 `BACKLIGHT` / `BACKLIGHT_LEVEL` 持久化，当前通道重连或 BLE 新会话建立后自动补发同步）
- `{"cmd":"screenshot"}`（2.3.1 起）→ 回报文本头 `SCREENSHOT:25600` + 换行符（LF） + 25600 字节小端 RGB565 画布像素（不刷屏、不改状态）；2.3.9 起在这 25,600 字节像素后再附一行 10 字节 CRC32 文本尾 `\nXXXXXXXX\n`（旧工具只取前 25,600B 不受影响，新状态页桥端会自动校验 CRC 并在坏帧时重试）。支持两种回读方式：
  - **开着推送程序时**：fnOS / PC 状态页「真机屏幕画面」卡片点「抓取当前屏幕」（`POST /api/screenshot`），由推送进程在安全点独占串口回读并显示 PNG，不影响推送
  - **未开推送程序时（命令行）**：`python tools/screen_capture.py COM4 out.png`（或 Linux `/dev/ttyACM0`），保存 4 倍放大的真机像素 PNG

## 5. NAS 侧部署（fnOS）

### 5.1 安装依赖

SSH 登录 fnOS：

```bash
sudo apt update && sudo apt install -y python3-pip
pip3 install pyserial        # 如报 externally-managed-environment 加 --break-system-packages
sudo usermod -aG dialout $USER   # 串口权限（对 ttyACM 设备同样生效），重新 SSH 生效
```

### 5.2 放置脚本

```bash
mkdir -p ~/fnos-bridge && cd ~/fnos-bridge
# 上传 source_data_app/bridge/fnos_bridge.py 到该目录（改名为 fnos_bridge.py 亦可）
chmod +x fnos_bridge.py
```

### 5.3 systemd 常驻（开机自启 + 崩溃自恢复）

```bash
sudo tee /etc/systemd/system/fnos-bridge.service <<'EOF'
[Unit]
Description=fnOS ESP32 OLED bridge
After=local-fs.target

[Service]
ExecStart=/usr/bin/python3 -u /home/你的用户名/fnos-bridge/fnos_bridge.py
Environment=SERIAL_DEV=/dev/ttyACM0
Environment=LOG_FILE=/home/你的用户名/fnos-bridge/bridge.log
User=你的用户名
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now fnos-bridge
journalctl -u fnos-bridge -f        # 看日志
```

脚本行为：串口不存在时循环等待（ESP32 没上电/被拔掉都不会退出）；写串口失败自动重开；日志同时写控制台和 `bridge.log`。

### 5.4 应用中心 fpk 安装（替代 systemd，推荐）

不想 SSH 配 systemd 的话，可以把桥接做成 fnOS 应用中心的 app（`source_data_app/fpk/fnfo/`），装完后图形化改串口、点启动即可常驻，功能与 `fnos_bridge.py` 完全一致（数据协议向后兼容：新增的 name 字段旧固件直接忽略，ESP32 固件不升级也能用），且**无需 pip 装 pyserial**（串口用 Python 标准库 termios 直写）。

打包（Windows / fnOS / macOS 均可；fnOS 自带 fnpack，Windows 从 [fnpack 文档](https://developer.fnnas.com/docs/cli/fnpack/) 下载二进制放到 `PATH` 或仓库 `.tools/` 目录）：

```bash
cd source_data_app/fpk/fnfo
./build.sh          # 产出 fnfo-v<版本号>.fpk
```

安装（二选一）：

```bash
appcenter-cli install-fpk fnfo-v<版本号>.fpk   # 命令行直装（推荐，无需开设置）
```

或应用中心 → 设置 → 打开「手动安装应用」→ 选择 `fnfo-v<版本号>.fpk`（该开关默认关闭，也可 `appcenter-cli manual-install enable` 打开）。

应用启动后 **fnOS 桌面出现「Fnfo」图标**，点击在 fnOS 桌面窗口内打开状态页（8964 端口）：

- **设备设置**卡片：串口设备下拉（带刷新）、数据界面、主题外观
- **推送通道**卡片：「USB 串口」「蓝牙 BLE」两个独立开关（可同时开启，立即生效并保存）
- **蓝牙连接**卡片：连接状态、设备地址、「蓝牙设备」下拉（扫描周边 Fnfo 屏并手动选定指定设备，名字与屏幕顶栏一致；不选定不连接）、蓝牙环境检测（分层结论：无硬件 / 有硬件缺驱动 / 硬件正常但服务未运行 / rfkill 等）、一键修复（检测到可自动处理的状态时出现：apt 安装并启动 bluez / systemctl 启动服务 / rfkill 解锁 / modprobe btusb / 适配器 D-Bus 上电；应用以 root 运行，动作白名单不经 shell，过程写入 bridge.log）
- 顶部数据卡：串口打开状态、推送统计、进程运行时间；运行日志在卡片下方，2 秒自动刷新

运行日志文件在应用 `var/bridge.log`。与 systemd 方式**二选一**（串口互斥，同时跑会互相干扰）。

## 6. ESP32 侧烧录

1. Arduino IDE 安装库：**GFX Library for Arduino**（by moononournation，库管理器搜此名）、**U8g2**（by oliver，只取其中文字库）、**ArduinoJson 7.x**（by Benoit Blanchon）。
2. 开发板选 **ESP32C3 Dev Module**（若列表中没有此项，先在开发板管理器安装 **esp32 by Espressif Systems**，需 3.x 以上），并确认两项关键设置：
   - **USB CDC On Boot: Enabled**（必须！不开则 Serial 走 UART0，收不到 NAS 数据，屏幕停在"等待NAS数据"）
   - Flash Size: 4MB
3. 用 Arduino IDE 直接打开整个 `firmware/fnfo20/` 文件夹中的 `fnfo20.ino`（文件夹内需保留同目录的 `ui_eva01_reference.h`、`ui_d1_tv.h`、`ui_d2_tv.h`、`ui_tiga.h` 四份共享头文件，IDE 会自动一并编译；命令行构建脚本也会自动复制它们）上传；卡住 Connecting 时按住 BOOT 直到写入开始。
4. 首次编译慢（中文字体大）属正常；给 Windows Defender 加白名单可明显提速。
5. 上传完成后，把 ESP32 从电脑拔下，插到 NAS 的 USB 口。
6. 首次点亮如画面偏移/颠倒/偏色，按 sketch 文件头注释里的宏微调（`TFT_COL_OFFSET` / `TFT_ROW_OFFSET` / 旋转参数 / `TFT_IPS` / `TFT_BGR`）。

### 6.1 Fnfo 2.x 固件 `firmware/fnfo20`（串口 + 蓝牙双通道，当前版本 2.3.17）

在保留 1.x 经典/卡片显示布局的基础上：

- **多布局切换（uiType）**：支持 `card` / `default` / `bars` / `dash` / `eva` / `d1` / `d2` / `tiga` 八款数据页（`bars`、`dash` 自 2.3.0 起，`eva` 自 2.3.9 起，`d1`、`d2` 自 2.3.10 起，`tiga` 自 2.3.15 起，详见第 3 节），状态页切换后下一帧即时生效；缺失或非法值回退 `card`
- **串口可靠性修复（2.3.9，实机 COM4 复现验证）**：① USB CDC / Serial-JTAG 默认 RX 队列仅 256B，带多槽 `colors` 的 JSON 行常达 280–600B，刷屏期间溢出丢尾 `\n` 导致整行丢弃；现于 `Serial.begin` 前扩至 **2048B**。② `screenshot` 回传 25KB 裸流偶发主机侧整包丢失导致帧错位连环超时；现改为 512B 小块节拍发送并在帧末附 **CRC32 文本尾**（格式对只按定长截取 25,600B 的旧工具向后兼容），搭配应用 **2.4.1+** 桥端 CRC 校验 + 自动重传（旧固件无 CRC 尾时桥端亦兼容返回）
- **界面 DIY 配色（colors，2.3.5 起）**：八款数据页共 55 个配色槽位（default 3 / card 8 / bars 10 / dash 8 / eva 7 / d1 6 / d2 7 / tiga 6，低于桥端上限 64）可被推送 JSON 的 `colors` 字段按布局覆盖，状态页色板取色、单键恢复、整布局/全部重置，重启桥与屏幕后保留（2.4.1 起同时修复了 FPK `update_conf` 重写配置时遗漏 `UI_COLORS` 的问题）；待机页顶栏固定不参与
- **面板色彩校准（2.3.2 / 2.3.3）**：新增 `TFT_IPS`（默认 `true`），数据页开启 `INVON` 修正旧版 `INVOFF` 下颜色发灰/偏紫的问题，真机色彩与网页仿真一致；2.3.3 起「等待NAS数据」待机页自动切回 `INVOFF` 并保留原 RGB 配色，显示效果与 2.3.1 一致；2.3.4 起 `dash` 右下角 IP 改为亮白色，`default` 顶行改为 CPU 居左、内存居右

- **USB 串口**（第 1 通道）：每秒一行 JSON，明文，插上即用（与 1.x 协议一致）
- **蓝牙 BLE**（第 2 通道）：raw protocomm GATT 服务（乐鑫 Security 1：X25519 + PoP + AES-CTR），
  广播名唯一（`FNFO_` + 蓝牙 MAC 末 4 位 hex，如 `FNFO_3A7F`，屏幕顶栏显示同名），PoP 固定 `fnfo2026`（`FNFO_POP` 宏，可自行修改后重烧并同步改主机端）
  - GATT 端点：`prov-session`=FF51（会话握手）、`proto-ver`=FF53（协议版本）、
    `fnfo-push`=FF54（加密 JSON 推送）；服务 UUID 为自定义 128-bit（`FNFO_SERVICE_UUID_TEXT`），
    主机端状态页扫描时按 `FNFO_` 前缀广播名或该 UUID 识别设备，由用户手动选定连接
  - 2.0 起的 Wi-Fi 配网/重配网/HTTP API/mDNS 已移除；BLE 只用于数据传输，
    protocomm 走 raw API（不加载配网管理器，完全不触碰 Wi-Fi）
- **多通道数据接收 + 优先级**：串口(0) > 蓝牙(1)，3 秒接管（见第 4 节）
- **背光开关与 PWM 调光（2.3.16 / 2.3.17，已在 COM4 真机验证）**：`TFT_BL_PIN` 默认 `3`（GPIO3，5kHz 8 位 LEDC PWM），状态页开关控制背光通断、滑块 5%–100% 调亮度；`TFT_BL_PIN = -1` 兼容 BLK 接 3V3 直供接线（面板级熄/亮屏）
- **串口诊断命令**：`{"cmd":"status"}` 回报固件版本 / BLE 就绪 / heap / 各通道最近收包时间；`{"cmd":"screenshot"}`（2.3.1 起）回读画布 160×80 RGB565 像素供本机核对；`{"cmd":"backlight"}`（2.3.16 起）控制背光
- **省电（2.2.1）**：CPU 降到 80MHz、loop 节流（`delay(10)`）、等待动画按需重绘（天线灯/眨眼/文案状态变化才整帧刷新，视觉节奏不变）——显示效果与 2.2 完全一致，整板电流 ~110mA → ~60mA 级，充电宝续航约翻倍

烧录参数：

| 项 | 取值 |
| --- | --- |
| 开发板 | ESP32C3 Dev Module |
| USB CDC On Boot | **Enabled**（必须） |
| Partition Scheme | **Huge APP (3MB)**（常驻 BLE 推送服务需要；默认 1.3MB 放不下） |
| Flash Size | 4MB |
| Core Debug Level | None |
| 核心包 | esp32 core **3.x**。GitHub 下载受阻时可用乐鑫官方中国镜像 index：`https://espressif.github.io/arduino-esp32/package_esp32_dev_index_cn.json`（版本号带 `-cn` 后缀，本机实测 3.0.7-cn 可用） |
| 库 | GFX Library for Arduino 1.7.0、U8g2、ArduinoJson 7.x |

版本化固件产物位于 `dist/bin-v<版本>/`：

- `fnfo-esp32c3-v<版本>.bin`：应用固件，已使用相同 bootloader/Huge APP 分区的设备写到 `0x10000`
- `fnfo-esp32c3-v<版本>-merged.bin`：含 bootloader、分区表和应用的 4MB 整片镜像，首次烧录写到 `0x0`；
  **整片写入会整片擦除**，仅升级时不要使用 merged 镜像

安全约定：固件与 NAS 侧日志/状态页**不打印推送负载与 PoP**；PoP 显示在固件宏中（不是秘密，
作用是确认连接者能物理看到设备）。

### 6.2 PC 伴侣程序 `dist/exe-v<版本>/fnfo-pc-v<版本>.exe`（功能与 fpk 一致）

把 NAS 版桥接程序用 PyInstaller 冻结成单文件 exe（pywebview 原生窗口内嵌状态页），
在 Windows PC 上提供与 fpk 完全一致的功能：串口 / BLE 双通道推送本机状态到设备。
构建：

```powershell
python -m pip install -r source_data_app/exe/requirements.lock
python source_data_app/exe/build.py --version 2.2.0
```

新构建输出到 `dist/exe-v2.2.0/fnfo-pc-v2.2.0.exe`（`--version exe-v2.2.0` 也可，
版本同时写入程序内部；**版本号须与当前 fpk 版本一致**，见 6.3 版本策略）。
构建产物统一放在 `dist/`，`source_data_app/exe/` 只保留构建脚本与图标。
双击 EXE 自动弹出原生窗口，日志写到 EXE 同目录的 `fnfo-pc.log`；
串口自动绑定第一个 COM 口（设备后插也能自动识别），任务栏/窗口带 Fnfo 图标。
**状态页所有设置（含蓝牙设备选定、串口、界面、主题、通道开关）持久化到 EXE 同目录的
`fnfo-pc.conf`**（KEY=VALUE，与 NAS 端 bridge.conf 同格式；显式环境变量优先于该文件）。
**点关闭（X）到系统托盘（2.4.8 起）**：点窗口关闭（X）收起到系统托盘（不显示任务栏按钮），点最小化（—）仍最小化到任务栏，
串口 / 蓝牙 1Hz 推送和本地状态页服务在后台继续运行；单击/双击托盘图标或右键「显示主窗口」恢复窗口，
右键菜单「退出 Fnfo」才真正退出程序（首次收起会有气泡提示；若托盘图标创建失败则保持原有关闭即退出）。
托盘由 `app/win_tray.py` 用纯 ctypes Win32 `Shell_NotifyIconW` 实现，不新增第三方依赖。
Windows 采集用 ctypes（GetSystemTimes/GlobalMemoryStatusEx），
无需 /proc；BLE 使用打包的 Windows 原生 WinRT/cryptography，不加载 FPK 的 Linux vendor 扩展。

> PC 版需要 pyserial（Windows 串口）；NAS 版仍为纯标准库 termios，不依赖 pyserial。

> 本机工具链备注（2026-11 实测）：esp32 core 3.0.7-cn + GFX 1.7.0 需三处本地兼容补丁——
> ① `esp_attr.h` 的 `FLAG_ATTR_IMPL` 宏用 `extern "C++"` 包裹（-cn SDK 缺上游修复，缺失时
> 任何 sketch 都报 `conflicting declaration of C function`）；
> ② `Arduino_ESP32SPI.cpp` 在 IDF <5.3 时走 legacy `periph_ctrl` 时钟 API（IDF5.1 无
> `PERIPH_RCC_ATOMIC`/`spi_ll_enable_bus_clock`）；
> ③ `Arduino_ESP32QSPI.cpp` 的 `isr_cpu_id` 字段同理（IDF ≥5.2 才有）。
> core ≥3.1（IDF ≥5.2）后①③可去除。

### 6.3 CI 标签构建与发布（GitHub Actions）

| 推送标签 | 生成产物 | 发布位置 |
| --- | --- | --- |
| `fpk-v<版本>` | `fnfo-v<版本>.fpk` | Artifacts、Release |
| `exe-v<版本>` | `fnfo-pc-v<版本>.exe` + SHA256 | Artifacts、Release |
| `bin-v<版本>` | 应用 BIN、merged BIN + SHA256 | Artifacts、Release |

示例：`git tag exe-v2.2.0 && git push origin exe-v2.2.0`，手动触发时输入
`x.y.z`。EXE/BIN 版本直接由标签注入程序，不要求先修改源码。

**版本策略**：
- **fpk 与 exe 统一版本**：每次功能发布用同一个版本号，改 `source_data_app/fpk/fnfo/manifest`
  后打 `fpk-v<版本>` 与 `exe-v<版本>` 标签各构建一次；FPK 版本取自 manifest，
  标签与 manifest 不符时 CI 直接失败。
- **固件独立版本**：固件版本即 ino 中的 `FNFO_FW_VERSION`（bin 产物沿用），只在
  固件代码变化时升级自己的版本号并打 `bin-v<固件版本>` 标签，与 fpk/exe 版本无关；
  build.sh 不校验固件版本与 manifest 的一致性。

发布统一走 GitHub Release（`GITHUB_TOKEN` 自动可用，无需配置额外 Secret）。

FPK/BIN 使用 `ubuntu-latest`。**EXE 工作流使用 `windows-latest`**（GitHub 托管
runner 自带，无需自建）。
固件工作流自动安装 Arduino CLI 1.6.0、esp32 3.0.7-cn 和锁定版本库，并应用与本机
验证一致的兼容补丁，再编译固件；esp32 核心与库经 Actions 缓存（升核心/库版本时
改 workflow 里的 cache key 重建），重复构建可省去 ~1.4GB 的每次下载。三个工作流
均开启并发取消（同标签重跑自动终止上一次未完成构建）。也可在本机已配好 Arduino
环境后运行：`PYTHON=python3 bash esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh bin-v2.2.0`，
输出到 `dist/bin-v2.2.0/`。

## 7. 3D 打印外壳（case/）

三件套外壳把开发板 + 彩屏封装成整体，装配后约 40 × 48 × 42 mm：四条长边 R2 圆角、其余棱边直角，**M2×8 自攻螺丝**锁付（屏幕固定用 **M2×3 头径 4 沉头螺丝**）。**打印参数、配件清单（BOM）与装配步骤详见 [case/README.md](case/README.md)**。下表为早期三件套存档，当前推荐直接打印 A/B/C/D1/D2/E/F 七版变体（见本节变体条目，版本线 `stl-v1.5.0`）。

| 零件 | 源文件 → STL（相对 `case/`） | 说明 |
| --- | --- | --- |
| 底面板 | `parts/esp32c3_base.scad` → `stl/esp32c3_base.stl` | 40×45×6.3；板坑容纳开发板，底边缺口走线、3 条横向散热孔打穿坑底；底面左右两长边 R2 圆角 |
| 盖子 | `parts/esp32c3_cover.scad` → `stl/esp32c3_cover.stl` | 罩住顶/左/右/后四面，左右墙各 3 个横向散热窗；顶面左右两长边 R2 圆角（连同墙体顶角） |
| 垫板（前面板） | `parts/display_shim.scad` → `stl/display_shim.stl` | 40×42×3.2，竖立为前面板，屏幕窗口四周留唇，四角 ⌀2.3 螺丝孔；四角 R2 圆角 |

装配后垫板四角圆角为成品四条长边的前段，与底面板、盖子的长边圆角同轴衔接，拼成完整的 R2 圆弧。

- 各零件多视角预览图在 `case/previews/`（含装配等轴测图 `assembly_iso.png`）
- 七版外观方案位于 `case/variants/`：`A_shape_only`（只改 R4 圆角与端面倒角）、`B_full`（下沉屏幕框、胶囊通风槽、齐平螺丝与 fnOS 凹刻）、`C_retro`（参考 [TinyTV 2](https://tinytv.us/About/) 的复古圆角框与前置格栅）、`D1_tv`（小电视内嵌天线浮雕，外廓保持 40×42）、`D2_tv`（小电视外伸短粗 V 天线，顶边 +4 mm）、`E_eva`（紫绿撞色纯配色平板：紫罗兰主面、翠绿角块、浅灰侧条与对角橙点，无角色造型，外廓保持 40×42）、`F_tiga`（光之色带：红紫平行折线与蓝点低浮雕、顶部纯银留白，迪迦色彩风格，外廓保持 40×42）；每版均含独立 OpenSCAD、三件打印 STL 与装配预览，七版并排图见 `case/variants/comparison.png`
- 七版均已带**隐藏式定位结构**：盖子左右侧壁底边各一个朝下半圆凸台（r2 × 厚 1.5，靠屏幕侧），底板顶面对应半圆凹槽（r2.2 × 深 2.2，单边间隙 0.2）；槽外侧不开通，组装后外面看不到，扣合后不拧螺丝也不晃
- 外壳独立版本线：当前 `stl-v1.5.0`，发布说明与版本策略见 [case/RELEASES.md](case/RELEASES.md)
- 七版（A/B/C/D1/D2/E/F）前面板**四角合壳孔**均为 ⌀2.3 通孔 + 正面 ⌀3.5×深 1.2 沉孔（与 B/C 对齐）；屏幕固定孔是背面 4×⌀1.8×深 1 圆坑（M2×3），两组孔位不同。合壳统一用 **M2×8 自攻螺丝**（×6，BOM 与装配步骤见 case/README.md）
- 配色与款式预览：官网外壳展示区可直接切换 A/B/C/D1/D2/E/F、360° 旋转、分解和换色（D1/D2 自动推荐蓝青/粉色，E 自动推荐紫绿灰橙纯配色，F 自动推荐光之色带或白壳配色）；`case/color-preview/index.html` 为早期 `case/stl/` 三件套装配预览
- **主板换成 ESP32-C3 Pro Mini 时**：A~F 默认底板板坑为 `18.4×22.6 mm`，放不下 Pro Mini 实测 `18×24 mm` 的板身；专用 `18.4×24.0 mm` 板坑底板（已经实物试装确认）单独维护在姊妹目录 `../esp32c3_pro_mini_0.96tft/`（见[其 README](../esp32c3_pro_mini_0.96tft/README.md)），上盖与前面板仍直接用本节 A~F 文件（B/D1/D2/E/F 接口与 A 一致；C 底座外圆角为 R5 略有差异，详见该 README）
- 改模型后：A/B/C 用 OpenSCAD 导出二进制 STL；D1/D2 可运行 `python case/variants/build_d_variants.py`，E 运行 `python case/variants/build_e_variant.py`，F 运行 `python case/variants/build_f_variant.py`。随后在 `case/color-preview/` 运行 `python build_variants_data.py` 刷新官网七款独立分包几何（旧 `case/stl/` 三件套预览仍用 `build_data.py`）
- E 版四色/单色纯配色工作台与单套 160×80 界面配色参考（已删 P1/P2，无 EVA/01 字样）保留在根目录 `eva_preview/`；F 版外壳配色与专属主题界面 8（`uiType="tiga"`）同源设计工作台保留在根目录 `tiga_preview/`（含由 `ui_tiga.h` 机械生成的屏幕场景预览、三形态配色预设与 3D 屏幕贴图联动）；`d_tv_preview/` 为 D 版预研存档

## 8. 常见问题

| 现象 | 排查 |
| --- | --- |
| 背光亮但无内容 | 检查 SCL/SDA/RES/DC/CS 五根信号线是否插错位、杜邦线是否接触不良 |
| 画面整体偏移/卷边 | 调 sketch 顶部 `TFT_COL_OFFSET` / `TFT_ROW_OFFSET`（不同批次常见 0/1/24/26） |
| 颜色发灰/偏紫/像反相 | sketch 顶部 `TFT_IPS` 保持 `true`（0.96" ST7735S 80×160 需开启 `INVON` 才与仿真同色；个别批次反相时改 `false`） |
| 红蓝颜色对调 | sketch 顶部 `TFT_BGR` 改 `false` |
| 画面上下颠倒 | sketch 里旋转参数 `3` 改 `1` |
| 花屏/雪花点 | sketch 里 SPI 频率 `40000000` 降到 `20000000`；SPI 杜邦线尽量短 |
| 背光不亮 / 滑块调亮度无效 | `TFT_BL_PIN=3` 时检查 BLK 是否接在丝印 `3`（不是 `3.3`），且 exe 状态页背光开关处于开启；BLK 接 3V3 常亮时需把 `TFT_BL_PIN` 改为 `-1` |
| 中文显示不了 | 确认 U8g2 库已安装（Arduino_GFX 从它取中文字库） |
| 编译报错 `'ESP_INTR_CPU_AFFINITY_AUTO' was not declared` / `'PERIPH_RCC_ATOMIC' was not declared` | GFX 库 1.6.9/1.7.0 按「核心主版本 ≥3」启用 IDF 5.3+ 的 API，但 core 3.0.x 用 IDF 5.1。本机已打两处补丁：`GFX.../src/databus/Arduino_ESP32SPI.cpp` 改为 IDF <5.3 走 legacy `periph_ctrl` API；SDK 头 `esp_attr.h` 的 `FLAG_ATTR_IMPL` 加 `extern "C++"` 包裹（-cn 重打包缺上游修复，缺失时任何 sketch 都报 `conflicting declaration of C function`）。升级 esp32 核心 ≥3.1 后这两处补丁可去除；报错 `'PERIPH_SPI2_MODULE' was not declared` 是旧 4.0.0-alpha 环境遗留，现已改用 3.0.7-cn（安装源见 6.1） |
| 小数项显示 0 | `doc["x"] \\| 0` 对 double 会返回默认值，必须用 `doc["x"].as<float>()`（本版已处理） |
| 屏幕卡在"等待NAS数据"（烧录成功） | 先查 USB CDC On Boot 是否 Enabled（见烧录章节）；再在 NAS 上 `cat /dev/ttyACM0` 看有没有 JSON；没有则查服务日志 |
| NAS 上找不到 ttyUSB0 | C3 原生 USB 枚举为 `/dev/ttyACM0`（`ls /dev/ttyACM*` 查看），不是 ttyUSB0 |
| IDE 串口监视器打不开端口 | 串口与 NAS 桥互斥：调试时先 `systemctl stop fnos-bridge`，完事再 `start` |
| CPU 一直 0 | 首帧为 0 属正常；持续为 0 检查服务日志是否有报错 |
| 重启 NAS 后不显示 | 确认 systemd 服务 enable 了；脚本会等 ESP32 上电自动续上 |
| 串口名漂移（ttyACM0→1） | NAS 插了多个 USB 串口设备，服务里改用 `/dev/serial/by-id/xxx`（`ls /dev/serial/by-id/` 查看） |
| 蓝牙通道连不上 | 状态页「蓝牙连接」卡片点「检测蓝牙环境」，出现「一键修复」可直接执行（fnOS 应用为 root：未装 bluez 自动 apt 安装并 `systemctl enable --now`，rfkill 自动解锁，适配器未上电自动 D-Bus 上电，缺驱动尝试 modprobe btusb）；无法自动修复的按结论处理：无硬件（无 hci 且 USB/PCI 无蓝牙设备）→ 换 USB 适配器或核对 BIOS；有硬件缺驱动（有 USB/PCI 蓝牙设备但无 hci）→ 查 `dmesg` 蓝牙日志；设备需上电且在范围内，广播名 FNFO_+MAC 末 4 位，多台设备可在状态页扫描下拉按名/MAC 选定 |
| 从 2.0 升级后 Wi-Fi 通道没了 | 2.1 已移除全部 Wi-Fi 逻辑（含设备端配网/HTTP API），如需无线通道请使用蓝牙 BLE；旧 bridge.conf 中的 `WIFI_*` 键会在升级时自动清理 |

## 9. 文件清单

| 文件 | 用途 |
| --- | --- |
| `firmware/fnfo20/` | **Fnfo 2.3 主固件（当前 2.3.17）**：8 款数据页布局（uiType=card / default / bars / dash / eva / d1 / d2 / tiga）+ 机器人等待动画 + 串口/蓝牙双通道优先级（串口>蓝牙，3 秒接管）+ raw protocomm Security 1 BLE 推送（fnfo-push 端点，唯一广播名 FNFO_+MAC 末 4 位）+ 蓝牙连接/断开事件指示 + GPIO3 PWM 背光开关与调光（见 6.1）+ 串口 status 诊断命令（见 6.1）。其中 `ui_eva01_reference.h`、`ui_d1_tv.h` / `ui_d2_tv.h` 与 `ui_tiga.h` 分别是 E、D1/D2 与 F 主题屏的正式规范源 |
| `firmware/robot_card/` | 1.x 兼容纯串口固件：机器人等待动画 + 数据页（0.96 寸彩屏 160×80）。uiType=card 分区卡片 / default 经典三段（这两页保留 1.x「已运行」页脚）/ bars 进度条卡片 / dash 深色仪表盘 / eva E 唯一参考屏 / d1 / d2 小电视屏 / tiga F 光之色带屏（均固定参考配色，头文件镜像分别由 `eva_preview`、`d_tv_preview`、`tiga_preview` 的 `generate_screen_assets.py` 同步），字段缺失或非法值按卡片处理。**1.x 纯串口固件，继续维护保证串口兼容** |
| `case/` | 3D 打印外壳三件套：OpenSCAD 源码 + STL + 预览图 + 配色预览页（见第 7 节） |
| `docs/` | 历史设计文档存档（2026-10 C3 Super Mini 点亮方案；2.0 蓝牙配网+WiFi 设计已随功能移除删除） |
| `tools/firmware/` | ESP32-C3 固件构建脚本与可重复应用的 Arduino/GFX 兼容补丁（见 6.3） |
| `tools/screen_capture.py` | 串口回读真机屏幕原始像素并保存放大 PNG（2.3.1+ 固件，未开推送程序时使用） |
| `../../images/` | 开发板与屏幕参考照片 |
| `source_data_app/bridge/fnos_bridge.py` | NAS 侧桥接脚本（直读 /proc /sys，串口推送 + 文件日志，systemd 部署用） |
| `source_data_app/bridge/fnos_sim.py` | PC 侧 NAS 模拟器（串口推送随机数据，调试屏幕用） |
| `source_data_app/fpk/fnfo/` | fnOS 应用中心 fpk 包源码（串口/蓝牙双通道 + 状态页，见 5.4） |
| `source_data_app/fpk/tools/` | fpk 辅助脚本：图标生成、Windows 打包权限修正 |
| `source_data_app/exe/` | **PC 伴侣程序**：通用 PyInstaller spec、标签/本机构建脚本、依赖锁与图标（见 6.2） |
| `.github/workflows/` | FPK、Windows EXE、ESP32 固件的标签构建与 Release 发布流程 |
| `.tools/` | 本机构建工具存放处（fnpack、arduino-cli，见 fpk build.sh / 6.3）；已 gitignore，不入库 |
| `../../esp32c3_mini_0.96oled/` | OLED 时代 sketch 存档（U8g2 中文显示 + 超时离线提示及 dvd/ekg/radar/robot 变体，不再演进） |
| `../esp32c3_pro_mini_0.96tft/` | ESP32-C3 Pro Mini 换板适配目录（仅含 18.4×24.0 mm 板坑的专用底板 SCAD/STL 与说明；上盖/前面板沿用本项目 A~F） |
| `README.md` | 本文档 |

## 10. 后续可扩展方向

- 滚动告警：桥脚本检测 CPU>90% / 磁盘 SMART 异常时推送 `alert` 字段，屏上滚动警示
- 多页翻屏：按键切换历史曲线（配合 u8g2 绘图）
- Wi-Fi 无线通道：2.0 曾实现（蓝牙配网 + HTTP 推送），2.1 已按需移除；如需远距离摆放可考虑恢复
- 固件 OTA：ESP32 加 ArduinoOTA，以后改界面不用拔线
