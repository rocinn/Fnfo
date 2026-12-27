"""从正式固件 F 光之色带主题头文件同步头文件镜像、机械生成工作台同源场景 JS、解码同源字库，并做 ESP32-C3 交叉语法检查。

规范源：
  esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_tiga.h
同步镜像：
  firmware/robot_card/ui_tiga.h
  tiga_preview/firmware/ui_tiga.h
输出：
  tiga_preview/screen-tiga-scenes.js（由 C++ 头文件机械翻译，不手改）
  tiga_preview/tft-fonts-data.js（从 app/src/lib/u8g2Fonts.ts 解码，含 ASCII 32..126、° 与「内存」，共享字形与已验证预览字库逐一比对）
"""
from pathlib import Path
import base64
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
FW_DIR = REPO_ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware"

NS = "fnfo_tiga_ui"
CANONICAL = FW_DIR / "fnfo20" / "ui_tiga.h"
MIRRORS = [
    FW_DIR / "robot_card" / "ui_tiga.h",
    ROOT / "firmware" / "ui_tiga.h",
]
OUT_SCENES = ROOT / "screen-tiga-scenes.js"
RUNNER = "runTigaScene"
DRAW = "drawTigaData"

SKIP_FUNCS = {
    "fontPtr", "measureInk", "textL", "textR", "textC",
    "divI", "minI", "maxI", "textLFit", "measureW",
}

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


# ---------- U8g2 原始字库解码（与 app/src/lib/tftSim.ts 的 U8g2Font 逐行同算法） ----------
class U8g2FontDecoder:
    def __init__(self, b64: str):
        self.d = base64.b64decode(b64)
        d = self.d
        self.b0, self.b1 = d[2], d[3]
        self.bw, self.bh = d[4], d[5]
        self.bx, self.by, self.bd = d[6], d[7], d[8]
        self.max_h = d[10]
        self.offsets = {}
        p = 23
        while p + 2 <= len(d) and d[p + 1] != 0:
            self.offsets[d[p]] = p + 2
            p += d[p + 1]
        su = (d[21] << 8) | d[22]
        p = 23 + su
        lookup_len = (d[p] << 8) | d[p + 1]
        p += lookup_len
        while p + 3 <= len(d):
            e = (d[p] << 8) | d[p + 1]
            if e == 0:
                break
            self.offsets[e] = p + 3
            p += d[p + 2]

    def read_bits(self, abs_byte: int, st: list, cnt: int) -> int:
        pos = st[0]
        val = 0
        for i in range(cnt):
            byte = self.d[abs_byte + ((pos + i) >> 3)]
            val |= ((byte >> ((pos + i) & 7)) & 1) << i
        st[0] = pos + cnt
        return val

    def header(self, e: int):
        abs_byte = self.offsets.get(e)
        if abs_byte is None:
            return None
        st = [0]
        gw = self.read_bits(abs_byte, st, self.bw)
        gh = self.read_bits(abs_byte, st, self.bh)
        ox = self.read_bits(abs_byte, st, self.bx) - (1 << (self.bx - 1))
        oy = self.read_bits(abs_byte, st, self.by) - (1 << (self.by - 1))
        dx = self.read_bits(abs_byte, st, self.bd) - (1 << (self.bd - 1))
        return abs_byte, gw, gh, ox, oy, dx, st[0]

    def glyph(self, ch: str):
        hd = self.header(ord(ch))
        if hd is None:
            return None
        abs_byte, gw, gh, ox, oy, dx, bit_pos = hd
        if gw == 0 or gh == 0:
            return [gw, gh, ox, oy, dx, []]
        rows = [0] * gh
        st = [bit_pos]

        def run(cnt0, fg, state):
            cnt = cnt0
            while True:
                rem = gw - state["lx"]
                cur = cnt if cnt < rem else rem
                if fg:
                    for i in range(cur):
                        yy = state["ly"]
                        xx = state["lx"] + i
                        if 0 <= yy < gh and 0 <= xx < gw:
                            rows[yy] |= 1 << (gw - 1 - xx)
                cnt -= cur
                state["lx"] += cur
                if state["lx"] >= gw:
                    state["lx"] = 0
                    state["ly"] += 1
                if cnt == 0:
                    break

        state = {"lx": 0, "ly": 0}
        while state["ly"] < gh:
            a = self.read_bits(abs_byte, st, self.b0)
            b = self.read_bits(abs_byte, st, self.b1)
            while True:
                run(a, False, state)
                run(b, True, state)
                if self.read_bits(abs_byte, st, 1) == 0:
                    break
            if state["ly"] >= gh:
                break
        return [gw, gh, ox, oy, dx, rows]


