# fnfo（fnOS fpk 应用包源码，2.4.8）

把独立桥接脚本 `source_data_app/bridge/fnos_bridge.py` 的功能包装成 fnOS 应用中心的
Native 应用，并在 2.1
定型为**串口 / 蓝牙 BLE 双通道推送**（2.0 的 Wi-Fi HTTP 推送与蓝牙配网已移除）：

- `serial`（第 1 通道，默认，1.x 兼容）：每秒一行 JSON 写 USB 串口，纯标准库 termios，无需 pyserial
- `ble`（第 2 通道，`app/ble_worker.py`）：raw protocomm Security 1 会话建立后向 `fnfo-push`
  自定义端点（GATT FF54）每秒写加密 JSON；2.2 固件广播名唯一（`FNFO_` + 蓝牙 MAC 末 4 位，
  如 `FNFO_3A7F`），主机端在状态页扫描后**手动选定指定设备**才连接（2.2.5 起不再自动发现，
  多台屏幕在场时按名/MAC 对照选定，选定值持久化）；断线每 2 秒重连、
  队列丢最旧保最新；BLE 只用于数据传输，不承担配网
- 两通道独立推送：串口与 BLE 可同时开启、互不阻塞，不通的通道自动跳过并记录自己的错误；状态页开关切换
- **串口连接与推送解耦**：「串口设置」中的串口配置始终尝试连接（失败每 2 秒重试），
  USB 串口开关只决定是否发送数据，不关闭串口
- **屏幕背光开关与亮度滑块**（应用 2.4.12 起支持 USB 串口、2.4.13 起支持跟随通道走蓝牙 BLE；需固件 2.3.18+ 才支持蓝牙背光）：位于独立的「屏幕背光」
  卡片，开关控制背光通断，滑块 5%–100% 调亮度（滑块拖动 160ms 防抖发送，未完成的请求自动合并补发最后一档）。
  **背光跟随当前推送通道**：串口推送开启且在线时优先走 USB 串口，串口推送关闭（或掉线回退）且蓝牙开启时走 BLE `fnfo-push` 加密通道，
  不再强制借用 COM/串口设备；两者都未开启时明确提示先开启通道。固件默认 `TFT_BL_PIN = 3`（BLK 接开发板丝印 `3` / GPIO3，5kHz LEDC PWM 真正调节背光电流）；
  若 BLK 接 3V3 直供且固件 `TFT_BL_PIN = -1`，开关退化为面板 `DISPON/DISPOFF` 亮/熄屏（不能调 LED 亮度）。
  请求走 `POST /api/backlight`，由主循环安全点下发并等固件应答确认；开关/亮度回写 `bridge.conf` 的
  `BACKLIGHT` / `BACKLIGHT_LEVEL` 键，当前通道重连（含 BLE 新会话建立）后自动补发同步，旧固件不应答时只试一次不反复阻塞推送。
- 状态页顶部仅保留「数据推送 / 进程已运行」卡片，「当前界面主题」切换位于页面右上角；
  主体包含「串口设置 / 屏幕背光 / 数据界面 / 蓝牙连接」模块：数据界面以像素级仿真缩略图直接点选
  （下方标注 1–7，右上角绿勾标记，2.4.3 起按窗口宽度自适应平铺、等宽铺满每行，放不下的自动换行，无左右滑动/悬浮箭头）；串口、蓝牙推送开关分别并入「串口设置」
  与「蓝牙连接」，屏幕背光独立成卡并跟随通道，通道错误各自归入对应卡片；「蓝牙连接」顶部可检测/一键修复蓝牙环境，
  并可扫描周边 Fnfo 屏手动选定目标设备（未选定不连接）；
  所有写接口拒绝第三方站点发起的跨站请求（Sec-Fetch-Site，旧客户端回退 Origin/X-Forwarded-Host 比对）
