# Fnfo

NAS / PC 状态小屏整体方案：把 fnOS NAS 或 Windows PC 的实时状态（IP、CPU、内存、
温度、运行时间）通过 **USB 串口**或**蓝牙 BLE 加密推送**，每秒一行 JSON 发给 ESP32
小屏实时显示。数据源侧直读系统接口（Linux `/proc`、`/sys`，Windows ctypes），零依赖、
零账号，不走 NAS API。

[![官网](https://img.shields.io/badge/官网-在线-0F6CBD)](https://fnfo.ok.kimi.link)

- 官网（小屏实时仿真 + 交互式 3D 外壳预览）：https://fnfo.ok.kimi.link
- 外壳 MakerWorld 模型页（AMS 多色 / 单色打印配置开箱即打）：https://makerworld.com.cn/zh/models/3513398
- 发行版：https://github.com/rocinn/Fnfo/releases
- 设计文档存档：[esp32_screen/esp32c3_mini_0.96tft/docs/](esp32_screen/esp32c3_mini_0.96tft/docs/)

```text
┌──────────────┐  ①USB 串口 115200    ┌──────────────┐  SPI  ┌────────────────┐
│  数据源设备   │  ②蓝牙 BLE 加密      │  ESP32 小屏  │ ────► │ 0.96寸 彩色TFT  │
│  fnOS / PC   │ ───────────────────► │ esp32_screen │       │  ST7735S 160x80 │
└──────────────┘   每1秒一行JSON      └──────────────┘       └────────────────┘
```

## 仓库结构

```text
Fnfo/
├── app/                             # 官网源码（Kimi 托管，Fluent 2 风格，含 160×80 像素级屏幕仿真）
├── esp32_screen/                    # ESP32 屏幕固件（按 开发板_屏幕型号 分目录）
│   ├── esp32c3_mini_0.96tft/        # 主力方案：ESP32-C3 Super Mini + 0.96寸 ST7735S 彩屏
│   │   ├── firmware/fnfo20/         #   主固件：串口 + 蓝牙双通道（Arduino sketch）
│   │   ├── firmware/robot_card/     #   1.x 兼容固件：纯串口
│   │   ├── case/                    #   3D 打印外壳（OpenSCAD + A/B/C/D1/D2/E/F 七版变体 STL + 预览，版本线见 RELEASES.md）
│   │   ├── tools/firmware/          #   固件构建脚本 + Arduino 兼容补丁
│   │   ├── tools/screen_capture.py  #   串口回读真机屏幕像素保存 PNG（2.3.1+ 固件）
│   │   ├── docs/                    #   设计文档存档
│   │   └── README.md                #   接线 / 烧录 / 部署 / CI / FAQ 完整方案说明
│   ├── esp32c3_pro_mini_0.96tft/    # 换板适配：ESP32-C3 Pro Mini（板身 18×24 实测）+ 同屏，仅含专用 24mm 坑底板（沿用 A 上盖/前面板与原固件）
│   ├── esp32c3_mini_0.96oled/       # OLED 时代 sketch 存档（不再演进）
│   └── images/                      # 开发板与屏幕参考照片
└── source_data_app/                 # 数据源侧推送应用
    ├── bridge/                      # 独立桥接脚本 fnos_bridge.py（systemd 部署）+ PC 模拟器
    ├── fpk/fnfo/                    # fnOS 应用中心 fpk 包（appname=fnfo，内置状态页）
    ├── fpk/tools/                   # fpk 辅助脚本（图标生成、打包权限修正、状态页仿真同步）
    └── exe/                         # Windows 客户端（PyInstaller，复用 fpk 应用源码，点关闭可收起到系统托盘）
```

## 快速开始

| 想做什么 | 去哪里 |
| --- | --- |
| 逛逛官网（仿真演示 + 3D 外壳配色预览） | https://fnfo.ok.kimi.link |
| 硬件清单 / 接线 / 屏幕烧录 / fnOS 部署 / 常见问题 | [esp32_screen/esp32c3_mini_0.96tft/README.md](esp32_screen/esp32c3_mini_0.96tft/README.md) |
| 换用 ESP32-C3 Pro Mini 主板（板身 18×24 实测）的外壳底板与接线 | [esp32_screen/esp32c3_pro_mini_0.96tft/README.md](esp32_screen/esp32c3_pro_mini_0.96tft/README.md)（沿用 A~F 上盖/前面板与原固件，仅换专用 24mm 板坑底板） |
| 打包 fnOS 应用（fpk） | `cd source_data_app/fpk/fnfo && ./build.sh`，详见其目录 [README](source_data_app/fpk/fnfo/README.md) |
| 构建 Windows 客户端（exe） | `python source_data_app/exe/build.py --version x.y.z` |
| 免应用中心的独立部署（systemd） | `source_data_app/bridge/fnos_bridge.py` |
| 调试屏幕（无 NAS 模拟数据源） | `source_data_app/bridge/fnos_sim.py`（支持 `uiType` 参数或 `cycle` 轮播 8 款布局） |
| 本机预览像素级屏幕仿真 | `cd app && npm install && npm run dev`（或 `npm run build && npm run preview`），8 款布局平铺同屏可点选 |
| 查看真机屏幕实际像素 | 调用状态页 `POST /api/screenshot`（2.3.1+ 固件，经 USB 串口回读），或 `python esp32_screen/esp32c3_mini_0.96tft/tools/screen_capture.py COM4 out.png`（未开推送占用串口时） |
| 背光开关与调亮度 | 屏幕 `BLK` 接开发板丝印 `3`（GPIO3，默认 `TFT_BL_PIN=3`），在状态页「屏幕背光」用开关和 5%–100% 滑块调节，跟随当前推送通道走 USB 串口或蓝牙 BLE（串口调光需固件 2.3.17+，蓝牙调光需应用 2.4.13+ 与固件 2.3.18+，接口 `POST /api/backlight`）；`BLK` 接 3V3 直供时软件调不了亮度（宏改 `-1` 仅控面板熄/亮屏）。接线图与排障见 [esp32c3_mini_0.96tft/README.md](esp32_screen/esp32c3_mini_0.96tft/README.md) |
| 打印外壳（A/B/C/D1/D2/E/F 七版 + R1/R2/R3 Ergo 斜屏 STL/3MF，当前 stl-v1.7.0） | [MakerWorld 一键打印](https://makerworld.com.cn/zh/models/3513398)（在线平台配置以 MakerWorld 页面为准；新收录或改版型号请先取仓库 STL）或仓库 `esp32_screen/esp32c3_mini_0.96tft/case/variants/*/stl/`（D 版 `D1_tv`/`D2_tv`，E 版 `E_eva`，F 光之色带目录 `F_tiga`；D1/D2 双色、E/F 多色的 AMS 分件分别在各自 `ams_parts/`，现成 Bambu 多色 3MF 工程在 `D1_tv/3mf/`、`D2_tv/3mf/`、`E_eva/3mf/`、`F_tiga/3mf/`；**R1/R2/R3 Ergo 斜屏**的源 STL 在 `ergo_preview/stl/<型号>/`、6 份分色 3MF 在 `ergo_preview/3mf/`，亦已包含在 `stl-v1.7.0+` 的 Release ZIP 内 `variants/R*` 下），版本说明见 [case/RELEASES.md](esp32_screen/esp32c3_mini_0.96tft/case/RELEASES.md)。D1/D2 的设计工作台保留在根目录 `d_tv_preview/`（含配色/结构预研与已落地为固件界面 6/7 的 D1/D2 主题屏同源预览）；E、F 的 HTML 设计工作台分别保留在根目录 `eva_preview/`（E 纯配色四色工作台，含已落地为固件界面 5 的唯一参考布局预览）与 `tiga_preview/`（F 外壳配色与已落地为固件界面 8 的光之色带主题屏同源设计工作台）。装配螺丝：屏幕 **M2×3 沉头（头径 4）×4**、外壳 **M2×8 自攻 ×6** |

## 发布与构建（GitHub Actions）

推送标签自动构建并发布到 GitHub Release，无需配置额外 Secret：

| 推送标签 | 产物 | 工作流 / runner |
| --- | --- | --- |
| `fpk-v<版本>` | `fnfo-v<版本>.fpk` | `build-fpk.yml` / ubuntu-latest |
| `exe-v<版本>` | `fnfo-pc-v<版本>.exe` + SHA256 | `build-exe.yml` / windows-latest |
| `bin-v<版本>` | 固件 BIN + merged BIN + SHA256 | `build-bin.yml` / ubuntu-latest |
| `stl-v<版本>` | A–F 七款单色 STL + R1/R2/R3 STL 与分色 3MF + AMS 分件 + 多色 3MF 工程打包 ZIP + SHA256 | `build-stl.yml` / ubuntu-latest |

版本策略：

- **fpk 与 exe 统一版本**：同一版本号各打一次标签；fpk 版本取自
  `source_data_app/fpk/fnfo/manifest`，标签与 manifest 不符时 CI 直接失败
- **固件独立版本**：版本即 `firmware/fnfo20/fnfo20.ino` 中的 `FNFO_FW_VERSION`，
  只在固件代码变化时升级并打 `bin-v<固件版本>` 标签
- **外壳 STL 独立版本**（当前 v1.7.0）：版本即 `config.ts` 的 `STL_VERSION`，打 `stl-v<版本>` 标签
  由 `build-stl.yml` 调用 `tools/package_stl_pack.py` 自动打包 `case/variants/*/stl/` 单色三件套（含底面型号内刻）、
  `ergo_preview/stl/` 与 `ergo_preview/3mf/` 的 R1/R2/R3 Ergo 斜屏打印 STL 与分色 3MF（不含补片与对照件）、
  `boards/esp32c3_pro_mini/` 换板底板、`ams_parts/` 分件与 `3mf/` 多色工程（含 3MF 打印说明）为 `fnfo-case-stl-3mf-v<版本>.zip` 并发布 Release；
  标签与 `STL_VERSION` 不符时 CI 直接失败。间隙微调进补丁号，结构改动进次版本号，
  发布说明见 [case/RELEASES.md](esp32_screen/esp32c3_mini_0.96tft/case/RELEASES.md)

## 数据协议

桥接端每秒推送一行 JSON（字段 `ip / cpu / mem / cputemp / uptime / rx / tx / ts /
online / uiType / name / colors`）：串口明文，蓝牙经乐鑫 protocomm Security 1（X25519 + PoP +
AES-CTR）加密。固件多通道优先级串口 > 蓝牙，3 秒无高优先级数据自动接管。
`colors` 为可选 DIY 配色字段（2.4.0 桥 / 2.3.5 固件起）：只携带当前 `uiType` 布局的
`#RRGGBB` 覆盖键值，固件逐键校验、缺省或非法回默认；旧固件忽略该字段，旧桥不发则恒默认。
`uiType` 可选 `default`（经典三段式）/ `card`（分区卡片，固件缺省）/ `bars`（进度条卡片：
CPU/内存进度条 + 温度/网速 + 设备名页脚）/ `dash`（深色仪表盘：设备名 + 时钟 + 双进度条 +
底部大号网速与 IP，无「在线」字样）/ `eva`（E 型号唯一参考数据屏：紫顶栏实时设备名（`name`，2.3.11 起替代写死 `fnOS`）与时钟 +
翠绿/暖橙 18 段 3×7 细颗粒条 + 9x15B 适中 IP（2.3.12 起布局收紧加大标签、去右端方块），自固件 2.3.9 起，支持 7 槽 `colors` DIY 配色）/ `d1`（D1 内嵌小电视
主题屏：内嵌 1px 倒角细框 + 居中 `10x20` 大 IP + 两行电视音量条式 CPU/MEM OSD 仪表 +
温度与上下行网速底条，界面 6）/ `d2`（D2 外伸小电视主题屏：左侧 25 段细颗粒竖直电平柱 CPU 粉 / MEM 青（6x10 标签，2.3.13 起细化）+
右侧同色系大百分比 + 粉色页签 IP 卡，界面 7）/ `tiga`（F 光之色带平直光条屏：赤红 CPU / 蓝紫 MEM 两条 19 段平直光带（原 V 直接拉平、4×3 段块）从中心向左右两侧展开点亮 + 左标签/右百分比对置 + 中央 `10x20` 大 IP + 底部温度与上下行网速条，屏幕内无蓝点，界面 8）。`eva` 自固件 2.3.9 起，`d1`/`d2` 自固件 2.3.10 起，`tiga` 自固件 2.3.15 起（应用 2.4.9 起提供按钮与配色面板），
`d1` 与 `tiga` 支持 6 槽、`d2` 支持 7 槽 `colors` DIY 配色；`robot_card` 源码同步支持固定参考色。`dash`/`eva`/`d1`/`d2`/`tiga`（4–8 界面中的 4/5/6/7/8）顶栏或标题均显示实时推送的设备名 `name`（自固件 2.3.11 起 `eva`/`d1`/`d2` 亦改为 `name`）。旧版固件收到 `eva`、`d1`/`d2` 或 `tiga`
回退 `card` 并忽略对应配色键。`bars`/`dash` 自固件 2.3.0 起、
2.3.1 校准排版并支持 `{"cmd":"screenshot"}` 画布像素回读；`default`/`card`/`bars`（布局 1/2/3）底部文字自固件 2.3.14 起在底部区域（`57..79` / `59..79` / `65..79`）内按墨迹上下居中。背光开关/亮度自固件 2.3.16/2.3.17 起支持 `{"cmd":"backlight","on":...,"level":...}`（`TFT_BL_PIN` 默认 GPIO3 做 PWM 调光，BLK 改接丝印 `3` 而非 3V3；应用 2.4.12 起状态页开关+滑块走 `POST /api/backlight`）。字段与命令定义见
[esp32c3_mini_0.96tft/README.md](esp32_screen/esp32c3_mini_0.96tft/README.md) 第 3、4 节。

## 官网与屏幕仿真说明

- **像素级仿真**：官网首屏仿真组件（`app/src/components/MiniScreen.tsx`）与 3D 外壳屏幕贴图
  （`CaseViewer.tsx`）共用 `app/src/lib/tftSim.ts` + `u8g2Fonts.ts`（U8g2 原始字库点阵 + 160×80
  RGB565 像素缓冲 + 与 `fnfo20` 一致的绘制逻辑），渲染结果与实机画面逐像素一致，不是 HTML 示意图。
- **构建官网产物**：`cd app && npm install && npm run build`，静态产物输出到 `app/dist/`（入口 `index.html`）。
  官网 `https://fnfo.ok.kimi.link` 托管于 Kimi 平台，发布更新使用最新构建的静态产物。
- **状态页仿真选布局（fpk / Windows exe）**：状态页「数据界面」卡片直接展示 8 款布局的实时像素级仿真缩略图
  （下方标注 1–8，右上角绿勾标记当前项；2.4.3 起改为自适应网格平铺，每行卡片数随窗口宽度自动增减、等宽铺满每行，
  放不下的自动换行，不再左右滑动或显示悬浮箭头；FPK 铺满窗口宽度，EXE 默认窗口宽 960），点击即切换并保存。官网首屏将 8 款布局平铺同屏展示（8 卡自适应平铺，选中说明置于下方）、点选切换选中态（不用 Tab），第 5/6/7/8 款分别为 `eva` / `d1` / `d2` / `tiga`；
  官网 3D 外壳查看器选中 D1 / D2 / E / F 外壳会自动切到对应主题屏（`d1` 界面 6 / `d2` 界面 7 / `eva` 界面 5 / `tiga` 界面 8）：仅恢复由主题外壳自动切换的情况（离开时若期间未手动改布局则恢复进入主题壳前的布局，主题壳之间直接切换保留最初保存的布局；进入前已是该布局或期间手动改过布局则保留用户选择）。仿真资源由
  `node source_data_app/fpk/tools/sync_tft_sim.js` 从官网 `tftSim.ts` + `u8g2Fonts.ts` 同步生成到
  `source_data_app/fpk/fnfo/app/tft_sim.py`。
- **真机像素回读（2.3.1+ 固件）**：固件支持串口命令 `{"cmd":"screenshot"}` 回读当前画布 160×80 RGB565 像素。
  开着推送程序（fpk / Windows exe）时可调用状态页 `POST /api/screenshot`（走推送主循环安全点收发，不影响推送）；
  未开推送时可用 `tools/screen_capture.py` 直接抓图。

## 开源组件

感谢以下开源项目及其贡献者：

固件（Arduino 库管理器安装，版本为 CI 锁定值）：

| 组件 | 用途 | 许可证 |
| --- | --- | --- |
| [GFX Library for Arduino](https://github.com/moononournation/Arduino_GFX) 1.7.0 | ST7735S 彩屏驱动与绘制 | MIT |
| [U8g2](https://github.com/olikraus/u8g2) 2.36.19 | 中文字库 | BSD-3-Clause |
| [ArduinoJson](https://github.com/bblanchon/ArduinoJson) 7.4.3 | JSON 解析 | MIT |
| [arduino-esp32](https://github.com/espressif/arduino-esp32) 核心 3.0.7-cn | Espressif ESP32 Arduino 核心 | LGPL-2.1 |

fnOS 应用（BLE 依赖离线打包于 `source_data_app/fpk/fnfo/app/vendor/`，完整许可证文本随 dist-info 与 `app/esp_prov/LICENSE` 分发）：

| 组件 | 用途 | 许可证 |
| --- | --- | --- |
| [esp_prov](https://github.com/espressif/esp-idf) | 乐鑫 ESP-IDF protocomm 客户端精简版（Security 1 会话与端点加解密） | Apache-2.0 |
| [bleak](https://github.com/hbldh/bleak) 3.1.0 | BLE 客户端 | MIT |
| [dbus-fast](https://github.com/bluetooth-devices/dbus-fast) 5.2.0 | Linux BlueZ D-Bus 绑定 | MIT |
| [cryptography](https://github.com/pyca/cryptography) 50.0.2 | X25519 密钥协商、AES-CTR 加密 | Apache-2.0 / BSD-3-Clause 双许可 |
| [protobuf](https://github.com/protocolbuffers/protobuf) 7.36.2 | protocomm 消息序列化 | BSD-3-Clause |
| [cffi](https://github.com/python-cffi/cffi) 2.1.1 | cryptography 依赖 | MIT-0 |
| [pycparser](https://github.com/eliben/pycparser) 3.12 | cffi 依赖 | BSD-3-Clause |

Windows 客户端（依赖见 `source_data_app/exe/requirements.lock`）：

| 组件 | 用途 | 许可证 |
| --- | --- | --- |
| [pywebview](https://github.com/r0x0r/pywebview) 6.2.1 | 原生窗口内嵌状态页 | BSD-3-Clause |
| [pyserial](https://github.com/pyserial/pyserial) 3.5 | Windows 串口 | BSD-3-Clause |
| [pywinrt](https://github.com/pywinrt/pywinrt)（winrt-Windows.Devices.Radios） | 蓝牙无线电枚举（环境预检） | MIT |
| bleak / cryptography / protobuf / dbus-fast | 与 NAS 版一致（版本见锁文件） | 同上表 |

官网与工具链（仅开发/CI 使用，不随产物分发）：

| 组件 | 用途 | 许可证 |
| --- | --- | --- |
| [three.js](https://github.com/mrdoob/three.js) | 外壳配色预览页与官网 3D 查看器渲染 | MIT |
| [Arduino CLI](https://github.com/arduino/arduino-cli) 1.6.0 | 固件编译（CI） | Apache-2.0 |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) 6.22.3 | EXE 冻结 | GPL-2.0（含 bootloader 分发例外） |
| [OpenSCAD](https://github.com/openscad/openscad) | 外壳模型 | GPL-2.0+ |

## 许可证

MIT + No Claude License（MITNC-1.0），见 [LICENSE](LICENSE) 与 [许可证原文](https://github.com/the-shop/mitnc)。
