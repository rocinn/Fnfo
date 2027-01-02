"""从 R1 / R2 / R3 专属屏规范 C++ 头文件机械生成同源 JS 场景模块，并做 ESP32-C3 RISC-V 交叉语法检查。

规范源（唯一正式绘制源码，纯整数 box/divI 运算）：
  firmware/fnfo20/ui_r1_shanlan.h   (namespace fnfo_r1_ui, uiType="r1")
  firmware/fnfo20/ui_r2_fangtang.h  (namespace fnfo_r2_ui, uiType="r2")
  firmware/fnfo20/ui_r3_tingsong.h  (namespace fnfo_r3_ui, uiType="r3")

输出（不入库，供一致性测试与预览渲染使用）：
  working_files/ergo_screen_sim/screen-r1-scenes.mjs
  working_files/ergo_screen_sim/screen-r2-scenes.mjs
  working_files/ergo_screen_sim/screen-r3-scenes.mjs

用法（仓库根目录执行）：
  python ergo_preview/concept/generate_ergo_screen_assets.py
"""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tiga_preview" / "concept"))
from generate_screen_assets import (  # noqa: E402
    find_matching_brace,
    param_names,
    translate_body,
    build_preamble,
    find_riscv_gxx,
    FONT_KEY_MAP,
)

FW_DIR = REPO_ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20"
OUT_DIR = REPO_ROOT / "working_files" / "ergo_screen_sim"

TARGETS = [
    {
        "key": "r1",
        "file": "ui_r1_shanlan.h",
        "ns": "fnfo_r1_ui",
        "pal": "R1Pal",
        "data": "R1Data",
        "draw": "drawR1Data",
        "runner": "runR1Screen",
        "extra_skip": {"dot4"},
    },
    {
        "key": "r2",
        "file": "ui_r2_fangtang.h",
        "ns": "fnfo_r2_ui",
        "pal": "R2Pal",
        "data": "R2Data",
        "draw": "drawR2Data",
        "runner": "runR2Screen",
        "extra_skip": set(),
    },
    {
        "key": "r3",
        "file": "ui_r3_tingsong.h",
        "ns": "fnfo_r3_ui",
        "pal": "R3Pal",
        "data": "R3Data",
        "draw": "drawR3Data",
        "runner": "runR3Screen",
        "extra_skip": set(),
    },
]

BASE_SKIP = {
    "fontPtr", "measureInk", "textL", "textR", "textC",
    "divI", "minI", "maxI", "textLFit", "measureW",
}


def generate_one(t: dict) -> Path:
    header = FW_DIR / t["file"]
    raw = header.read_text(encoding="utf-8")
    src = re.sub(r"//[^\n]*", "", raw)
    ns_start = src.index(f"namespace {t['ns']}")
    body_start = src.index("{", ns_start) + 1
    body_end = find_matching_brace(src, body_start - 1)
    ns_body = src[body_start:body_end]

    enum_m = re.search(r"enum FontId\s*\{([^}]+)\}", ns_body)
    enum_items = []
    next_val = 0
    for item in enum_m.group(1).split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            name, val = item.split("=")
            name = name.strip()
            next_val = int(val.strip())
        else:
            name = item
        enum_items.append((name, next_val))
        next_val += 1
    font_names_js = [FONT_KEY_MAP[name] for name, _ in enum_items]

    skip = BASE_SKIP | t["extra_skip"]
    pat = re.compile(r"inline\s+([A-Za-z0-9_*\s]+?)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{")
    translated = []
    for m in pat.finditer(ns_body):
        name = m.group(2)
        if name in skip:
            continue
        open_idx = m.end() - 1
        close_idx = find_matching_brace(ns_body, open_idx)
        body = ns_body[open_idx + 1:close_idx]
        js_body = translate_body(body)
        names = ", ".join(param_names(m.group(3)))
        translated.append(f"function {name}({names}) {{{js_body}\n}}")

    preamble = build_preamble(font_names_js, enum_items)
    # 测试场景使用宿主传入的画布对象（tftSim 同源 TftCanvas），字体由 fontPtr 返回的字体名映射，无需 TFT_FONTS 静态导入
    preamble = preamble.replace("import { TFT_FONTS } from './tft-fonts-data.js';\n", "")
    preamble = preamble.replace(
        "// 自动生成（tiga_preview/concept/generate_screen_assets.py 从正式固件头文件机械翻译），请勿手改。",
        f"// 自动生成（ergo_preview/concept/generate_ergo_screen_assets.py 从 {t['file']} 机械翻译），请勿手改。",
    )
    footer = f"\n\nexport function {t['runner']}(g, pal, d) {{\n  return {t['draw']}(g, pal, d);\n}}\n"
    out = OUT_DIR / f"screen-{t['key']}-scenes.mjs"
    out.write_text(preamble + "\n" + "\n\n".join(translated) + footer, encoding="utf-8", newline="\n")
    return out