- 状态页「数据界面」卡片支持每布局 DIY 配色（2.4.0）：色板取色（自定义弹窗，支持 HEX 输入）、单键恢复、
  「重置当前布局」，经推送 JSON 的 `colors` 字段下发（只携带当前布局的 `#RRGGBB`
  覆盖键值，存储只存非默认项并回写 `bridge.conf` 的 `UI_COLORS` 键），需固件 2.3.5+，
  旧固件忽略该字段不受影响；8 张布局缩略图按自定义色实时渲染预览。2.4.1 新增第 5 布局
  `eva`（E 唯一参考布局，7 个配色槽，需固件 2.3.9+；旧固件收到 `eva` 回退 `card`）；2.4.2 新增第 6 / 7 布局
  `d1` / `d2`（D1 蓝青复古电视 OSD 屏 / D2 品牌粉信号电平台，d1 为 6 个 / d2 为 7 个配色槽，需固件 2.3.10+；旧固件收到回退 `card`）；
  2.4.9 新增第 8 布局 `tiga`（F 光之色带平直光条屏：19 段拉直光带从中心向两侧展开点亮，屏幕内无蓝点，6 个配色槽，需固件 2.3.15+；旧固件收到 `tiga` 回退 `card`）；
  2.4.3 起布局缩略图改为自适应网格平铺（自适应宽度、等宽铺满每行、多余换行，移除横向滑动与左右箭头），
  FPK 与 EXE（默认窗口宽 960）表现一致。2.4.1 同时修复
  `update_conf` 在应用重启重写 `bridge.conf` 时丢失 `UI_COLORS` 的问题；
  真机屏幕回读（`/api/screenshot`）在 Windows 串口上增加写后 `flush` 与 Python 缓冲流式解析（不再用 `PurgeComm`），
  支持固件 2.3.9+ 的 CRC32 尾帧校验并在坏帧时自动重传，同时兼容旧固件无 CRC 尾格式
- BLE 依赖（bleak/dbus-fast/protobuf/cryptography 及闭包）**离线打包**在 `app/vendor/`
  （解包 wheel + `requirements.lock`，见 `app/esp_prov/README.md` 与 vendor 内 dist-info 许可证）

> 应用曾用名 `esp32-oled-bridge`：安装 fnfo 时会自动停止并卸载旧版、迁移
> 串口/界面/主题配置（`cmd/install_callback` → `migrate_legacy_app`），无需手动处理。
> 1.x 串口固件（`esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card`）完全兼容；
> 蓝牙通道需刷 2.1 固件 `firmware/fnfo20`（见 esp32_screen/esp32c3_mini_0.96tft/README 6.1）。
> 从 2.0 升级时，旧配置中的 `PUSH_TRANSPORT`/`WIFI_*` 键会在 `update_conf` 重写时自动丢弃。

应用启动后，**fnOS 桌面会出现「Fnfo」图标**，点击在 fnOS 桌面窗口内打开
bridge 内置的状态页（8964 端口，内容铺满窗口宽度，8 款布局缩略图自适应平铺、等宽铺满每行，放不下的自动换行，无左右滑动与悬浮箭头；EXE 默认窗口宽 960）：串口设置、数据界面仿真图选择、
蓝牙连接与通道状态、顶部推送统计与运行时长、运行日志（最近 2048 条，逐条记录不抽样，
最新在最上并显示当前条数），页脚显示版本号与状态页端口，2 秒自动刷新。
`upgrade_callback` 在升级后强制重启 bridge，避免残留旧版本进程。

## 打包与安装

```bash
./build.sh                          # Windows / fnOS / macOS 均可，产出 fnfo-v<版本号>.fpk
appcenter-cli install-fpk fnfo-v<版本号>.fpk
```

或：应用中心 → 设置 → 开启「手动安装应用」→ 上传 fpk 文件。