def generate_fonts_js() -> None:
    fonts_ts = (REPO_ROOT / "app" / "src" / "lib" / "u8g2Fonts.ts").read_text(encoding="utf-8")
    entries = dict(re.findall(r'^\s*(\w+):\s*"([^"]+)"', fonts_ts, re.M))
    used_fonts = [
        "u8g2_font_5x8_tf", "u8g2_font_6x10_tf", "u8g2_font_6x13_tf",
        "u8g2_font_6x13B_tf", "u8g2_font_7x13B_tf", "u8g2_font_9x15B_tf",
        "u8g2_font_10x20_tf", "u8g2_font_wqy12_t_gb2312a", "u8g2_font_wqy14_t_gb2312a",
    ]
    # 覆盖 F 主题屏全部字符（ASCII + °）以及 A 原版示意屏（renderStockScreen）用到的「内存」
    chars = [chr(c) for c in range(32, 127)] + ["°", "内", "存"]
    out = {}
    for name in used_fonts:
        dec = U8g2FontDecoder(entries[name])
        glyphs = {}
        for ch in chars:
            g = dec.glyph(ch)
            if g is not None:
                glyphs[ch] = g
        out[name] = {"maxH": dec.max_h, "glyphs": glyphs}

    # 交叉自校验：与仓库中已随真机 0 差异验证过的 D / EVA 预览字库共享字符逐一比对
    ref_paths = [
        REPO_ROOT / "d_tv_preview" / "tft-fonts-data.js",
        REPO_ROOT / "eva_preview" / "tft-fonts-data.js",
    ]
    compared = 0
    for ref_path in ref_paths:
        if not ref_path.is_file():
            continue
        m = re.search(r"export const TFT_FONTS = (\{.*\});\s*$", ref_path.read_text(encoding="utf-8"), re.S)
        if not m:
            continue
        ref_all = json.loads(m.group(1))
        for name, payload in out.items():
            ref = ref_all.get(name)
            if not ref:
                continue
            if payload["maxH"] != ref["maxH"]:
                raise SystemExit(f"字库 maxH 与 {ref_path.parent.name} 参考不一致: {name}")
            for ch, g in payload["glyphs"].items():
                rg = ref["glyphs"].get(ch)
                if rg is not None:
                    compared += 1
                    if rg != g:
                        raise SystemExit(f"解码字形与 {ref_path.parent.name} 参考不一致: {name} U+{ord(ch):04X} {ch!r}")
    if compared < 100:
        raise SystemExit(f"共享字形交叉比对数量异常（{compared}），请确认参考字库存在")
    print(f"字库解码交叉核验：与 d_tv_preview / eva_preview 共 {compared} 个字形逐点阵一致")

    js = "// 由 tiga_preview/concept/generate_screen_assets.py 从 app/src/lib/u8g2Fonts.ts 解码生成，请勿手改。\n" \
         "// 与固件链接的 U8g2 2.36.19 原始点阵同源，含 ASCII 32..126、温度符号 ° 与 A 示意屏「内存」。\n" \
         "export const TFT_FONTS = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "tft-fonts-data.js").write_text(js, encoding="utf-8", newline="\n")
    print(f"已生成 tft-fonts-data.js（{len(out)} 套字库，{len(js.encode('utf-8'))} 字节）")


