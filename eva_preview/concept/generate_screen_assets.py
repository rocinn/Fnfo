"""从正式固件 ui_eva01_reference.h 同步头文件镜像、机械生成网页端同源场景 JS，并做 ESP32-C3 交叉语法检查。

规范源：esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_eva01_reference.h
同步镜像：robot_card/ui_eva01_reference.h、eva_preview/firmware/ui_eva01_reference.h
输出：eva_preview/screen-scenes.js
中间检查文件写在系统临时目录，不留在交付目录中。
"""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
CANONICAL_HEADER = (
    REPO_ROOT / "esp32_screen" / "esp32c3_mini_0.96tft"
    / "firmware" / "fnfo20" / "ui_eva01_reference.h"
)
HEADER = ROOT / "firmware" / "ui_eva01_reference.h"
HEADER_MIRRORS = [
    HEADER,
    REPO_ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "robot_card" / "ui_eva01_reference.h",
]
OUT_JS = ROOT / "screen-scenes.js"

SKIP_FUNCS = {"fontPtr", "measureInk", "ipFontFor", "textL", "textR", "textC", "divI", "textLFit", "measureW"}

FONT_KEY_MAP = {
    "F_5X8": "u8g2_font_5x8_tf",
    "F_6X10": "u8g2_font_6x10_tf",
    "F_6X13": "u8g2_font_6x13_tf",
    "F_6X13B": "u8g2_font_6x13B_tf",
    "F_7X13B": "u8g2_font_7x13B_tf",
    "F_9X15B": "u8g2_font_9x15B_tf",
    "F_10X20": "u8g2_font_10x20_tf",
    "F_WQY12": "u8g2_font_wqy12_t_gb2312a",
    "F_WQY14": "u8g2_font_wqy14_t_gb2312a",
}