fnpack 获取：fnOS 自带；Windows/macOS 从 <https://developer.fnnas.com/docs/cli/fnpack/> 下载，
放入 `PATH`，或放到仓库根目录 `.tools/` 下（build.sh 会自动找到）。
注意：Windows 上 fnpack 打包会丢失可执行位，build.sh 会调用
`../tools/fix_fpk_modes.py` 修正 tar 内权限（需要本机有 python）。CI 锁定 fnpack 1.2.3（不签名）；
本机若装 fnpack ≥1.3（默认要求开发者证书签名），仅做本地调试可用 `fnpack build --nosign` 生成未签名包
（`--nosign` 仅供本机调试，正式分发请按 fnOS 要求配置开发者证书或走 CI 构建）。

## CI 自动构建（GitHub Actions）

`.github/workflows/` 支持三类独立标签，均上传 **Actions Artifacts**；
标签触发时还创建同名 **GitHub Release** 并附上产物：

| 标签示例 | 工作流 / runner | 产物 |
| --- | --- | --- |
| `fpk-v2.2.0` | `build-fpk.yml` / `ubuntu-latest` | `fnfo-v2.2.0.fpk` |
| `exe-v2.2.0` | `build-exe.yml` / **`windows-latest`** | `fnfo-pc-v2.2.0.exe` + SHA256 |
| `bin-v2.2.0` | `build-bin.yml` / `ubuntu-latest` | ESP32-C3 应用 BIN、merged BIN + SHA256 |

例如：`git tag exe-v2.2.0 && git push origin exe-v2.2.0`；固件同理使用
`git tag bin-v2.2.0 && git push origin bin-v2.2.0`。EXE/BIN 的标签版本会同时写入
程序内部版本号和文件名，无需先修改源码。Actions 页面手动触发时填写 `x.y.z`，
只构建和发布，不创建标签 Release。

发布统一使用仓库自带 `GITHUB_TOKEN`，无需配置额外 Secret（EXE 工作流使用
GitHub 托管 `windows-latest`，无需自建 runner）。同一标签重跑时，Release 已存在
则替换附件（`gh release upload --clobber`），避免重复文件导致失败。

## 结构

