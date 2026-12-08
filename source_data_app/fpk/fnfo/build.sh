#!/bin/bash
# 在本目录生成 fnfo-v<版本号>.fpk（版本号取自 manifest）。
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
chmod +x cmd/* app/bridge.py app/ble_worker.py app/scripts/app_helper.sh build.sh 2>/dev/null || true
# 清理全部 __pycache__（app/esp_prov 等子目录也会有），避免 .pyc 混入 FPK
find app -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null || true

# 打包前门（2.1）：离线 BLE 依赖必须就位；manifest 与固件版本号必须一致
# （版本号硬编码会漏改——升版本只改 manifest 与固件 FNFO_FW_VERSION 两处，此处做一致性校验）
test -f app/vendor/requirements.lock
test -d app/vendor/bleak
test -d app/vendor/cryptography
test -f app/esp_prov/LICENSE
APPVER="$(sed -n 's/^version=//p' manifest | tr -d '[:space:]')"
echo "${APPVER}" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+$' \
  || { echo "manifest 版本号非法: '${APPVER}'（应为 x.y.z）" >&2; exit 1; }
grep -q "FNFO_FW_VERSION[[:space:]]*\"${APPVER}\"" ../../ESP32_display_fnfo20/ESP32_display_fnfo20.ino \
  || { echo "manifest version=${APPVER} 与固件 FNFO_FW_VERSION 不一致，两处需同步升级" >&2; exit 1; }

"${FNPACK}" build

# Windows 上 fnpack 会丢失可执行位（所有文件 666），修正 tar 内权限。
# 优先用 python 版；没有可用的 python（PATH 里可能是商店占位符）时用等价的 Node 版
PY=""
for c in python3 python; do
    if command -v "${c}" >/dev/null 2>&1 && "${c}" -c "import sys" >/dev/null 2>&1; then
        PY="${c}"
        break
    fi
done
NODE="$(command -v node || true)"
if [ -n "${PY}" ] && [ -f "../tools/fix_fpk_modes.py" ]; then
    "${PY}" "${HERE}/../tools/fix_fpk_modes.py" fnfo.fpk
elif [ -n "${NODE}" ] && [ -f "../tools/fix_fpk_modes.js" ]; then
    "${NODE}" "${HERE}/../tools/fix_fpk_modes.js" fnfo.fpk
else
    echo "警告: 未找到可用的 python / node，跳过可执行位修正（fnOS 上可能无法启动）"
fi

# 产物带版本号，方便区分与升级对照（fnpack 固定输出 <appname>.fpk，这里读取 manifest 后重命名）
APPVER="$(sed -n 's/^version=//p' manifest | tr -d '[:space:]')"
OUT="fnfo-v${APPVER}.fpk"
mv -f fnfo.fpk "${OUT}"

echo "完成：${HERE}/${OUT}"
echo "安装：appcenter-cli install-fpk ${OUT}   （或应用中心-设置-手动安装）"
