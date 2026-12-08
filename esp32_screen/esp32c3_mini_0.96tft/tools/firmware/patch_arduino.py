#!/usr/bin/env python3
"""Apply the three tested Fnfo compatibility patches for esp32 3.0.7-cn / GFX 1.7.0.

The changes are idempotent and target only the CI/local Arduino installation, never
project source files. They mirror the patches used by the verified COM4 build.
"""

import argparse
from pathlib import Path


def replace_once(path, old, new, marker=None):
    text = path.read_text(encoding="utf-8")
    if (marker or new) in text:
        print(f"PATCH_OK {path} (already applied)")
        return
    if old not in text:
        raise RuntimeError(f"找不到预期源码，补丁未应用：{path}\nEXPECTED: {old}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"PATCH_OK {path}")


def patch_gfx(user_dir):
    gfx = user_dir / "libraries" / "GFX_Library_for_Arduino" / "src" / "databus"
    spi = gfx / "Arduino_ESP32SPI.cpp"
    replace_once(
        spi,
        '#include "Arduino_ESP32SPI.h"\n',
        '#include "Arduino_ESP32SPI.h"\n\n'
        '// Fnfo patch: IDF 5.1 uses the legacy periph_ctrl clock-gate API.\n'
        '#include "esp_private/periph_ctrl.h"\n',
        marker='#include "esp_private/periph_ctrl.h"',
    )
    replace_once(
        spi,
        '#elif defined(__PERIPH_CTRL_ALLOW_LEGACY_API) && ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(6, 0, 0)',
        '#elif ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(5, 3, 0) || '
        '(defined(__PERIPH_CTRL_ALLOW_LEGACY_API) && ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(6, 0, 0))',
    )
    replace_once(
        gfx / "Arduino_ESP32QSPI.cpp",
        '#if (!defined(ESP_ARDUINO_VERSION_MAJOR)) || (ESP_ARDUINO_VERSION_MAJOR < 3)\n'
        '    // skip this',
        '#if (!defined(ESP_ARDUINO_VERSION_MAJOR)) || (ESP_ARDUINO_VERSION_MAJOR < 3) || '
        '(ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(5, 2, 0))\n'
        '    // skip this (Fnfo patch: IDF 5.1 lacks ESP_INTR_CPU_AFFINITY_AUTO / isr_cpu_id)',
        marker='ESP_IDF_VERSION < ESP_IDF_VERSION_VAL(5, 2, 0)',
    )


def patch_esp_attr(data_dir):
    pattern = "packages/esp32/tools/esp32-arduino-libs/*/esp32c3/include/esp_common/include/esp_attr.h"
    paths = sorted(data_dir.glob(pattern))
    if not paths:
        raise RuntimeError(f"未找到 ESP32-C3 esp_attr.h：{data_dir / pattern}")
    macro = "#define FLAG_ATTR_IMPL(TYPE, INT_TYPE) \\\n"
    for path in paths:
        text = path.read_text(encoding="utf-8")
        start = text.find(macro)
        end = text.find("#define FLAG_ATTR_U32(TYPE)", start + len(macro))
        if start < 0 or end < 0:
            raise RuntimeError(f"esp_attr.h FLAG_ATTR_IMPL 结构不符合预期：{path}")
        block = text[start:end]
        if 'extern "C++" {' not in block:
            if macro not in block:
                raise RuntimeError(f"FLAG_ATTR_IMPL 宏不符合预期：{path}")
            block = block.replace(macro, macro + 'extern "C++" {\\\n', 1)
        # 原始宏最后一行没有续行符，且宏与下一个 define 之间有空行。
        # 闭合 } 必须紧跟最后一个运算符，并在前一行末尾补 \，否则预处理器
        # 会在空行处结束宏，留下未闭合的 extern "C++"。同时可修复此前的错误补丁。
        lines = block.splitlines()
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and lines[-1] == "}":
            lines.pop()
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines:
            raise RuntimeError(f"FLAG_ATTR_IMPL 宏内容为空：{path}")
        if not lines[-1].rstrip().endswith("\\"):
            lines[-1] = lines[-1].rstrip() + " \\"
        lines.append("}")
        block = "\n".join(lines) + "\n\n"
        text = text[:start] + block + text[end:]
        path.write_text(text, encoding="utf-8")
        print(f"PATCH_OK {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="Arduino data 目录（含 packages/esp32）")
    parser.add_argument("--user-dir", type=Path, required=True, help="Arduino user 目录（含 libraries）")
    args = parser.parse_args()
    patch_gfx(args.user_dir.resolve())
    patch_esp_attr(args.data_dir.resolve())


if __name__ == "__main__":
    main()