def run_cpp_syntax_check() -> None:
    mock_gfx = """#pragma once
#include <stdint.h>
class Arduino_GFX {
public:
  void fillRect(int, int, int, int, uint16_t) {}
  void setFont(const uint8_t*) {}
  void setTextColor(uint16_t) {}
  void setCursor(int, int) {}
  void setTextWrap(bool) {}
  void print(const char*) {}
  void getTextBounds(const char*, int, int, int16_t* bx, int16_t* by, uint16_t* bw, uint16_t* bh) {
    *bx = 0; *by = 0; *bw = 0; *bh = 0;
  }
};
"""
    font_decls = "\n".join(f"static const uint8_t {key}[] = {{0}};" for key in sorted(set(FONT_KEY_MAP.values())))
    mock_u8g2 = "#pragma once\n#include <stdint.h>\n" + font_decls + "\n"
    main_cpp = """
#include "ui_r1_shanlan.h"
#include "ui_r2_fangtang.h"
#include "ui_r3_tingsong.h"
int run_check(Arduino_GFX* g) {
  fnfo_r1_ui::R1Pal p1 = {0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0x2222, 0x3333};
  fnfo_r1_ui::R1Data d1 = {"192.168.1.6", "22:36", "45°C", "3.2M", "480K", "23%", "41%", 23, 41, "my-nas"};
  fnfo_r2_ui::R2Pal p2 = {0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0x2222, 0x3333};
  fnfo_r2_ui::R2Data d2 = {"192.168.1.6", "22:36", "45°C", "3.2M", "480K", "23%", "41%", 23, 41, "my-nas"};
  fnfo_r3_ui::R3Pal p3 = {0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0x2222, 0x3333};
  fnfo_r3_ui::R3Data d3 = {"192.168.1.6", "22:36", "45°C", "3.2M", "480K", "23%", "41%", 23, 41, "my-nas"};
  for (int i = 0; i < 11; i++) {
    d1.cpu = i * 10; d1.mem = 100 - i * 10;
    d2.cpu = i * 10; d2.mem = 100 - i * 10;
    d3.cpu = i * 10; d3.mem = 100 - i * 10;
    fnfo_r1_ui::drawR1Data(g, p1, d1);
    fnfo_r2_ui::drawR2Data(g, p2, d2);
    fnfo_r3_ui::drawR3Data(g, p3, d3);
  }
  return p1.bg ^ p2.bg ^ p3.paper;
}
"""
    with tempfile.TemporaryDirectory(prefix="ergo_cpp_check_") as td:
        tdp = Path(td)
        (tdp / "Arduino_GFX_Library.h").write_text(mock_gfx, encoding="utf-8")
        (tdp / "U8g2lib.h").write_text(mock_u8g2, encoding="utf-8")
        (tdp / "check.cpp").write_text(main_cpp, encoding="utf-8")
        comp = find_riscv_gxx()
        if comp and comp.exists():
            cmd = [
                str(comp), "-std=gnu++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only",
                "-I" + str(tdp), "-I" + str(FW_DIR), str(tdp / "check.cpp"),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                print(proc.stdout)
                print(proc.stderr)
                raise SystemExit("riscv32-esp-elf-g++ 语法检查失败")
            print("riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only（R1/R2/R3 三份头文件同 TU）：PASS")
        else:
            raise SystemExit("未找到 riscv32-esp-elf-g++，无法完成交叉语法检查")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for t in TARGETS:
        out = generate_one(t)
        print(f"已机械生成 {out.relative_to(REPO_ROOT)}")
    run_cpp_syntax_check()


if __name__ == "__main__":
    main()
