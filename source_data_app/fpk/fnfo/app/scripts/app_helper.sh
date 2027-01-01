#!/bin/bash
# cmd/* 生命周期脚本共用工具：python 查找、向导配置落地、串口探测

# 找一个可用的 python3：优先 fnOS python312 运行时，其次 PATH / 系统 python3
find_python() {
    local c
    for c in /var/apps/python312/target/bin/python3 python3 /usr/bin/python3; do
        if command -v "${c}" >/dev/null 2>&1; then
            command -v "${c}"
            return 0
        fi
    done
    return 1
}

# 把向导选择写入 etc/bridge.conf；向导未给出的项回退到现有配置，首次安装写默认值
# THEME 不由向导设置：始终沿用现有值（状态页切换主题后回写在此），首次安装默认 auto
# 2.1 配置键 SERIAL_DEV/UI_TYPE/THEME/SERIAL_PUSH/BLE_PUSH/BLE_* 与 2.4.0 的 UI_COLORS 均保留：
#     重写时自动丢弃 2.0 遗留的 PUSH_TRANSPORT/WIFI_* 键（Wi-Fi 通道已移除）；
#     Wi-Fi 密码与 PoP 从来不是配置键（WIFI_PASSWORD / BLE_POP 不落盘）
update_conf() {
    local serial="" ui_type="" theme="" serial_push="" ble_push="" ble_adapter="" ble_addr=""
    local ui_colors="${UI_COLORS:-}"
    local backlight="${BACKLIGHT:-1}" backlight_level="${BACKLIGHT_LEVEL:-100}"
    if [ -f "${TRIM_PKGETC}/bridge.conf" ]; then
        . "${TRIM_PKGETC}/bridge.conf"
        serial="${SERIAL_DEV:-}"
        ui_type="${UI_TYPE:-}"
        theme="${THEME:-}"
        serial_push="${SERIAL_PUSH:-}"
        ble_push="${BLE_PUSH:-}"
        ble_adapter="${BLE_ADAPTER:-}"
        ble_addr="${BLE_DEVICE_ADDR:-}"
        ui_colors="${UI_COLORS:-}"
        backlight="${BACKLIGHT:-1}"
        backlight_level="${BACKLIGHT_LEVEL:-100}"
    fi
    if [ -n "${wizard_serial_custom:-}" ]; then
        serial="${wizard_serial_custom}"
    elif [ -n "${wizard_serial_dev:-}" ]; then
        serial="${wizard_serial_dev}"
    fi
    [ -n "${wizard_ui_type:-}" ] && ui_type="${wizard_ui_type}"

    umask 077
    : "${serial:=/dev/ttyACM0}"
    : "${ui_type:=default}"
    : "${theme:=auto}"
    # 通道开关（1/0）：非法/缺失值回默认（串口开、蓝牙关）
    [ "$serial_push" = 1 ] || [ "$serial_push" = 0 ] || serial_push=1
    [ "$ble_push" = 1 ] || [ "$ble_push" = 0 ] || ble_push=0
    : "${ble_adapter:=hci0}"
    [ "$backlight" = 1 ] || [ "$backlight" = 0 ] || backlight=1
    case "${backlight_level}" in
        ''|*[!0-9]*) backlight_level=100 ;;
        *) [ "${backlight_level}" -ge 0 ] && [ "${backlight_level}" -le 100 ] || backlight_level=100 ;;
    esac
    mkdir -p "${TRIM_PKGETC}"
    # %q 为 Bash 安全转义：含空格/美元符号/命令替换的值写入后，下次 source 仍还原为
    # 原字符串，不会被 shell 二次解释；umask 077 + tmp 原子替换保证权限 600 不放宽
    printf 'SERIAL_DEV=%q\nUI_TYPE=%q\nTHEME=%q\nSERIAL_PUSH=%q\nBLE_PUSH=%q\nBLE_ADAPTER=%q\nBLE_DEVICE_ADDR=%q\nUI_COLORS=%q\nBACKLIGHT=%q\nBACKLIGHT_LEVEL=%q\n' \
      "${serial}" "${ui_type}" "${theme}" \
      "${serial_push}" "${ble_push}" "${ble_adapter}" "${ble_addr}" "${ui_colors}" \
      "${backlight}" "${backlight_level}" \
      > "${TRIM_PKGETC}/bridge.conf.tmp" &&
      mv -f "${TRIM_PKGETC}/bridge.conf.tmp" "${TRIM_PKGETC}/bridge.conf"
}