# ---------- C++ inline 函数机械翻译为 JS ----------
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
    body = re.sub(r"for\s*\(\s*(?:int|uint16_t|long)\s+", "for (let ", body)
    body = re.sub(r"\b(?:TvInk|int|uint16_t|int16_t|bool|long)\s+([A-Za-z_]\w*)\s*=", r"let \1 =", body)
    leftover = re.findall(r"\b(?:TvInk|int|uint16_t|int16_t|bool|long)\s+[A-Za-z_]\w*\s*[=;]", body)
    if leftover:
        raise AssertionError(f"未翻译的 C++ 声明: {leftover}")
    return body


def build_preamble(font_names_js: list[str], enum_items: list[tuple[str, int]]) -> str:
    const_lines = "\n".join(f"const {n} = {v};" for n, v in enum_items)
    font_arr = "[" + ", ".join(f'"{s}"' for s in font_names_js) + "]"
    return f"""// 自动生成（tiga_preview/concept/generate_screen_assets.py 从正式固件头文件机械翻译），请勿手改。
// 与固件共用同一份绘制源码；文本度量与 textL/R/C 公式同 fnfo20.ino / tftSim.ts。
import {{ TFT_FONTS }} from './tft-fonts-data.js';

export const FONT_NAMES = {font_arr};
{const_lines}

function fontPtr(id) {{
  return FONT_NAMES[id] || FONT_NAMES[1];
}}
function divI(a, b) {{
  return Math.trunc(a / b);
}}
function minI(a, b) {{
  return a < b ? a : b;
}}
function maxI(a, b) {{
  return a > b ? a : b;
}}
function measureInk(g, s) {{
  if (!s) return {{ left: 0, top: 0, w: 0, h: 0, right: -1 }};
  const [bx, by, bw, bh] = g.getTextBounds(s, 0, 35);
  if (bw === 0 || bh === 0) return {{ left: 0, top: 0, w: 0, h: 0, right: -1 }};
  return {{ left: bx, top: by - 35, w: bw, h: bh, right: bx + bw - 1 }};
}}
function textL(g, s, leftX, bandY, bandH, color, fontId) {{
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = leftX - b.left;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({{ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s }});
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
function textR(g, s, rightX, bandY, bandH, color, fontId) {{
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = rightX - b.right;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({{ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s }});
}}
function textC(g, s, x0, w, y0, h, color, fontId) {{
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left;
  if (x < x0) x = x0;
  g.setTextColor(color);
  const cy = y0 + Math.trunc((h - b.h) / 2) - b.top;
  g.setCursor(x, cy);
  g.print(s);
  g._textBoxes.push({{ left: x + b.left, top: cy + b.top, right: x + b.left + b.w - 1, bottom: cy + b.top + b.h - 1, text: s }});
}}
"""


def generate_scenes() -> None:
    raw = CANONICAL.read_text(encoding="utf-8")
    src = re.sub(r"//[^\n]*", "", raw)
    ns_start = src.index(f"namespace {NS}")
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

    footer = f"\n\nexport function {RUNNER}(g, pal, d) {{\n  return {DRAW}(g, pal, d);\n}}\n"
    text = build_preamble(font_names_js, enum_items) + "\n" + "\n\n".join(translated) + footer
    OUT_SCENES.write_text(text, encoding="utf-8", newline="\n")
    print(f"已生成 {OUT_SCENES.name}（{len(translated)} 个函数由 {CANONICAL.name} 机械生成）")


