# fnOS 状态显示屏方案（ESP32-C3 Super Mini + 0.96 寸 OLED，USB 串口直连版）

## 1. 方案概述

在 fnOS NAS 上插一块 ESP32-C3 Super Mini 开发板 + 0.96 寸 I2C OLED 小屏，实时显示 NAS 的 IP 地址、CPU/内存占用、CPU 温度、运行时间、网络速度和当前时间。

```javascript
┌────────────┐   USB线(供电+数据)   ┌──────────────┐   I2C   ┌────────┐
│  fnOS NAS  │ ───────────────────► │    ESP32     │ ──────► │  OLED  │
│            │   串口115200         │  读JSON刷新  │         │ 128x64 │
│ bridge脚本 │   每1秒一行JSON      │              │         │        │
└────────────┘                      └──────────────┘         └────────┘
```

**为什么不走 fnOS API**：fnOS 内部接口是 WebSocket + RSA/AES 加密协议，且开启两步验证后程序登录受限。本方案直接读取 Linux 的 `/proc`、`/sys`，零依赖、零账号、抗协议升级。

**为什么用 USB 不用 WiFi**：一根线供电+传数据，不受路由器影响，NAS 重启屏自动恢复，无需配网。

## 2. 硬件清单

| 物品 | 说明 |
| --- | --- |
| ESP32-C3 Super Mini | 开发板，原生 USB（无外挂串口芯片） |
| 0.96 寸 I2C OLED | 4 针 SSD1306/SSD1315，128×64 |
| USB 数据线 | 连 NAS USB 口，建议 2 米内 |

### OLED 接线（与烧录时一致）

| OLED | ESP32-C3 Super Mini |
| --- | --- |
| GND | GND |
| VCC | 3V3 |
| SCL | GPIO9 |
| SDA | GPIO8 |

> 注：GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，请勿另作他用。

## 3. 屏幕布局

```text
  CPU 5%   内存 16%
 ────────────────────
    192.168.5.135     ← 9x15 粗体居中，视觉主体
 ────────────────────
   已运行 9天14时
```

- 仅显示 IP / CPU / 内存 / 运行时间；IP 大字居中，上下细线分隔
- 超过 3 秒无数据显示"NAS离线，重连中..."（居中）
- 温度/网速/时间戳字段协议仍保留，但屏幕不显示

## 4. 数据协议

桥脚本每 1 秒通过串口发送一行 JSON（末尾 `\n`）：

```json
{"ip":"192.168.5.135","port":5666,"cpu":4.3,"mem":16.0,"cputemp":43,
 "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true}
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

安装向导里选串口（或填 `/dev/serial/by-id/` 自定义路径）→ 启动。之后改串口在**系统设置 → 应用设置**里改，保存后自动重启生效。

应用启动后 **fnOS 桌面出现「ESP32 状态屏」图标**，点击在 fnOS 桌面窗口内打开状态页（8964 端口，客户端式窗口而非浏览器标签）：串口设备/打开状态（等待设备还是已打开，含错误信息）、推送统计（累计行数、最近发送时间）、最近发送的 JSON 内容、最近 60 条运行日志，2 秒自动刷新——不用 SSH 就能确认"有没有在发"。运行日志文件在应用 `var/bridge.log`。

与 systemd 方式**二选一**（串口互斥，同时跑会互相干扰）。

## 6. ESP32 侧烧录

1. Arduino IDE 安装库：**U8g2**（by oliver）、**ArduinoJson 7.x**（by Benoit Blanchon）。
2. 开发板选 **ESP32C3 Dev Module**（若列表中没有此项，先在开发板管理器安装 **esp32 by Espressif Systems**，需 2.x 以上，否则没有 USB CDC On Boot 选项），并确认两项关键设置：
   - **USB CDC On Boot: Enabled**（必须！不开则 Serial 走 UART0，收不到 NAS 数据，屏幕停在"等待NAS数据"）
   - Flash Size: 4MB
3. 打开 `ESP32_display.ino` 上传；卡住 Connecting 时按住 BOOT 直到写入开始。
4. 首次编译慢（中文字体大）属正常；给 Windows Defender 加白名单可明显提速。
5. 上传完成后，把 ESP32 从电脑拔下，插到 NAS 的 USB 口。

## 7. 常见问题

| 现象 | 排查 |
| --- | --- |
| 屏幕乱码/不亮 | 检查 SDA/SCL 是否接反，地址 0x3C 换 0x3D 试试 |
| 中文显示不了 | 确认用的是 U8g2 版草图，Adafruit GFX 字库不支持中文 |
| 小数项显示 0 | `doc["x"] \\| 0` 对 double 会返回默认值，必须用 `doc["x"].as<float>()`（本版已处理） |
| 屏幕卡在"等待NAS数据"（烧录成功） | 先查 USB CDC On Boot 是否 Enabled（见烧录章节）；再在 NAS 上 `cat /dev/ttyACM0` 看有没有 JSON；没有则查服务日志 |
| NAS 上找不到 ttyUSB0 | C3 原生 USB 枚举为 `/dev/ttyACM0`（`ls /dev/ttyACM*` 查看），不是 ttyUSB0 |
| IDE 串口监视器打不开端口 | 串口与 NAS 桥互斥：调试时先 `systemctl stop fnos-bridge`，完事再 `start` |
| CPU 一直 0 | 首帧为 0 属正常；持续为 0 检查服务日志是否有报错 |
| 重启 NAS 后不显示 | 确认 systemd 服务 enable 了；脚本会等 ESP32 上电自动续上 |
| 串口名漂移（ttyACM0→1） | NAS 插了多个 USB 串口设备，服务里改用 `/dev/serial/by-id/xxx`（`ls /dev/serial/by-id/` 查看） |

## 8. 文件清单

| 文件 | 用途 |
| --- | --- |
| `fnos_bridge.py` | NAS 侧桥接脚本（直读 /proc /sys，串口推送 + 文件日志，systemd 部署用） |
| `fpk/esp32-oled-bridge/` | fnOS 应用中心 fpk 包源码（图形化配置串口 + 启停，见 5.4） |
| `fpk/tools/` | fpk 辅助脚本：图标生成、Windows 打包权限修正 |
| `ESP32_display.ino` | ESP32 草图（U8g2 中文显示 + 超时离线提示） |
| `方案说明.md` | 本文档 |

## 9. 后续可扩展方向

- 滚动告警：桥脚本检测 CPU>90% / 磁盘 SMART 异常时推送 `alert` 字段，屏上滚动警示
- 多页翻屏：按键切换历史曲线（配合 u8g2 绘图）
- WiFi 版：桥脚本改为 HTTP 输出，ESP32 走无线，屏可摆任意位置
- 固件 OTA：ESP32 加 ArduinoOTA，以后改界面不用拔线