# 只输出非敏感字段的配置日志摘要（不回显完整配置行，枚举外的值一律不进日志）
log_conf_safe() {
    local serial_push="1" ble_push="0" adapter="hci0"
    [ -f "${TRIM_PKGETC}/bridge.conf" ] && . "${TRIM_PKGETC}/bridge.conf"
    serial_push="${SERIAL_PUSH:-1}"; ble_push="${BLE_PUSH:-0}"; adapter="${BLE_ADAPTER:-hci0}"
    printf '配置摘要: serial_push=%s ble_push=%s ble_adapter=%s\n' \
      "$serial_push" "$ble_push" "$adapter"
}

# 列出当前系统上的串口设备（日志 / 动态下拉框用）
detect_serial_ports() {
    ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
    ls /dev/serial/by-id/* 2>/dev/null
    return 0
}

# 迁移日志（写入新版应用的 info.log）
_migrate_log() {
    mkdir -p "${TRIM_PKGVAR}"
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "${TRIM_PKGVAR}/info.log"
}

# 包装 appcenter-cli 调用：有 timeout 时加 120s 上限，防止回调里嵌套调用挂死安装流程
_cli() {
    if command -v timeout >/dev/null 2>&1; then
        timeout 120 appcenter-cli "$@"
    else
        appcenter-cli "$@"
    fi
}

# 旧版应用（appname=esp32-oled-bridge）自动迁移：检测到旧版安装时，
# 停旧应用 → 迁移 etc/bridge.conf（串口/界面/主题）→ 卸载旧应用，
# 避免新旧应用并存、重启后同时抢占串口。fnfo 自身升级时旧目录已不存在，自然跳过。
migrate_legacy_app() {
    local old_name="esp32-oled-bridge"
    local old_base="/var/apps/${old_name}"
    [ -d "${old_base}" ] || return 0
    # 本地源码目录直接安装等场景下名字未变时不迁移
    [ "${TRIM_APPNAME:-}" = "${old_name}" ] && return 0

    _migrate_log "检测到旧版 ${old_name}，开始自动迁移到 ${TRIM_APPNAME:-fnfo}"

    # 1) 停止旧应用：优先 appcenter-cli（会调旧应用的 cmd/main stop 优雅退出），
    #    再兜底杀掉仍在运行的旧 bridge 进程（串口被旧进程占着新版起不来）
    if command -v appcenter-cli >/dev/null 2>&1; then
        _cli stop "${old_name}" >> "${TRIM_PKGVAR}/info.log" 2>&1 || true
    fi
    local pid count=0
    while [ "${count}" -lt 10 ]; do
        pid="$(pgrep -f "${old_base}/.*/bridge.py" 2>/dev/null | head -n 1)"
        [ -n "${pid}" ] || break
        kill -TERM "${pid}" 2>/dev/null || true
        sleep 1
        count=$((count + 1))
    done
    for pid in $(pgrep -f "${old_base}/.*/bridge.py" 2>/dev/null); do
        kill -KILL "${pid}" 2>/dev/null || true
    done

    # 2) 迁移配置：新版尚无 bridge.conf 时复制旧版；向导/现有值仍由 update_conf 优先合并
    if [ ! -f "${TRIM_PKGETC}/bridge.conf" ] && [ -f "${old_base}/etc/bridge.conf" ]; then
        mkdir -p "${TRIM_PKGETC}"
        cp -f "${old_base}/etc/bridge.conf" "${TRIM_PKGETC}/bridge.conf"
        _migrate_log "已迁移旧版配置：$(log_conf_safe)"
    fi

    # 3) 卸载旧应用（文件 + 注册信息），失败时提示手动卸载，避免新旧应用同时运行
    if command -v appcenter-cli >/dev/null 2>&1; then
        if _cli uninstall "${old_name}" >> "${TRIM_PKGVAR}/info.log" 2>&1; then
            _migrate_log "旧版 ${old_name} 已自动卸载，迁移完成"
        else
            _migrate_log "警告: 旧版 ${old_name} 自动卸载失败，请到应用中心手动卸载，避免新旧应用同时运行抢占串口"
        fi
    else
        _migrate_log "警告: 未找到 appcenter-cli，旧版 ${old_name} 未能自动卸载，请手动卸载"
    fi
}

# 读取已安装应用的版本号（manifest 的 version 字段）。
# 纯 bash 实现：不依赖 awk/sed，兼容等号两侧空格与 CRLF 行尾；多路径兜底。
read_app_version() {
    local f line v=""
    for f in "$(dirname "${TRIM_APPDEST:-}")/manifest" \
             "/var/apps/${TRIM_APPNAME:-}/manifest"; do
        [ -f "$f" ] || continue
        while IFS= read -r line || [ -n "$line" ]; do
            case "$line" in
                version=*|version[[:space:]]*=*)
                    v="${line#*=}"
                    v="${v//[[:space:]]/}"
                    break
                    ;;
            esac
        done < "$f"
        [ -n "$v" ] && break
    done
    printf '%s' "$v"
}
