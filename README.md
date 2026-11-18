# fnOS 状态显示屏方案（ESP32-C3 Super Mini + 0.96 寸彩屏，USB 串口直连版）

## 1. 方案概述

在 fnOS NAS 上插一块 ESP32-C3 Super Mini 开发板 + 0.96 寸 SPI 彩屏小屏（ST7735S），实时显示 NAS 的 IP 地址、CPU/内存占用、CPU 温度、运行时间、网络速度和当前时间。

```javascript
┌────────────┐   USB线(供电+数据)   ┌──────────────┐   SPI   ┌──────────────┐
│  fnOS NAS  │ ───────────────────► │    ESP32     │ ──────► │ 0.96寸 彩色TFT│
│            │   串口115200         │  读JSON刷新  │         │ ST7735S 160x80│
│ bridge脚本 │   每1秒一行JSON      │              │         │              │
└────────────┘                      └──────────────┘         └──────────────┘
```

**为什么不走 fnOS API**：fnOS 内部接口是 WebSocket + RSA/AES 加密协议，且开启两步验证后程序登录受限。本方案直接读取 Linux 的 `/proc`、`/sys`，零依赖、零账号、抗协议升级。

**为什么用 USB 不用 WiFi**：一根线供电+传数据，不受路由器影响，NAS 重启屏自动恢复，无需配网。

## 2. 硬件清单

| 物品 | 说明 |
| --- | --- |
| ESP32-C3 Super Mini | 开发板，原生 USB（无外挂串口芯片） |
| 0.96 寸 SPI 彩屏 | 8 针 ST7735S，80×160（横向使用），4 线 SPI，65K 色 |
| USB 数据线 | 连 NAS USB 口，建议 2 米内 |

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
| BLK | 3V3（背光常亮） |

> 注：GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，请勿另作他用。SCL/SDA 与 OLED 版接线相同，可直接换屏。

## 3. 屏幕布局

```text
 ▓▓▓▓▓▓ 192.168.5.135 ▓▓▓▓▓▓   ← 蓝底白字横条，视觉主体
░ CPU     5% ░│░ 内存     16% ░ ← 白底卡片区：标签灰字 + 彩色数值，同行、条内居中
 ▓▓▓▓▓ 已运行 9天14时 ▓▓▓▓▓   ← 深灰页脚条
```

- 显示 IP / CPU / 内存 / 运行时间；IP 大字置于顶部蓝条
- 无数据时播放像素机器人等待动画（天线红灯闪 + 眨眼）
- 超过 3 秒无数据切回机器人动画并提示"NAS离线，重连中"
- 温度/网速/时间戳字段协议仍保留，但屏幕不显示

## 4. 数据协议

桥脚本每 1 秒通过串口发送一行 JSON（末尾 `\n`）：

