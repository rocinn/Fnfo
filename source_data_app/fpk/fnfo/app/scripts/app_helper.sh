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
update_conf() {
    local serial="" ui_type="" theme=""
    if [ -f "${TRIM_PKGETC}/bridge.conf" ]; then
        . "${TRIM_PKGETC}/bridge.conf"
        theme="${THEME:-}"
    fi
    if [ -n "${wizard_serial_custom:-}" ]; then
        serial="${wizard_serial_custom}"
    elif [ -n "${wizard_serial_dev:-}" ]; then
        serial="${wizard_serial_dev}"
    fi
    [ -n "${wizard_ui_type:-}" ] && ui_type="${wizard_ui_type}"

    # 向导变量缺失时沿用现有配置（bridge.conf 为本应用自管文件，直接 source 回退）
    if [ -z "${serial}" ] || [ -z "${ui_type}" ]; then
        if [ -f "${TRIM_PKGETC}/bridge.conf" ]; then
            . "${TRIM_PKGETC}/bridge.conf"
        fi
        [ -z "${serial}" ]  && serial="${SERIAL_DEV:-/dev/ttyACM0}"
        [ -z "${ui_type}" ] && ui_type="${UI_TYPE:-default}"
    fi
    [ -z "${theme}" ] && theme="auto"

    mkdir -p "${TRIM_PKGETC}"
    printf 'SERIAL_DEV=%s\nUI_TYPE=%s\nTHEME=%s\n' "${serial}" "${ui_type}" "${theme}" \
        > "${TRIM_PKGETC}/bridge.conf.tmp" \
        && mv -f "${TRIM_PKGETC}/bridge.conf.tmp" "${TRIM_PKGETC}/bridge.conf"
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
        _migrate_log "已迁移旧版配置：$(tr '\n' ' ' < "${TRIM_PKGETC}/bridge.conf")"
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
