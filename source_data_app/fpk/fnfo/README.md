# fnfo（fnOS fpk 应用包源码）

把仓库根目录 `fnos_bridge.py` 的功能包装成 fnOS 应用中心的 Native 应用：
图形化选择串口、点启动即常驻、断连自动重连。数据协议与 ESP32 固件完全兼容，无需改动。

> 应用曾用名 `esp32-oled-bridge`：安装 fnfo 时会自动停止并卸载旧版、迁移
> 串口/界面/主题配置（`cmd/install_callback` → `migrate_legacy_app`），无需手动处理。

应用启动后，**fnOS 桌面会出现「Fnfo」图标**，点击在 fnOS 桌面窗口内打开
bridge 内置的状态页（8964 端口，内容铺满窗口宽度）：串口设备与打开状态、推送统计
（累计行数/最近发送时间）、运行日志（最近 60 条，最新在最上，含周期性 TX 内容），
页脚显示版本号（cmd/main 启动时从 manifest 提取注入），2 秒自动刷新。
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
`../tools/fix_fpk_modes.py` 修正 tar 内权限（需要本机有 python）。

## CI 自动构建（Gitea Actions）

仓库带 `.gitea/workflows/build-fpk.yml`：**推送 `fpk-*` 标签**（如
`git tag fpk-v1.1.7 && git push origin fpk-v1.1.7`）才触发构建，产出 fpk
并创建 Release 挂为附件（NAS 上直接下载、应用中心手动安装）；平时 push 分支
不构建，Actions 页面也可手动触发（仅产 Artifacts，不发 Release）。前提是
Gitea 开启 Actions 并注册了 act_runner（runner 以 Docker 容器方式运行即可）。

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
                         /dev/ttyACM0 + 经典布局；安装后到状态页「设备设置」卡片修改）
wizard/config            应用设置表单：仅提示设置已迁移到状态页（串口/界面
                         的日常修改在状态页「设备设置」卡片中完成）
cmd/main                 生命周期管理 start/stop/status（pidfile + pgrep 兜底）
cmd/install_init         安装前准备（无操作，fnpack 要求文件存在）
cmd/install_callback     安装完成：落盘向导选择的串口，记录检测到的串口设备
cmd/upgrade_*            升级前/后（保留 etc/var 数据，记日志）
cmd/uninstall_*          卸载前/后（无操作，var 按系统默认保留）
cmd/config_init          打开设置前：无操作（设置已迁移到状态页，保留占位以满足
                         fnpack 对 9 个生命周期脚本的要求）
cmd/config_callback      保存设置：更新配置并自动重启 bridge
app/bridge.py            桥接守护进程（纯标准库 termios 串口，无需 pyserial），
                         内嵌状态页 HTTP 服务（8964，标准库 http.server）；
                         UI_TYPE 环境变量决定推送 JSON 里 uiType 字段（数据显示界面），
                         状态页页脚显示当前值
app/scripts/app_helper.sh  cmd/* 共用：python 查找 / 配置落盘 / 串口探测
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

状态页「设备设置」（或安装默认/已有配置）→ `etc/bridge.conf`（SERIAL_DEV=... / UI_TYPE=...）→ `cmd/main start`
以 root 拉起 `app/bridge.py`（stderr/stdout 重定向到 `var/bridge.log`）→
每秒一行 JSON 写串口 → ESP32 OLED 刷新。串口拔掉自动重连，进程永不退出。
串口设备与数据界面（uiType）在状态页「设备设置」卡片直接修改
（POST /api/serial_dev、/api/ui_type，均回写 bridge.conf 并即时生效，重启后保留）。
串口下拉实时列出当前检测到的设备（by-id 符号链接与 tty 同设备时自动去重，
不再出现一长串 by-id 条目），下拉右侧「刷新」按钮可立即重新检测（例如刚插入的设备）。

bridge 同时在 8964 端口提供状态页（`/` 页面 + `/api/status` JSON），
桌面图标即指向该页；端口被占用时仅记日志，不影响串口推送。

## 与 systemd 方式的关系

二选一（串口互斥）。本包不依赖仓库根目录的 `fnos_bridge.py`，两者可独立使用。