```
manifest                 应用元信息（appname/version/display_name/依赖 python312 运行时；
                         打包时 fnpack 会自动重排并追加 checksum）
ICON.PNG / ICON_256.PNG  应用图标（由 ../tools/make_icons.py 生成，无 Python 时
                         可用等价的 ../tools/make_icons.js：node make_icons.js。
                         屏内文字由 ../tools/stamp_ip_text.ps1 用系统字体渲染，
                         需 Windows PowerShell，改图后重跑）
config/privilege         run-as root（访问 /dev/ttyACM* 需要；个人手动安装可用，
                         上架官方应用中心时受限制）
config/resource          资源声明（本应用无 docker / 无数据共享，空 JSON）
wizard/install           安装向导：仅提示、无需填写任何配置（初始值为默认串口
                         /dev/ttyACM0 + 经典布局；安装后到状态页「串口设置 / 数据界面」卡片修改）
wizard/config            应用设置表单：仅提示设置已迁移到状态页（串口/蓝牙/界面
                         的日常修改在状态页卡片中完成）
cmd/main                 生命周期管理 start/stop/status（pidfile + pgrep 兜底）
cmd/install_init         安装前准备（无操作，fnpack 要求文件存在）
cmd/install_callback     安装完成：落盘向导选择的串口，记录检测到的串口设备
cmd/upgrade_*            升级前/后（保留 etc/var 数据，记日志）
cmd/uninstall_*          卸载前/后（无操作，var 按系统默认保留）
cmd/config_init          打开设置前：无操作（设置已迁移到状态页，保留占位以满足
                         fnpack 对 9 个生命周期脚本的要求）
cmd/config_callback      保存设置：更新配置并自动重启 bridge
app/bridge.py            桥接守护进程：/proc、/sys 采集 + 双通道推送状态机
                         （SerialSender 非阻塞串口 / BlePushSender 加密 BLE，独立推送）+
                         内嵌状态页 HTTP 服务（8964，标准库 http.server）；
                         UI_TYPE 决定推送 JSON 里 uiType 字段（状态页「数据界面」绿勾回显）
app/tft_sim.py           状态页 160×80 像素级仿真资源（U8g2 原始字库 + JS 渲染器，
                         由 ../tools/sync_tft_sim.js 从官网 tftSim.ts / u8g2Fonts.ts 生成，
                         经 GET /tft_sim.js 提供给状态页 canvas 绘制布局缩略图）
app/ble_worker.py        BLE 推送 worker：蓝牙分层预检 preflight()（内核硬件 sysfs 探测
                         / 驱动 / BlueZ 服务 / 适配器注册 / 电源 / rfkill / 权限 → 中文结论，
                         Windows 走 WinRT 无线电枚举；可修复状态附带 fix 动作计划，
                         run_fix() 执行白名单命令：apt 装 bluez / systemctl / rfkill /
                         modprobe / D-Bus 适配器上电）
                         + 断线重连的 fnfo-push Security 1 加密推送 sender（BlePushSender，
                         2.2.5 起未选定地址时待机，不自动发现）
                         + scan_devices()：状态页下拉的周边 Fnfo 设备扫描（FNFO_ 前缀或服务
                         UUID，按 RSSI 降序）
app/esp_prov/            乐鑫 ESP-IDF protocomm 客户端精简版（固定提交，Apache-2.0，窄补丁，
                         仅保留 BLE 推送所需的 Security 1 会话与自定义端点加解密；
                         来源与裁剪说明见其 README.md）
app/vendor/              离线 BLE 依赖闭包（解包 wheel：bleak/dbus-fast/protobuf/
                         cryptography/cffi/pycparser + requirements.lock；
                         启动时自动把该目录加入 sys.path）
app/scripts/app_helper.sh  cmd/* 共用：python 查找 / 配置落盘（%q 转义，0600）/
                           串口探测 / 安全配置摘要 log_conf_safe（不输出敏感值）
app/ui/config            桌面入口声明（fnOS 生成桌面图标）。type=iframe：点击后
                         在 fnOS 桌面窗口内加载状态页（桌面窗口模式），而非浏览器
                         新标签页。title/port/icon 为硬编码值——实测部分 fnOS 版本
                         不替换 {display_name}/{port} 变量，会导致桌面名称显示成
                         entry key、点击无反应
app/ui/images            桌面图标（由 ../tools/make_icons.py 一并生成，
                         青蓝渐变圆角底 + 白色面板小屏正面（屏 + 竖向透气孔）+ 系统字体「IP」）
```

> 注：fnpack 1.2.3 要求 `cmd/` 下 9 个生命周期脚本（main + install/upgrade/uninstall/config
> 的 init/callback）全部存在，缺一不可。manifest 声明 `service_port=8964` +
> `desktop_uidir=ui` 后，桌面图标与状态页入口由 fnOS 自动生成。

## 运行时数据流

`etc/bridge.conf` 配置键（`app_helper.sh update_conf` 补缺省、`%q` 转义、0600 权限；
`log_conf_safe` 只输出通道开关与适配器状态，敏感值不进日志）：

```ini
SERIAL_DEV=/dev/ttyACM0        UI_TYPE=default       THEME=auto
SERIAL_PUSH=1                  # 仅控制串口数据推送（1/0），串口连接始终按 SERIAL_DEV 尝试
BLE_PUSH=0                     # BLE 通道开关（1/0），默认关；两路可同时为 1
BLE_ADAPTER=hci0               BLE_DEVICE_ADDR=      # 状态页选定的蓝牙设备 MAC，空 = 未选定（不连接）
UI_COLORS={}                 # 各布局非默认配色覆盖（JSON），update_conf 重写时保留
BACKLIGHT=1                  # 屏幕背光开关（1/0），当前背光通道（串口/BLE）重连后自动同步到固件
BACKLIGHT_LEVEL=100          # 背光亮度百分比（5..100，0..100 合法；GPIO3 PWM 模式生效）
```

