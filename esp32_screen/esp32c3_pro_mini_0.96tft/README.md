# ESP32-C3 Pro Mini + 0.96 TFT 外壳适配

本目录适配 **ESP32-C3 Pro Mini** 开发板（正面丝印 `ESP32-C3 PRO Mini`，背面丝印 `ESP32-C3-MINI_V1`），搭配与原项目相同的 **0.96 寸 SPI 彩屏（8 针 ST7735S，80×160）**。

- 主项目（Super Mini 版完整方案）：[esp32c3_mini_0.96tft](../esp32c3_mini_0.96tft/README.md)
- 仓库总说明：[Fnfo 根 README](../../README.md)
- 开发分支：`feature/esp32c3-pro-mini`

## 1. 与 ESP32-C3 Super Mini 版的区别

本外壳外观沿用 `../esp32c3_mini_0.96tft/case/variants/A_shape_only/`（简称 A 外观），**只有底板内部板坑长度不同**：

| 项目 | 原 Super Mini A 底板 | 本目录 Pro Mini 底板 |
| --- | --- | --- |
| 适配板子 | ESP32-C3 Super Mini（22.5×18 mm） | **ESP32-C3 Pro Mini**（PCB 板身 **18×24 mm** 实测） |
| 板坑尺寸（X × Y × 深） | 18.4 × 22.6 × 4.5 mm | **18.4 × 24.0 × 4.5 mm** |
| 板坑 X 范围 | 10.8 ~ 29.2 mm（居中） | **10.8 ~ 29.2 mm（不变）** |
| 板坑 Y 范围 | 1.2 ~ 23.8 mm | **1.2 ~ 25.2 mm**（底边侧 1.2 mm 间距不变，向屏幕侧 +Y 加长 1.4 mm） |
| 上盖 / 前面板 | A 外观 | **直接沿用 A（完全未改）** |
| 底座外廓 / 螺丝孔 / 走线缺口 / 定位槽 | 40×45×6.3 等 | **全部不变** |
| 底面防混内刻（凹刻深 0.5 mm） | `rocinn` + 版本字母 + 型号行 **`ESP32-C3 Super Mini`** | 型号行为 **`ESP32-C3 Pro Mini`**（与 Super Mini 型号行同位置同字号；本底板去掉了原字母 `A`，只刻型号） |

- 尺寸说明：板身长度 **24 mm** 为实物测量；商品页标注的 **25.5 mm** 是**含 Type-C 金属壳前端外伸**的总长（Type-C 壳比 PCB 前端外伸约 1.5 mm，落在底边走线缺口侧空间内，已实测可正常装配）。
- 商品简介页中混写的 `(22.52x18mm)` 为 Super Mini 模板参数，请勿据此判断板长。
- 当前 `case/stl/esp32c3_base.stl` 的板坑、外廓、孔位等装配几何与已通过实物打印试装的 24 mm 版本完全一致，仅底面凹刻字样改为型号标识（不影响装配，已打印的那块可直接继续用）。

### 板型与尺寸依据图（已纳入 git 存档）

![Pro Mini 商品尺寸标注图（宽 18 mm、含 Type-C 总长 25.5 mm）](images/dimensions.png)

![ESP32-C3 Pro Mini 正反面图（正面布局与背面丝印 ESP32-C3-MINI_V1）](images/board_front_back.png)

<details>
<summary>查看商品参数简介截图（含芯片 ESP32C3FN4、GPIO8 蓝灯等说明；其中 22.52×18 为模板串参数）</summary>

![商品参数简介截图](images/product_specs.png)

</details>

> 图片为商品资料截图存档（仅作适配核对参考，版权归原作者所有）；其中尺寸页 25.5 mm 为含 Type-C 总长，板身长度以实测 **24 mm** 为准。

## 2. 目录内容与配套零件来源

本目录**只画、只放 Pro Mini 专用底板**（`case/` 内不含上盖和前面板的 SCAD 或 STL 副本，避免重复维护）：

```text
esp32c3_pro_mini_0.96tft/
├── README.md                       # 本文档
├── images/                         # 适配依据存档图（商品参数、引脚图、正反面丝印与尺寸标注图）
│   ├── product_specs.png
│   ├── pinout.png
│   ├── board_front_back.png
│   └── dimensions.png
└── case/
    ├── parts/
    │   └── esp32c3_base.scad       # Pro Mini 专用底板 OpenSCAD 源文件（基于 A 底板，pocket_w = 24）
    └── stl/
        └── esp32c3_base.stl        # 已打印试装 OK 的 Pro Mini 专用底板（18.4×24.0 mm 板坑，底面刻型号）
```

| 零件 | 取用位置（相对仓库根目录） | 是否需重打 |
| --- | --- | --- |
| **底板（Pro Mini 专用）** | `esp32_screen/esp32c3_pro_mini_0.96tft/case/stl/esp32c3_base.stl` | **需打这一块**（若只为换板升级，已有 A 壳其余两件不用重打） |
| 上盖（沿用 A） | `esp32_screen/esp32c3_mini_0.96tft/case/variants/A_shape_only/stl/esp32c3_cover.stl` | 无需改动，直接沿用 |
| 前面板（沿用 A） | `esp32_screen/esp32c3_mini_0.96tft/case/variants/A_shape_only/stl/display_shim.stl` | 无需改动，直接沿用（也可换 B~F 任意外观） |

## 3. 打印与装配

