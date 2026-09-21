# fnOS 状态显示屏方案（ESP32 + 0.96 寸 OLED，USB 串口直连版）

## 1. 方案概述

在 fnOS NAS 上插一块 ESP32 开发板 + 0.96 寸 I2C OLED 小屏，实时显示 NAS 的 IP 地址、CPU/内存占用、CPU 温度、运行时间、网络速度和当前时间。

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
| ESP32 Dev Board | 开发板，带 CH340/CP2102 USB 串口芯片 |
| 0.96 寸 I2C OLED | 4 针 SSD1306/SSD1315，128×64 |
| USB 数据线 | 连 NAS USB 口，建议 2 米内 |

### OLED 接线（与烧录时一致）

| OLED | ESP32 |
| --- | --- |
| GND | GND |
| VCC | 3.3V |
| SCL | GPIO22 |
| SDA | GPIO21 |

## 3. 屏幕布局

```javascript
192.168.5.135
CPU 5%  内存 16%
运行 9天14时  43C
下2.6MB/s 上781KB/s
2026-09-19 14:32:05
```

- 12px 中文字体，5 行；超过 3 秒无数据显示"NAS离线，重连中..."
- 时间由 ESP32 把时间戳 +8h 转北京时间，不依赖 ESP32 自身时钟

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
sudo usermod -aG dialout $USER   # 串口权限，重新 SSH 生效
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
Environment=SERIAL_DEV=/dev/ttyUSB0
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

## 6. ESP32 侧烧录

1. Arduino IDE 安装库：**U8g2**（by oliver）、**ArduinoJson 7.x**（by Benoit Blanchon）。
2. 开发板选 **ESP32 Dev Module**（选错成 S3 会报 Wrong chip）。
3. 打开 `ESP32_display.ino` 上传；卡住 Connecting 时按住 BOOT 直到写入开始。
4. 首次编译慢（中文字体大）属正常；给 Windows Defender 加白名单可明显提速。
5. 上传完成后，把 ESP32 从电脑拔下，插到 NAS 的 USB 口。

## 7. 常见问题

| 现象 | 排查 |
| --- | --- |
| 屏幕乱码/不亮 | 检查 SDA/SCL 是否接反，地址 0x3C 换 0x3D 试试 |
| 中文显示不了 | 确认用的是 U8g2 版草图，Adafruit GFX 字库不支持中文 |
| 小数项显示 0 | `doc["x"] \\| 0` 对 double 会返回默认值，必须用 `doc["x"].as<float>()`（本版已处理） |
| 屏幕卡在"等待NAS数据" | NAS 上 `cat /dev/ttyUSB0` 看有没有 JSON；没有则查服务日志 |
| CPU 一直 0 | 首帧为 0 属正常；持续为 0 检查服务日志是否有报错 |
| 温度显示 -- | 主板无 thermal_zone，无解（不影响其他项） |
| 重启 NAS 后不显示 | 确认 systemd 服务 enable 了；脚本会等 ESP32 上电自动续上 |
| 串口名漂移（ttyUSB0→1） | NAS 插了多个 USB 串口设备，服务里改用 `/dev/serial/by-id/xxx`（`ls /dev/serial/by-id/` 查看） |

## 8. 文件清单

| 文件 | 用途 |
| --- | --- |
| `fnos_bridge.py` | NAS 侧桥接脚本（直读 /proc /sys，串口推送 + 文件日志） |
| `ESP32_display.ino` | ESP32 草图（U8g2 中文显示 + 超时离线提示） |
| `方案说明.md` | 本文档 |

## 9. 后续可扩展方向

- 滚动告警：桥脚本检测 CPU>90% / 磁盘 SMART 异常时推送 `alert` 字段，屏上滚动警示
- 多页翻屏：按键切换历史曲线（配合 u8g2 绘图）
- WiFi 版：桥脚本改为 HTTP 输出，ESP32 走无线，屏可摆任意位置
- 固件 OTA：ESP32 加 ArduinoOTA，以后改界面不用拔线