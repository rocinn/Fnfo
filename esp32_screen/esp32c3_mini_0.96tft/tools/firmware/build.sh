#!/usr/bin/env bash
# 从 bin-v<x.y.z> / x.y.z 构建带版本的 Fnfo ESP32-C3 固件；源码版本在临时副本中注入。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
REPO_ROOT="$(cd "${ROOT}/../.." && pwd)"
VERSION="${1:?用法：bash esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh bin-v1.0.0}"
VERSION="${VERSION#bin-v}"
VERSION="${VERSION#v}"
if [[ ! "${VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "版本必须为 x.y.z，例如 1.0.0 或 bin-v1.0.0" >&2
    exit 2
fi

ARDUINO_CLI="${ARDUINO_CLI:-arduino-cli}"
if [[ "${OS:-}" == "Windows_NT" ]]; then
    ARDUINO_DATA_DIR="${ARDUINO_DATA_DIR:-${HOME}/AppData/Local/Arduino15}"
    ARDUINO_USER_DIR="${ARDUINO_USER_DIR:-${HOME}/Documents/Arduino}"
else
    ARDUINO_DATA_DIR="${ARDUINO_DATA_DIR:-${HOME}/.arduino15}"
    ARDUINO_USER_DIR="${ARDUINO_USER_DIR:-${HOME}/Arduino}"
fi
if [[ -n "${PYTHON:-}" ]]; then
    PY="${PYTHON}"
elif command -v python3 >/dev/null 2>&1; then
    PY=python3
else
    PY=python
fi

CLI_ARGS=()
if [[ -n "${ARDUINO_CONFIG_FILE:-}" ]]; then
    CLI_ARGS=(--config-file "${ARDUINO_CONFIG_FILE}")
fi

"${PY}" "${ROOT}/tools/firmware/patch_arduino.py" \
    --data-dir "${ARDUINO_DATA_DIR}" --user-dir "${ARDUINO_USER_DIR}"

BUILD_DIR="${BUILD_DIR:-${REPO_ROOT}/build/bin-v${VERSION}}"
OUTPUT_DIR="${OUTPUT_DIR:-${REPO_ROOT}/dist/bin-v${VERSION}}"
SKETCH_DIR="${BUILD_DIR}/sketch/fnfo20"
COMPILE_DIR="${BUILD_DIR}/compile"
mkdir -p "${SKETCH_DIR}" "${COMPILE_DIR}" "${OUTPUT_DIR}"
cp "${ROOT}/firmware/fnfo20/fnfo20.ino" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_eva01_reference.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_d1_tv.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_d2_tv.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_tiga.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_r1_shanlan.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_r2_fangtang.h" "${SKETCH_DIR}/"
cp "${ROOT}/firmware/fnfo20/ui_r3_tingsong.h" "${SKETCH_DIR}/"

# 只改临时副本：标签版本同时体现在设备 /api/status 与文件名中，工作区源码不被 CI 修改。
sed -i -E "s/^#define FNFO_FW_VERSION[[:space:]]+\"[^\"]+\"/#define FNFO_FW_VERSION   \"${VERSION}\"/" \
    "${SKETCH_DIR}/fnfo20.ino"
grep -q "^#define FNFO_FW_VERSION   \"${VERSION}\"" "${SKETCH_DIR}/fnfo20.ino"

FQBN="esp32:esp32:esp32c3:CDCOnBoot=cdc,PartitionScheme=huge_app,FlashSize=4M,DebugLevel=none"
"${ARDUINO_CLI}" "${CLI_ARGS[@]}" compile --fqbn "${FQBN}" \
    --build-path "${COMPILE_DIR}" "${SKETCH_DIR}"

APP_BIN="${COMPILE_DIR}/fnfo20.ino.bin"
MERGED_BIN="${COMPILE_DIR}/fnfo20.ino.merged.bin"
test -s "${APP_BIN}"
test -s "${MERGED_BIN}"
cp "${APP_BIN}" "${OUTPUT_DIR}/fnfo-esp32c3-v${VERSION}.bin"
cp "${MERGED_BIN}" "${OUTPUT_DIR}/fnfo-esp32c3-v${VERSION}-merged.bin"
(
    cd "${OUTPUT_DIR}"
    sha256sum "fnfo-esp32c3-v${VERSION}.bin" "fnfo-esp32c3-v${VERSION}-merged.bin" \
        > "fnfo-esp32c3-v${VERSION}-SHA256SUMS.txt"
    ls -lh fnfo-esp32c3-v"${VERSION}"*.bin
)
echo "FIRMWARE_OK ${OUTPUT_DIR}"