def find_riscv_gxx():
    candidates = sorted(Path.home().glob("AppData/Local/Arduino15/packages/esp32/tools/esp-rv32/*/bin/riscv32-esp-elf-g++.exe"))
    if not candidates:
        candidates = sorted((REPO_ROOT / "build" / "fw-env" / "data" / "packages" / "esp32" / "tools" / "esp-rv32").glob("*/bin/riscv32-esp-elf-g++.exe"))
    if not candidates:
        candidates = sorted(Path("/usr/bin").glob("riscv32-esp-elf-g++*")) or sorted(Path("/opt").glob("**/bin/riscv32-esp-elf-g++"))
    for c in candidates:
        if c.is_file():
            return c
    return None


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
#include "ui_eva01_reference.h"
#include "ui_d1_tv.h"
#include "ui_d2_tv.h"
#include "ui_tiga.h"
int run_check(Arduino_GFX* g) {
  fnfo_eva_ui::EvaPal pe = {0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0xFFFF, 0x2222};
  fnfo_eva_ui::EvaData de = {"23%", "41%", "192.168.1.6", "22:36", 23, 41, "my-nas"};
  fnfo_d1_ui::D1Pal p1 = {0x0001, 0x0002, 0x0003, 0x0004, 0xFFFF, 0x2222};
  fnfo_d1_ui::D1Data d1 = {"192.168.1.6", "22:36", "45°C", "3.2M", "480K", "23%", "41%", 23, 41, "my-nas"};
  fnfo_d2_ui::D2Pal p2 = {0x0001, 0x0002, 0x0003, 0x0004, 0x0005, 0xFFFF, 0x2222};
  fnfo_d2_ui::D2Data d2 = {"192.168.1.6", "22:36", "45°C", "23%", "41%", 23, 41, "my-nas"};
  fnfo_tiga_ui::TigaPal pt = {0x0001, 0x0002, 0x0003, 0x0004, 0xFFFF, 0x2222};
  fnfo_tiga_ui::TigaData dt = {"192.168.1.6", "22:36", "45°C", "3.2M", "480K", "23%", "41%", 23, 41, "my-nas"};
  for (int i = 0; i < 11; i++) {
    dt.cpu = i * 10; dt.mem = 100 - i * 10;
    fnfo_eva_ui::drawEvaData(g, pe, de);
    fnfo_d1_ui::drawD1Data(g, p1, d1);
    fnfo_d2_ui::drawD2Data(g, p2, d2);
    fnfo_tiga_ui::drawTigaData(g, pt, dt);
  }
  return pe.bg ^ p1.bg ^ p2.bg ^ pt.bg;
}
"""
    with tempfile.TemporaryDirectory(prefix="tiga_cpp_check_") as td:
        tdp = Path(td)
        (tdp / "Arduino_GFX_Library.h").write_text(mock_gfx, encoding="utf-8")
        (tdp / "U8g2lib.h").write_text(mock_u8g2, encoding="utf-8")
        (tdp / "check.cpp").write_text(main_cpp, encoding="utf-8")
        comp = find_riscv_gxx()
        if comp and comp.exists():
            cmd = [
                str(comp), "-std=gnu++17", "-Wall", "-Wextra", "-Werror", "-fsyntax-only",
                "-I" + str(tdp), "-I" + str(CANONICAL.parent), str(tdp / "check.cpp"),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                print(proc.stdout)
                print(proc.stderr)
                raise SystemExit("riscv32-esp-elf-g++ 语法检查失败")
            print("riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only（E/D1/D2/F 四份头文件同 TU）：PASS")
        else:
            print("提示：未找到 riscv32-esp-elf-g++，跳过交叉语法检查（全量 arduino-cli 编译仍会验证）")


def main() -> None:
    if not CANONICAL.is_file():
        raise SystemExit(f"缺少正式头文件规范源: {CANONICAL}")
    canonical_bytes = CANONICAL.read_bytes()
    for mirror in MIRRORS:
        mirror.parent.mkdir(parents=True, exist_ok=True)
        mirror.write_bytes(canonical_bytes)
    print("已同步 ui_tiga.h 镜像到 robot_card 与 tiga_preview/firmware")

    generate_fonts_js()
    generate_scenes()
    run_cpp_syntax_check()


if __name__ == "__main__":
    main()