- **底板打印姿态**：原底面贴床、**板坑朝上**、**无需支撑**；建议 0.2 mm 层高、3 层壁、15% ~ 20% 填充，PLA 或 PETG 均可。
- 坑底 3 条 `2.5 × 14 mm` 散热通孔随板坑自动居中（坑底前后各留 5.0 mm 实体）。
- **螺丝**：外壳合拢 6 颗 **M2×8 自攻**（四角 ⌀2.3 通孔 + ⌀3.5 沉孔等结构同 A），屏幕固定 4 颗 **M2×3 沉头（头径 4）**。
- **装板方向**：Type-C 口朝底边走线缺口（Y=0 侧），杜邦线从 `10.2 × 1.2 mm` 缺口（顶部 0.8 mm 悬桥）引出；随后立起前面板、扣上盖即可。
- **外观编号约定**：A~F 是外观款式编号，本目录用外层目录名 `esp32c3_pro_mini_0.96tft` 区分主板，因此**继续沿用原 A~F 编号**，本目录默认这套即对应原 **A** 外观。

### A~F 各编号外观与本底板的搭配关系（已按正式 STL 实测核对接口）

上盖、前面板都从原项目对应变体目录取：`esp32_screen/esp32c3_mini_0.96tft/case/variants/<目录名>/stl/`。

| 编号 | 原项目目录 | 上盖 / 前面板与本底板搭配 | 说明 |
| --- | --- | --- | --- |
| **A** | `A_shape_only` | **直接搭配（默认方案）** | 本底板基于 A 底板加长板坑，底面刻有 `ESP32-C3 Pro Mini` 型号字样 |
| **B** | `B_full` | **直接搭配** | B 底座接口与 A 相同（仅内刻字母不同），上盖孔位与 A 完全一致 |
| **D1** | `D1_tv` | **直接搭配** | 底座与上盖接口同 A（仅内刻不同）；D1 小电视造型全在前面板 |
| **D2** | `D2_tv` | **直接搭配** | 同 D1；D2 外伸天线在前面板顶部，与底板无关 |
| **E** | `E_eva` | **直接搭配** | 底座与上盖接口同 A（仅内刻不同）；E 纯配色全在前面板 |
| **F** | `F_tiga` | **直接搭配** | 底座与上盖接口同 A（仅内刻不同）；F 光之色带在前面板 |
| **C** | `C_retro` | **接口可装，圆角风格略有差异** | C 底座底部外圆角为 R5 / 倒角 0.8（A 为 R4 / 0.6），上盖外轮廓细节也略有圆润处理；孔位一致能合上，但若想保持 C 圆润造型一致，建议复制 C 的 `esp32c3_base.scad` 将 `pocket_w` 改为 `24` 另导一块 C 外形底板 |

> 注：Super Mini 七款底板底面也已同步加刻 `ESP32-C3 Super Mini`（保留原 `rocinn` 与版本字母），与本底板的 `ESP32-C3 Pro Mini` 在同一位置对称排版，翻到底面一眼区分。

## 4. 固件与接线（复用原项目）

Pro Mini 同为 ESP32-C3 芯片（ESP32-C3FN4，4 MB Flash），**固件直接复用原项目**：
`../esp32c3_mini_0.96tft/firmware/fnfo20`（烧录与串口/BLE 协议与原项目一致）。

彩屏按 **丝印 GPIO 号** 接线（信号脚与原板完全兼容；实物排针物理针位顺序请以板子丝印为准）：

![ESP32-C3 Pro Mini 引脚定义图](images/pinout.png)

| 彩屏 | 引脚 | Pro Mini 引脚图标注 |
| --- | --- | --- |
| GND | GND | 左侧 G |
| VCC | 3V3 | 左侧 3.3 |
| SCL | GPIO9 | 右侧 GPIO9 / SCL |
| SDA | GPIO8 | 右侧 GPIO8 / SDA |
| RES | GPIO10 | 右侧 GPIO10 |
| DC | GPIO4 | 左侧 GPIO4 |
| CS | GPIO5 | 右侧 GPIO5 |
| BLK | GPIO3（PWM 调光/真开关，固件 2.3.17+ 默认） | 左侧 GPIO3（丝印 3，左侧第 5 针，紧挨 DC/GPIO4 下方） |

> 注：GPIO8 兼板载蓝色 LED、GPIO9 兼 BOOT 按键，与原板一致。首次上电接线请核对 Type-C 侧电源脚（5V / G / 3V3）方向。
> 背光说明：Pro Mini 沿用 `fnfo20` 固件，自固件 **2.3.17** 起默认 `TFT_BL_PIN = 3`（GPIO3 5kHz PWM），在状态页「屏幕背光」可用开关真正通断背光并拖动滑块调亮度，跟随当前推送通道走 USB 串口或蓝牙 BLE（需配套支持 `/api/backlight` 的推送程序；蓝牙背光需应用 2.4.13+ 与固件 2.3.18+）。若 BLK 仍接左侧 `3.3`（3V3 电源直供），软件无法调 LED 电流，仅能把固件 `TFT_BL_PIN` 改为 `-1` 重烧后用面板开关熄/亮屏；改接时请**先拔 USB 断电**再挪线，别插到 `3.3` 或 `4`。

## 5. 修改与重新导出

若后续实测需要微调板坑（例如加装配间隙），改 `case/parts/esp32c3_base.scad` 中的 `pocket_w`（Y 向坑长）或 `pocket_l`（X 向坑宽），然后在本目录执行：

```bash
openscad --export-format binstl -o case/stl/esp32c3_base.stl case/parts/esp32c3_base.scad
```

本分支：`feature/esp32c3-pro-mini`（独立基于 A 适配 Pro Mini，原 Super Mini 目录 `esp32c3_mini_0.96tft` 未做任何改动）。