def find_matching_brace(src: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("花括号未闭合")


def param_names(params: str) -> list[str]:
    out = []
    for p in params.split(","):
        p = p.strip()
        if not p:
            continue
        clean = re.sub(r"[*&]", " ", p)
        out.append(clean.split()[-1])
    return out


def translate_body(body: str) -> str:
    body = body.replace("g->", "g.")
    body = body.replace("(uint16_t)", "")
    body = re.sub(r"\b(?:int|uint16_t|int16_t|bool|long)\s+([A-Za-z_]\w*)\s*=", r"let \1 =", body)
    # 检查是否还有未处理的局部 C++ 声明
    leftover = re.findall(r"\b(?:int|uint16_t|int16_t|bool|long|EvaInk)\s+[A-Za-z_]\w*\s*[=;]", body)
    if leftover:
        raise AssertionError(f"未翻译的 C++ 声明: {leftover}")
    return body


def main() -> None:
    if not CANONICAL_HEADER.is_file():
        raise SystemExit(f"缺少正式 EVA 头文件规范源: {CANONICAL_HEADER}")
    canonical_bytes = CANONICAL_HEADER.read_bytes()
    for mirror in HEADER_MIRRORS:
        mirror.parent.mkdir(parents=True, exist_ok=True)
        mirror.write_bytes(canonical_bytes)
    print("已同步 EVA 头文件镜像到 eva_preview 与 robot_card")

    raw = HEADER.read_text(encoding="utf-8")
    src = re.sub(r"//[^\n]*", "", raw)
    ns_start = src.index("namespace fnfo_eva_ui")
    body_start = src.index("{", ns_start) + 1
    body_end = src.rindex("}")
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

    pat = re.compile(r"inline\s+([A-Za-z0-9_*\s]+?)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{")
    translated = []
    for m in pat.finditer(ns_body):
        name = m.group(2)
        if name in SKIP_FUNCS:
            continue
        open_idx = m.end() - 1
        close_idx = find_matching_brace(ns_body, open_idx)
        body = ns_body[open_idx + 1:close_idx]
        js_body = translate_body(body)
        names = ", ".join(param_names(m.group(3)))
        translated.append(f"function {name}({names}) {{{js_body}\n}}")

    preamble = f"""// 由 eva_preview/concept/generate_screen_assets.py 从 ui_eva01_reference.h 自动生成，请勿手改。
// 与固件参考头文件共用同一份绘制源码；此处只提供整数除法与文本度量/打印接口（与 ttfSim/tftSim 公式一致）。
const {", ".join(f"{n} = {v}" for n, v in enum_items)} = 0;
"""
    # 上面一行不能这样声明（会形成链式赋值常量表达式但风格混乱），逐个 const 生成：
    const_lines = "\n".join(f"const {n} = {v};" for n, v in enum_items)
    font_arr = "[" + ", ".join(f'"{s}"' for s in font_names_js) + "]"
    preamble = f"""// 由 eva_preview/concept/generate_screen_assets.py 从 ui_eva01_reference.h 自动生成，请勿手改。
// 与固件参考头文件共用同一份绘制源码；文本度量与 printInk* 公式同 fnfo20.ino / tftSim.ts。
import {{ TFT_FONTS }} from './tft-fonts-data.js';

export const FONT_NAMES = {font_arr};
{const_lines}

function divI(a, b) {{
  return Math.trunc(a / b);
}}

function measureInk(g, s) {{
  if (!s) return {{ left: 0, top: 0, w: 0, h: 0, right: -1 }};
  const [bx, by, bw, bh] = g.getTextBounds(s, 0, 35);
  if (bw === 0 || bh === 0) return {{ left: 0, top: 0, w: 0, h: 0, right: -1 }};
  return {{ left: bx, top: by - 35, w: bw, h: bh, right: bx + bw - 1 }};
}}

export function ipFontFor(g, s) {{
  g.setTextWrap(false);
  g.setFontById(F_9X15B);
  let w = measureInk(g, s).w;
  if (w <= 138) {{ g.setTextWrap(true); return F_9X15B; }}
  g.setFontById(F_6X13B);
  w = measureInk(g, s).w;
  g.setTextWrap(true);
  if (w <= 146) return F_6X13B;
  return F_5X8;
}}

function measureW(g, s, fontId) {{
  g.setFontById(fontId);
  return measureInk(g, s).w;
}}
function textLFit(g, s, maxW, leftX, bandY, bandH, color, fontId) {{
  if (!s || maxW <= 0) return;
  g.setFontById(fontId);
  let chars = Array.from(String(s)).slice(0, 63);
  while (chars.length > 0 && measureInk(g, chars.join('')).w > maxW) chars.pop();
  if (chars.length) textL(g, chars.join(''), leftX, bandY, bandH, color, fontId);
}}

export function textL(g, s, leftX, bandY, bandH, color, fontId) {{
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = leftX - b.left;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({{ left: leftX, top: cy + b.top, right: leftX + b.w - 1, bottom: cy + b.top + b.h - 1, text: s }});
}}

export function textR(g, s, rightX, bandY, bandH, color, fontId) {{
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = rightX - b.right;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({{ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s }});
}}

export function textC(g, s, x0, w, y0, h, color, fontId) {{
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left;
  if (x < x0) x = x0;
  const cy = y0 + Math.trunc((h - b.h) / 2) - b.top;
  g.setTextColor(color);
  g.setCursor(x, cy);
  g.print(s);
  g._textBoxes.push({{ left: x + b.left, top: cy + b.top, right: x + b.left + b.w - 1, bottom: cy + b.top + b.h - 1, text: s }});
}}

"""

    footer = """

export function runEvaScene(g, pal, d) {
  return drawEvaData(g, pal, d);
}
"""
    OUT_JS.write_text(preamble + "\n\n".join(translated) + footer, encoding="utf-8", newline="\n")
    print(f"已生成 {OUT_JS.name}（{len(translated)} 个函数由 C++ 头文件生成）")

    run_cpp_syntax_check()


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
    font_decls = "\n".join(
        f"static const uint8_t {key}[] = {{0}};" for key in FONT_KEY_MAP.values()
    )
    mock_u8g2 = "#pragma once\n#include <stdint.h>\n" + font_decls + "\n"
    main_cpp = f"""
#include "ui_eva01_reference.h"
int run_check(Arduino_GFX* g) {{
  fnfo_eva_ui::EvaPal pal = {{0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0xFFFF, 0x2222}};
  fnfo_eva_ui::EvaData d = {{"23%", "41%", "192.168.1.6", "22:36", 23, 41, "my-nas"}};
  for (int i = 0; i < 4; i++) {{
    d.cpu = i * 33;
    d.mem = 100 - i * 20;
    fnfo_eva_ui::drawEvaData(g, pal, d);
  }}
  return pal.bg;
}}
"""
    with tempfile.TemporaryDirectory(prefix="eva_cpp_check_") as td:
        tdp = Path(td)
        (tdp / "Arduino_GFX_Library.h").write_text(mock_gfx, encoding="utf-8")
        (tdp / "U8g2lib.h").write_text(mock_u8g2, encoding="utf-8")
        (tdp / "check.cpp").write_text(main_cpp, encoding="utf-8")
        comp = Path(r"C:\Users\MX\AppData\Local\Arduino15\packages\esp32\tools\esp-rv32\2302-cn\bin\riscv32-esp-elf-g++.exe")
        if comp.exists():
            cmd = [
                str(comp), "-std=gnu++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only",
                "-I" + str(tdp), "-I" + str(HEADER.parent), str(tdp / "check.cpp"),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                print(proc.stdout)
                print(proc.stderr)
                raise SystemExit("riscv32-esp-elf-g++ 语法检查失败")
            print("riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only：PASS")
        else:
            print("未找到 riscv32-esp-elf-g++，跳过交叉编译检查")


if __name__ == "__main__":
    main()