```json
{"ip":"192.168.5.135","port":5666,"cpu":4.3,"mem":16.0,"cputemp":43,
 "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true,"uiType":"robot"}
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
| uiType | 数据显示界面样式 | 环境变量 UI_TYPE：default（缺省，经典三段式，IP 大字居中）/ card（分区卡片式，反白顶条 IP + CPU/内存左右分区 + 反白页脚）；缺失或非法值 ESP32 按 default 处理，旧固件忽略此字段 |

OLED 主固件 `ESP32_display.ino` 内置经典/卡片两套数据显示界面，按 uiType 动态切换（无数据/离线时的提示文字不变）；4 个动画变体草图仍可作为独立固件单独烧录。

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
# 上传 fnos_bridge.py 到该目录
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

脚本行为：串口不存在时循环等待（ESP32 没上电/被拔掉都不会退出）；写串口失败自动重开；日志同时写控制台和 `bridge.log`（每 10 条记 1 条，防止日志膨胀）。

### 5.4 应用中心 fpk 安装（替代 systemd，推荐）

不想 SSH 配 systemd 的话，可以把桥接做成 fnOS 应用中心的 app（`fpk/esp32-oled-bridge/`），装完后图形化改串口、点启动即可常驻，功能与 `fnos_bridge.py` 完全一致（数据协议不变，ESP32 固件无需改动），且**无需 pip 装 pyserial**（串口用 Python 标准库 termios 直写）。

打包（Windows / fnOS / macOS 均可；fnOS 自带 fnpack，Windows 从 [fnpack 文档](https://developer.fnnas.com/docs/cli/fnpack/) 下载二进制放到 `PATH` 或仓库 `.tools/` 目录）：

```bash
cd fpk/esp32-oled-bridge
./build.sh          # 产出 esp32-oled-bridge.fpk（已在本机 Windows 验证通过）
```

安装（二选一）：

```bash
appcenter-cli install-fpk esp32-oled-bridge.fpk   # 命令行直装（推荐，无需开设置）
```

或应用中心 → 设置 → 打开「手动安装应用」→ 选择 `esp32-oled-bridge.fpk`（该开关默认关闭，也可 `appcenter-cli manual-install enable` 打开）。

安装向导里选串口（或填 `/dev/serial/by-id/` 自定义路径）和数据界面样式（uiType）→ 启动，这两项作为初始配置（默认 /dev/ttyACM0 + 经典布局）。**之后的日常修改都在状态页的「设备设置」卡片里直接切换**（立即生效、自动保存），应用设置中不再提供这两项。

应用启动后 **fnOS 桌面出现「ESP32 状态屏」图标**，点击在 fnOS 桌面窗口内打开状态页（8964 端口，客户端式窗口而非浏览器标签）：串口设备/打开状态（等待设备还是已打开，含错误信息）、推送统计（累计行数、最近发送时间）、最近发送的 JSON 内容、最近 60 条运行日志，2 秒自动刷新——不用 SSH 就能确认"有没有在发"。运行日志文件在应用 `var/bridge.log`。

与 systemd 方式**二选一**（串口互斥，同时跑会互相干扰）。

## 6. ESP32 侧烧录

1. Arduino IDE 安装库：**GFX Library for Arduino**（by moononournation，库管理器搜此名）、**U8g2**（by oliver，只取其中文字库）、**ArduinoJson 7.x**（by Benoit Blanchon）。
2. 开发板选 **ESP32C3 Dev Module**（若列表中没有此项，先在开发板管理器安装 **esp32 by Espressif Systems**，需 2.x 以上，否则没有 USB CDC On Boot 选项），并确认两项关键设置：
   - **USB CDC On Boot: Enabled**（必须！不开则 Serial 走 UART0，收不到 NAS 数据，屏幕停在"等待NAS数据"）
   - Flash Size: 4MB
3. 打开 `ESP32_display_robot_card.ino` 上传；卡住 Connecting 时按住 BOOT 直到写入开始。
4. 首次编译慢（中文字体大）属正常；给 Windows Defender 加白名单可明显提速。
5. 上传完成后，把 ESP32 从电脑拔下，插到 NAS 的 USB 口。
6. 首次点亮如画面偏移/颠倒/红蓝对调，按 sketch 文件头注释里的宏微调（`TFT_COL_OFFSET` / `TFT_ROW_OFFSET` / 旋转参数 / `TFT_BGR`）。

## 7. 3D 打印外壳（case/）

三件套外壳把开发板 + 彩屏封装成整体，装配后约 40 × 48 × 42 mm：四条长边 R2 圆角、其余棱边直角，M2 自攻螺丝锁付。

| 零件 | 源文件 → STL（相对 `case/`） | 说明 |
| --- | --- | --- |
| 底面板 | `parts/esp32c3_base.scad` → `stl/esp32c3_base.stl` | 40×45×6.3；板坑容纳开发板，底边缺口走线、3 条横向散热孔打穿坑底；底面左右两长边 R2 圆角 |
| 盖子 | `parts/esp32c3_cover.scad` → `stl/esp32c3_cover.stl` | 罩住顶/左/右/后四面，左右墙各 3 个横向散热窗；顶面左右两长边 R2 圆角（连同墙体顶角） |
| 垫板（前面板） | `parts/display_shim.scad` → `stl/display_shim.stl` | 40×42×3.2，竖立为前面板，屏幕窗口四周留唇，四角 ⌀2.3 螺丝孔；四角 R2 圆角 |

装配后垫板四角圆角为成品四条长边的前段，与底面板、盖子的长边圆角同轴衔接，拼成完整的 R2 圆弧。

- 各零件多视角预览图在 `case/previews/`（含装配等轴测图 `assembly_iso.png`）
- 三版外观方案位于 `case/variants/`：`A_shape_only`（只改 R4 圆角与端面倒角）、`B_full`（下沉屏幕框、胶囊通风槽、齐平螺丝与 fnOS 凹刻）、`C_retro`（参考 [TinyTV 2](https://tinytv.us/About/) 的复古圆角框与前置格栅）；每版均含独立 OpenSCAD、STL 与装配预览，三版并排图见 `case/variants/comparison.png`
- B/C 前面板沉孔按直径 3.5 mm、深 1.2 mm 的小头 M2 螺丝预留，打印前需按实物螺丝头确认
- 配色试搭：浏览器打开 `case/color-preview/index.html`，360° 旋转 + 分解视图切换三件颜色（详见其目录内 README）
- 改模型后：用 OpenSCAD 把 `case/parts/*.scad` 重新导出 STL 到 `case/stl/`（ASCII 格式），再到 `case/color-preview/` 运行 `python build_data.py`（无 Python 环境可用 `powershell -ExecutionPolicy Bypass -File build_data.ps1`）刷新预览页内嵌几何

## 8. 常见问题

| 现象 | 排查 |
| --- | --- |
| 背光亮但无内容 | 检查 SCL/SDA/RES/DC/CS 五根信号线是否插错位、杜邦线是否接触不良 |
| 画面整体偏移/卷边 | 调 sketch 顶部 `TFT_COL_OFFSET` / `TFT_ROW_OFFSET`（不同批次常见 0/1/24/26） |
| 红蓝颜色对调 | sketch 顶部 `TFT_BGR` 改 `false` |
| 画面上下颠倒 | sketch 里旋转参数 `3` 改 `1` |
| 花屏/雪花点 | sketch 里 SPI 频率 `40000000` 降到 `20000000`；SPI 杜邦线尽量短 |
| 背光不亮 | BLK 引脚要接 3V3 |
| 中文显示不了 | 确认 U8g2 库已安装（Arduino_GFX 从它取中文字库） |
| 编译报错 `'PERIPH_SPI2_MODULE' was not declared` | esp32 核心包 4.0.0-alpha（IDF6）与 GFX 库 1.6.9 不兼容；已对本机 GFX 库 `src/databus/Arduino_ESP32SPI.cpp` 打 C3/IDF6 补丁（照核心包写法使能 SPI2 时钟）。重装 GFX 库会覆盖补丁：复发时可改用 esp32 核心稳定版 3.x，或等 GFX 库上游修复 |
| 小数项显示 0 | `doc["x"] \\| 0` 对 double 会返回默认值，必须用 `doc["x"].as<float>()`（本版已处理） |
| 屏幕卡在"等待NAS数据"（烧录成功） | 先查 USB CDC On Boot 是否 Enabled（见烧录章节）；再在 NAS 上 `cat /dev/ttyACM0` 看有没有 JSON；没有则查服务日志 |
| NAS 上找不到 ttyUSB0 | C3 原生 USB 枚举为 `/dev/ttyACM0`（`ls /dev/ttyACM*` 查看），不是 ttyUSB0 |
| IDE 串口监视器打不开端口 | 串口与 NAS 桥互斥：调试时先 `systemctl stop fnos-bridge`，完事再 `start` |
| CPU 一直 0 | 首帧为 0 属正常；持续为 0 检查服务日志是否有报错 |
| 重启 NAS 后不显示 | 确认 systemd 服务 enable 了；脚本会等 ESP32 上电自动续上 |
| 串口名漂移（ttyACM0→1） | NAS 插了多个 USB 串口设备，服务里改用 `/dev/serial/by-id/xxx`（`ls /dev/serial/by-id/` 查看） |

## 9. 文件清单

| 文件 | 用途 |
| --- | --- |
| `fnos_bridge.py` | NAS 侧桥接脚本（直读 /proc /sys，串口推送 + 文件日志，systemd 部署用） |
| `fpk/esp32-oled-bridge/` | fnOS 应用中心 fpk 包源码（图形化配置串口 + 启停，见 5.4） |
| `fpk/tools/` | fpk 辅助脚本：图标生成、Windows 打包权限修正 |
| `case/` | 3D 打印外壳三件套：OpenSCAD 源码 + STL + 预览图 + 配色预览页（见第 7 节） |
| `ESP32_display.ino` | ESP32 草图（U8g2 中文显示 + 超时离线提示，OLED 旧版） |
| `ESP32_display_robot_card/` | 本分支草图：机器人等待动画 + 数据页（0.96 寸彩屏 160×80）。uiType=card 分区卡片页 / uiType=default 经典三段式（缺省卡片），字段缺失或非法值按卡片处理 |
| `方案说明.md` | 本文档 |

## 10. 后续可扩展方向

- 滚动告警：桥脚本检测 CPU>90% / 磁盘 SMART 异常时推送 `alert` 字段，屏上滚动警示
- 多页翻屏：按键切换历史曲线（配合 u8g2 绘图）
- WiFi 版：桥脚本改为 HTTP 输出，ESP32 走无线，屏可摆任意位置
- 固件 OTA：ESP32 加 ArduinoOTA，以后改界面不用拔线