# ESP32-C3 Super Mini 适配实施计划（usb-serial-port-esp32-c3-0.96寸 分支）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让本分支的固件草图、NAS 侧桥脚本与方案文档完整适配 ESP32-C3 Super Mini 硬件，使其可直接烧录使用。

**Architecture:** 三个文件的小幅适配，不改任何业务逻辑——草图把 I2C 引脚显式化为 C3 Super Mini 的 SDA=8 / SCL=9；桥脚本默认串口设备名从 CH340 特征的 `/dev/ttyUSB0` 改为原生 USB CDC 的 `/dev/ttyACM0`；README 同步硬件清单、接线表、Arduino IDE 板卡设置（ESP32C3 Dev Module + USB CDC On Boot: Enabled）与常见问题。

**Tech Stack:** Arduino（U8g2 中文显示、ArduinoJson 7）、Python3 + pyserial（NAS 侧桥）。

**Spec:** 本次为有界改动，无独立 spec 文件；设计于 2026-10-10 会话中确认，要点如下（实现者据此工作）：

- 目标硬件为 ESP32-C3 Super Mini（ESP32-C3FN4，4MB flash，**原生 USB**，板上无 CH340/CP2102 串口芯片），OLED 为 0.96 寸 SSD1306/SSD1315 I2C 128×64。
- 与现有代码/文档假设的三处硬件冲突：
  1. I2C 引脚：经典 ESP32 为 SDA=GPIO21 / SCL=GPIO22；C3 Super Mini 板载丝印为 **SDA=GPIO8 / SCL=GPIO9**。
  2. USB 串口：原生 USB CDC 在 Linux 上枚举为 **`/dev/ttyACM0`**，不是 `/dev/ttyUSB0`。
  3. Arduino IDE：开发板须选 **"ESP32C3 Dev Module"**，且 **USB CDC On Boot 必须 Enabled**，否则 `Serial` 映射到未接线的 UART0（GPIO20/21），屏幕永远停在"等待NAS数据"。
- 草图的串口读取、3 秒超时离线、JSON 解析、绘制逻辑**零改动**；桥脚本的采集/重连/日志逻辑**零改动**。
- 本分支不做多板条件编译；经典 ESP32 支持保留在 main 等分支。

## Global Constraints

- 目标硬件唯一：ESP32-C3 Super Mini（引脚以板上丝印为准）。
- I2C 引脚固定：`OLED_SDA = 8`、`OLED_SCL = 9`。GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，不得在文档中建议另作他用。
- 串口波特率两侧保持 115200（USB CDC 下波特率仅为形式参数）。
- NAS 侧默认串口设备：`/dev/ttyACM0`。
- Arduino IDE 目标设置（写入文档的准确措辞）：开发板 `ESP32C3 Dev Module`；`USB CDC On Boot: Enabled`；`Flash Size: 4MB`。
- 依赖库不变：U8g2（by oliver）、ArduinoJson 7.x（by Benoit Blanchon）。
- 按全局规则，本计划**不含任何 git 暂存/提交步骤**；改动是否入库由用户决定。
- 本机无 Arduino 工具链，草图只能静态核验；编译与上屏验证由用户在硬件上完成（Task 4）。

## Review Focus

规格隐含、但任务测试覆盖不到、最容易坑到使用者的五类输入/失效模式（已把对应的人工验证步骤钉进所属任务）：

1. **USB CDC On Boot 忘了开** → 编译烧录都成功，但屏幕永远"等待NAS数据"。预期：按 Task 3 烧录设置表设置后数据恢复（钉在 Task 3 步骤 4、Task 4 步骤 2）。
2. **NAS 上按旧名找 ttyUSB0** → bridge 日志循环"串口暂不可用"。预期：默认值改为 ttyACM0 后服务正常打开端口（钉在 Task 2 步骤 3、Task 4 步骤 3）。
3. **按旧习惯接线 SDA21/SCL22** → 屏幕不亮。预期：接线表与代码注释一致指向 GPIO8/9（钉在 Task 1 步骤 1、Task 3 步骤 3）。
4. **IDE 串口监视器与 NAS 桥抢占同一端口** → 一侧打不开串口。预期：FAQ 明确"调试时先 `systemctl stop fnos-bridge`"（钉在 Task 3 步骤 5）。
5. **dialout 权限未覆盖 ttyACM**（非标准 udev 环境）→ 桥日志 Permission denied。预期：文档保留 `usermod -aG dialout` 并说明对 ttyACM 同样生效（钉在 Task 3 步骤 5）。

