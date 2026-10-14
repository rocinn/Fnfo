#!/bin/bash
# 在本目录生成 esp32-oled-bridge.fpk。
# 可在 fnOS 上执行（自带 fnpack），也可在 Windows / macOS 装 fnpack 后执行：
# https://developer.fnnas.com/docs/cli/fnpack/ 下载对应平台二进制放入 PATH。
set -e
cd "$(dirname "$0")"
HERE="$(pwd)"

FNPACK="${FNPACK_BIN:-$(command -v fnpack 2>/dev/null || true)}"
if [ -z "${FNPACK}" ]; then
    # 回退：仓库根目录 .tools/ 下的 fnpack（Windows 为 fnpack.exe）
    for c in ../../.tools/fnpack ../../.tools/fnpack.exe; do
        if [ -f "${HERE}/${c}" ]; then
            FNPACK="${HERE}/${c}"
            break
        fi
    done
fi
if [ -z "${FNPACK}" ]; then
    echo "错误: 未找到 fnpack。fnOS 系统自带；其他平台请到 developer.fnnas.com 下载后放入 PATH 或 .tools/ 目录。"
    exit 1
fi

# Linux/macOS：打包前补齐可执行位（Windows 文件系统无执行位，交给后面的 fix 脚本处理）
chmod +x cmd/* app/bridge.py app/scripts/app_helper.sh build.sh 2>/dev/null || true
rm -rf app/__pycache__

"${FNPACK}" build

# Windows 上 fnpack 会丢失可执行位（所有文件 666），用 python 脚本修正 tar 内权限
PY="$(command -v python3 || command -v python)"
if [ -n "${PY}" ] && [ -f "../tools/fix_fpk_modes.py" ]; then
    "${PY}" "${HERE}/../tools/fix_fpk_modes.py" esp32-oled-bridge.fpk
else
    echo "警告: 未找到 python，跳过可执行位修正（建议安装 python 后重打包）"
fi

echo "完成：${HERE}/esp32-oled-bridge.fpk"
echo "安装：appcenter-cli install-fpk esp32-oled-bridge.fpk   （或应用中心-设置-手动安装）"