状态页「串口设置」（或安装默认/已有配置）→ `bridge.conf` → `cmd/main start` 以 root
拉起 `app/bridge.py`（stderr/stdout 重定向到 `var/bridge.log`）→ 主循环每秒构造 JSON，
经各启用 sender 独立推送：`serial` 写串口（拔掉自动重试）/ `ble` 经 Security 1 写
`fnfo-push`（选定设备，断线重连）。通道切换由状态页发起，主循环安全点执行，各路错误互不清除；
开关状态回写 bridge.conf，重启保留。
串口设备在「串口设置」卡片修改；数据界面（uiType：`default` 经典布局 / `card` 分区卡片 /
`bars` 进度条卡片（温度+网速）/ `dash` 深色仪表盘（设备名+时钟+进度条+大号底部网速/IP，
无圆点/分割线/「在线」字样）/ `eva` E 唯一参考数据屏（紫顶栏 fnOS/时钟+翠绿/暖橙分段条+底部 IP）/
`d1` D1 蓝青复古电视 OSD 屏（内嵌细框+大 IP+OSD 仪表+温度网速）/ `d2` D2 品牌粉信号电平台（双竖直电平柱+同色大百分比+粉页签 IP 卡）/
`tiga` F 光之色带平直光条屏（红 CPU / 蓝紫 MEM 19 段原 V 拉平光带、中心向两侧展开 + 大 IP + 温度网速，无蓝点）；
`bars`/`dash` 需 2.3.0+ 固件，`eva` 需 2.3.9+ 固件，`d1`/`d2` 需 2.3.10+ 固件，`tiga` 需 2.3.15+ 固件，建议 2.3.17+ 获得全部
8 款界面、校准排版、背光 PWM 调光与真机屏幕回读）在「数据界面」卡片以实时仿真缩略图点选；真机像素回读可调用
`POST /api/screenshot`（走 USB 串口，与推送在同一主循环安全点串行执行，需 2.3.1+ 固件）；背光开关与亮度走
`POST /api/backlight`（`{"on":bool,"level":0..100}`，串口背光需固件 2.3.16/2.3.17+，蓝牙背光需固件 2.3.18+ 且应用 2.4.13+）。
蓝牙环境检测/修复、推送开关与目标设备选定均在「蓝牙连接」卡片
（POST /api/serial_dev、/api/ui_type、/api/ble_device，
均回写 bridge.conf 并即时生效，重启后保留；BLE 设备切换由主循环安全点重建推送线程）。

bridge 在 8964 端口提供状态页（`/` 页面 + `/tft_sim.js` 仿真脚本 + `/api/status` JSON）与通道 API：
`/api/bluetooth`（蓝牙分层预检：硬件/驱动/服务/适配器/电源，附 `hardware` 判定字段）、`/api/transport`（`{"serial":bool,"ble":bool}`）、
`/api/ble_scan`（扫描周边 Fnfo 设备，约 8 秒）、`/api/ble_device`（选定目标设备 MAC，不自动发现）、
`/api/ble_fix`（执行蓝牙一键修复：白名单命令 + D-Bus 上电，同源校验，过程写入日志）、
`/api/backlight`（屏幕背光开关与亮度：`{"on":bool,"level":0..100}`，跟随当前推送通道经串口或 BLE 下发 `backlight` 命令并等固件确认，回写 `BACKLIGHT` / `BACKLIGHT_LEVEL`）。
所有写接口拒绝第三方站点发起的跨站请求（Sec-Fetch-Site，旧客户端回退 Origin/X-Forwarded-Host 比对）；公开响应递归剔除 password/pop/token 键；
日志逐条记录（不抽样）且不含请求头。
桌面图标即指向状态页；端口被占用时仅记日志，不影响推送。

安全边界：公开 API 与日志不含推送负载、密码、PoP、Token；
无 BlueZ/适配器时 USB 串口通道继续工作并显示中文错误。

## 与 systemd 方式的关系

二选一（串口互斥）。本包不依赖 `source_data_app/bridge/fnos_bridge.py`，两者可独立使用。