---

### Task 1: 草图适配 `ESP32_display.ino`

**Files:**
- Modify: `ESP32_display/ESP32_display.ino`（头部注释约 1-9 行、`#include` 区约 23-25 行、`setup()` 约 35-40 行）

**Interfaces:**
- Consumes: 无（首个任务）。
- Produces: 宏 `OLED_SDA`（值 8）、`OLED_SCL`（值 9）；Task 3 的接线表必须与此一致。

- [ ] **Step 1: 改头部注释块**

标题行（第 2 行）改为：

```cpp
 * fnOS 状态显示屏 —— ESP32-C3 Super Mini + 0.96寸 I2C OLED (128x64)
```

接线注释（第 4-8 行）改为：

```cpp
 * 硬件接线（OLED -> ESP32-C3 Super Mini）:
 *   GND -> GND
 *   VCC -> 3V3
 *   SCL -> GPIO9
 *   SDA -> GPIO8
 *
 * 烧录注意: 开发板选 ESP32C3 Dev Module，USB CDC On Boot 必须 Enabled，
 *           否则 Serial 走 UART0，收不到 NAS 数据。
```

- [ ] **Step 2: 加引脚宏定义**

在 `#include <Wire.h>` 之后、U8g2 构造行之前插入：

```cpp
// C3 Super Mini 板载丝印 SDA=8 / SCL=9；经典 ESP32 Dev Board 为 SDA=21 / SCL=22
#define OLED_SDA 8
#define OLED_SCL 9
```

- [ ] **Step 3: setup() 显式初始化 I2C 引脚**

在 `Serial.begin(115200);` 之后、`display.begin();` 之前插入一行：

```cpp
  Wire.begin(OLED_SDA, OLED_SCL);
```

其余任何逻辑（loop、parseLine、tsToBJT、draw、showMsg）不动。

- [ ] **Step 4: 静态验证**

```bash
grep -n "GPIO21\|GPIO22" ESP32_display/ESP32_display.ino   # 期望: 无输出
grep -c "Wire.begin(OLED_SDA, OLED_SCL)" ESP32_display/ESP32_display.ino   # 期望: 1
git diff --stat -- ESP32_display/ESP32_display.ino         # 期望: 改动仅限注释/宏/一行插入
```

- [ ] **Step 5: 用户硬件验证（不阻塞后续任务）**

用户在 Arduino IDE 按 Global Constraints 设置后编译，期望零错误零警告级错误；编译通过即本任务完成。

### Task 2: 桥脚本默认串口名 `fnos_bridge.py`

**Files:**
- Modify: `fnos_bridge.py`（docstring 第 8、13 行附近；第 22 行 `SERIAL` 默认值）

**Interfaces:**
- Consumes: 无。
- Produces: 默认设备名 `/dev/ttyACM0`；Task 3 的 systemd 单元示例 `SERIAL_DEV` 必须使用同一值。

- [ ] **Step 1: 改默认值**

第 22 行：

```python
SERIAL    = os.environ.get("SERIAL_DEV", "/dev/ttyACM0")
```

- [ ] **Step 2: 同步 docstring**

docstring 中"每 1 秒把一行 JSON 写到 USB 串口（/dev/ttyUSB0）"改为"（/dev/ttyACM0，ESP32-C3 原生 USB CDC）"；用法示例 `SERIAL_DEV=/dev/ttyUSB0` 改为 `SERIAL_DEV=/dev/ttyACM0`。采集、`open_serial` 重连循环、主循环、日志逻辑一律不动。

- [ ] **Step 3: 静态验证**

```bash
python -m py_compile fnos_bridge.py      # 期望: 退出码 0，无输出
grep -n "ttyUSB" fnos_bridge.py          # 期望: 无输出
git diff -- fnos_bridge.py               # 期望: 仅 3 处字符串改动（docstring 两处 + 默认值一处）
```

### Task 3: README 同步更新

