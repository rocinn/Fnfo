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
