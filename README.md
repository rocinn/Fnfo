# Fnfo

NAS / PC 状态小屏整体方案：把 fnOS NAS 或 Windows PC 的实时状态（IP、CPU、内存、
温度、运行时间）通过 **USB 串口**或**蓝牙 BLE 加密推送**，每秒一行 JSON 发给 ESP32
小屏实时显示。数据源侧直读系统接口（Linux `/proc`、`/sys`，Windows ctypes），零依赖、
零账号，不走 NAS API。

[![官网](https://img.shields.io/badge/官网-在线-0F6CBD)](https://fnfo.ok.kimi.link)

- 官网（小屏实时仿真 + 交互式 3D 外壳预览）：https://fnfo.ok.kimi.link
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
├── app/                             # 官网源码（Kimi 托管，Fluent 2 风格）
├── esp32_screen/                    # ESP32 屏幕固件（按 开发板_屏幕型号 分目录）
│   ├── esp32c3_mini_0.96tft/        # 主力方案：ESP32-C3 Super Mini + 0.96寸 ST7735S 彩屏
│   │   ├── firmware/fnfo20/         #   主固件：串口 + 蓝牙双通道（Arduino sketch）
│   │   ├── firmware/robot_card/     #   1.x 兼容固件：纯串口
│   │   ├── case/                    #   3D 打印外壳（OpenSCAD + STL + 配色预览）
│   │   ├── tools/firmware/          #   固件构建脚本 + Arduino 兼容补丁
│   │   ├── docs/                    #   设计文档存档
│   │   └── README.md                #   接线 / 烧录 / 部署 / CI / FAQ 完整方案说明
│   ├── esp32c3_mini_0.96oled/       # OLED 时代 sketch 存档（不再演进）
│   └── images/                      # 开发板与屏幕参考照片
└── source_data_app/                 # 数据源侧推送应用
    ├── bridge/                      # 独立桥接脚本 fnos_bridge.py（systemd 部署）+ PC 模拟器
    ├── fpk/fnfo/                    # fnOS 应用中心 fpk 包（appname=fnfo，内置状态页）
    ├── fpk/tools/                   # fpk 辅助脚本（图标生成、打包权限修正）
    └── exe/                         # Windows 客户端（PyInstaller，复用 fpk 应用源码）
```

## 快速开始

| 想做什么 | 去哪里 |
| --- | --- |
| 逛逛官网（仿真演示 + 3D 外壳配色预览） | https://fnfo.ok.kimi.link |
| 硬件清单 / 接线 / 屏幕烧录 / fnOS 部署 / 常见问题 | [esp32_screen/esp32c3_mini_0.96tft/README.md](esp32_screen/esp32c3_mini_0.96tft/README.md) |
| 打包 fnOS 应用（fpk） | `cd source_data_app/fpk/fnfo && ./build.sh`，详见其目录 [README](source_data_app/fpk/fnfo/README.md) |
| 构建 Windows 客户端（exe） | `python source_data_app/exe/build.py --version x.y.z` |
| 免应用中心的独立部署（systemd） | `source_data_app/bridge/fnos_bridge.py` |
| 调试屏幕（无 NAS 模拟数据源） | `source_data_app/bridge/fnos_sim.py` |
| 打印外壳 | `esp32_screen/esp32c3_mini_0.96tft/case/stl/` |

## 发布与构建（GitHub Actions）

推送标签自动构建并发布到 GitHub Release，无需配置额外 Secret：

| 推送标签 | 产物 | 工作流 / runner |
| --- | --- | --- |
| `fpk-v<版本>` | `fnfo-v<版本>.fpk` | `build-fpk.yml` / ubuntu-latest |
| `exe-v<版本>` | `fnfo-pc-v<版本>.exe` + SHA256 | `build-exe.yml` / windows-latest |
| `bin-v<版本>` | 固件 BIN + merged BIN + SHA256 | `build-bin.yml` / ubuntu-latest |

版本策略：

- **fpk 与 exe 统一版本**：同一版本号各打一次标签；fpk 版本取自
  `source_data_app/fpk/fnfo/manifest`，标签与 manifest 不符时 CI 直接失败
- **固件独立版本**：版本即 `firmware/fnfo20/fnfo20.ino` 中的 `FNFO_FW_VERSION`，
  只在固件代码变化时升级并打 `bin-v<固件版本>` 标签

## 数据协议

桥接端每秒推送一行 JSON（字段 `ip / cpu / mem / cputemp / uptime / rx / tx / ts /
online / uiType / name`）：串口明文，蓝牙经乐鑫 protocomm Security 1（X25519 + PoP +
AES-CTR）加密。固件多通道优先级串口 > 蓝牙，3 秒无高优先级数据自动接管。
字段定义见 [esp32c3_mini_0.96tft/README.md](esp32_screen/esp32c3_mini_0.96tft/README.md) 第 4 节。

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

MIT，见 [LICENSE](LICENSE)。