**Files:**
- Modify: `README.md`（标题与概述 1-5 行、硬件清单 19-25 行、接线表 27-34 行、systemd 单元 92-107 行、烧录 116-123 行、常见问题 124-135 行）

**Interfaces:**
- Consumes: Task 1 的引脚（SDA=8 / SCL=9）、Task 2 的设备名（/dev/ttyACM0），全文取值必须一致。

- [ ] **Step 1: 标题与概述改为 C3 Super Mini 主语**

第 1 行标题、第 5 行概述中的 "ESP32 开发板" 改为 "ESP32-C3 Super Mini 开发板"，其余叙述不动。

- [ ] **Step 2: 硬件清单表**

| 物品行 | 改为 |
| --- | --- |
| ESP32 Dev Board | ESP32-C3 Super Mini（说明列：原生 USB，无外挂串口芯片） |

USB 数据线行不变。

- [ ] **Step 3: 接线表**

改为（列结构与原表一致）：

| OLED | ESP32-C3 Super Mini |
| --- | --- |
| GND | GND |
| VCC | 3V3 |
| SCL | GPIO9 |
| SDA | GPIO8 |

表下追加一行注：GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，请勿另作他用。

- [ ] **Step 4: 烧录章节**

保留 U8g2/ArduinoJson 库安装说明，板卡与设置改为：

1. 开发板选 **ESP32C3 Dev Module**；
2. 关键设置：**USB CDC On Boot: Enabled**（加粗并注明"不开则收不到数据，屏幕停在'等待NAS数据'"）、Flash Size: 4MB；
3. 保留"上传卡住 Connecting 时按住 BOOT"提示。

- [ ] **Step 5: systemd 单元与常见问题**

- `Environment=SERIAL_DEV=/dev/ttyUSB0` 改为 `Environment=SERIAL_DEV=/dev/ttyACM0`；
- 常见问题表新增 3 行：①屏幕一直"等待NAS数据"（已烧录成功）→ 查 USB CDC On Boot；②NAS 上找不到 ttyUSB0 → C3 原生 USB 是 `/dev/ttyACM0`（`ls /dev/ttyACM*`）；③IDE 串口监视器打不开端口 → 与 NAS 桥互斥，先 `systemctl stop fnos-bridge`；
- 原"串口名漂移（ttyUSB0→1）"行改写为 ttyACM0 表述，保留 `/dev/serial/by-id/` 建议；
- 保留 `sudo usermod -aG dialout $USER`，并注明对 ttyACM 设备同样生效。

- [ ] **Step 6: 静态验证**

```bash
grep -n "GPIO22" README.md            # 期望: 无输出
grep -n "ttyUSB0" README.md           # 期望: 无输出
grep -n "ESP32 Dev Module" README.md  # 期望: 无输出（注意勿误伤 ESP32C3 Dev Module）
grep -n "ttyACM0" README.md           # 期望: ≥2 处（systemd + FAQ）
grep -n "USB CDC On Boot" README.md   # 期望: ≥2 处（烧录 + FAQ）
grep -n "GPIO9" README.md             # 期望: ≥1 处（接线表）
```

另通读第 4 节（数据协议）、第 8 节（文件清单）确认无需改动（协议与文件名未变）。

### Task 4: 硬件端到端验收（用户人工执行）

**Files:** 无代码产出；验收门。

**前置:** Task 1-3 完成；用户已把新 `fnos_bridge.py` 放回 NAS 并更新服务 `SERIAL_DEV`。

- [ ] **Step 1: 编译烧录**

Arduino IDE 按 Global Constraints 设置，上传成功。

- [ ] **Step 2: 上屏**

烧录后屏幕显示"等待NAS数据..."；USB 插入 NAS 后 1-2 秒内出现完整 5 行状态（IP/CPU/内存/运行/网速/时间）。若一直等待 → 回查 Review Focus 第 1 条。

- [ ] **Step 3: NAS 侧确认**

```bash
ls /dev/ttyACM*                      # 期望: /dev/ttyACM0 存在
journalctl -u fnos-bridge -n 20      # 期望: "串口已打开: /dev/ttyACM0"
```

- [ ] **Step 4: 恢复能力**

重启 NAS → 服务自恢复、屏幕自动续显（脚本等串口逻辑原本就有，验证未被破坏）。
