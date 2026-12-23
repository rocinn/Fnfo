// E 型号 · 紫绿撞色数据屏参考界面（160×80，单一参考布局：战术数据屏）
// 配合外壳“只要配色、不要初号机外形”：紫罗兰顶栏 + 白字 fnOS + 翠绿 CPU 分段条 + 暖橙内存分段条 + IP/时钟，
// 不出现 EVA/01 等初号机文字或图形符号。
// 作为后续固件界面布局改造的参考存档；本轮未写入正式固件、未在真机刷写。
//
// 目标平台：ESP32-C3 + Arduino_GFX (Arduino_Canvas 160×80) + U8g2 字库（与 fnfo20.ino 相同）
// 集成方式（概念参考）：在宿主固件包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含本头文件，
// 准备 EvaPal / EvaData 后调用 fnfo_eva_ui::drawEvaData(canvas, pal, data); 即可整帧绘制（调用方负责 flush）。
//
// 说明：几何原语与分段条均为纯整数运算并落到 fillRect 上，网页预览的场景代码由
// concept/generate_screen_assets.py 直接从本文件机械生成，保证网页与参考代码逐像素一致。

#ifndef FNFO_UI_EVA01_REFERENCE_H
#define FNFO_UI_EVA01_REFERENCE_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_eva_ui {

enum FontId {
  F_5X8 = 0,
  F_6X10,
  F_6X13,
  F_6X13B,
  F_7X13B,
  F_9X15B,
  F_10X20,
  F_WQY12,
  F_WQY14
};

struct EvaPal {
  uint16_t bg;      // 深紫黑底
  uint16_t panel;   // 底部深色信息条
  uint16_t purple;  // EVA 紫（顶栏与分隔强调）
  uint16_t lime;    // 荧光绿（CPU 与状态强调）
  uint16_t orange;  // 暖橙（内存与热段点缀）
  uint16_t text;    // 亮白数值文字
  uint16_t dim;     // 进度条暗槽
};

struct EvaData {
  const char* cpuText;
  const char* memText;
  const char* ipText;
  const char* clockText;
  int cpu;   // 0..100
  int mem;   // 0..100
};

struct EvaInk {
  int left;
  int top;
  int w;
  int h;
  int right;
};

inline const uint8_t* fontPtr(int id) {
  switch (id) {
    case F_5X8: return u8g2_font_5x8_tf;
    case F_6X10: return u8g2_font_6x10_tf;
    case F_6X13: return u8g2_font_6x13_tf;
    case F_6X13B: return u8g2_font_6x13B_tf;
    case F_7X13B: return u8g2_font_7x13B_tf;
    case F_9X15B: return u8g2_font_9x15B_tf;
    case F_10X20: return u8g2_font_10x20_tf;
    case F_WQY12: return u8g2_font_wqy12_t_gb2312a;
    case F_WQY14: return u8g2_font_wqy14_t_gb2312a;
    default: return u8g2_font_6x10_tf;
  }
}

// 与 fnfo20.ino 的 measureInk / printInk* 完全同公式
inline EvaInk measureInk(Arduino_GFX* g, const char* s) {
  EvaInk r = {0, 0, 0, 0, -1};
  if (s[0] == '\0') return r;
  int16_t bx = 0;
  int16_t by = 0;
  uint16_t bw = 0;
  uint16_t bh = 0;
  g->getTextBounds(s, 0, 35, &bx, &by, &bw, &bh);
  if (bw == 0 || bh == 0) return r;
  r.left = bx;
  r.top = by - 35;
  r.w = (int)bw;
  r.h = (int)bh;
  r.right = r.left + r.w - 1;
  return r;
}

inline int ipFontFor(Arduino_GFX* g, const char* s) {
  EvaInk b = measureInk(g, s);
  return b.w <= 64 ? F_6X13B : F_5X8;
}

inline void textL(Arduino_GFX* g, const char* s, int leftX, int bandY, int bandH, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  EvaInk b = measureInk(g, s);
  if (b.w <= 0) return;
  g->setTextColor(color);
  g->setCursor(leftX - b.left, bandY + (bandH - b.h) / 2 - b.top);
  g->print(s);
}

inline void textR(Arduino_GFX* g, const char* s, int rightX, int bandY, int bandH, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  EvaInk b = measureInk(g, s);
  if (b.w <= 0) return;
  g->setTextColor(color);
  g->setCursor(rightX - b.right, bandY + (bandH - b.h) / 2 - b.top);
  g->print(s);
}

inline void textC(Arduino_GFX* g, const char* s, int x0, int w, int y0, int h, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  EvaInk b = measureInk(g, s);
  if (b.w <= 0) return;
  int x = x0 + (w - b.w) / 2 - b.left;
  if (x < x0) x = x0;
  g->setTextColor(color);
  g->setCursor(x, y0 + (h - b.h) / 2 - b.top);
  g->print(s);
}

inline uint16_t col565(int r, int g, int b) {
  return (uint16_t)((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3));
}

inline int minI(int a, int b) { return a < b ? a : b; }
inline int maxI(int a, int b) { return a > b ? a : b; }
inline int divI(int a, int b) { return a / b; }

inline void box(Arduino_GFX* g, int x, int y, int w, int h, int c) {
  int x1 = minI(160, x + w);
  int y1 = minI(80, y + h);
  int bx = maxI(0, x);
  int by = maxI(0, y);
  if (x1 > bx && y1 > by) g->fillRect(bx, by, x1 - bx, y1 - by, (uint16_t)c);
}

// 唯一参考布局：战术数据屏（page 概念已移除，只此一页）
inline void drawEvaData(Arduino_GFX* g, EvaPal pal, EvaData d) {
  box(g, 0, 0, 160, 80, pal.bg);

  // 顶栏：紫罗兰底 + 左侧翠绿识别条 + 白字 fnOS / fnOS SYNC / 时钟
  box(g, 0, 0, 160, 15, pal.purple);
  box(g, 0, 0, 3, 15, pal.lime);
  textL(g, "fnOS", 6, 0, 15, pal.text, F_7X13B);
  textC(g, "SYS", 46, 68, 0, 15, pal.text, F_5X8);
  textR(g, d.clockText, 154, 0, 15, pal.text, F_6X13B);

  // 左列 CPU（荧光绿分段能量条，末两段超温区用橙色提醒）
  textL(g, "CPU", 5, 17, 11, pal.lime, F_6X10);
  textR(g, d.cpuText, 75, 27, 21, pal.text, F_10X20);
  int segsC = minI(12, maxI(0, divI(d.cpu * 12 + 50, 100)));
  for (int i = 0; i < 12; i++) {
    int c = i < segsC ? (i >= 10 ? pal.orange : pal.lime) : pal.dim;
    box(g, 5 + i * 6, 51, 5, 5, c);
  }

  // 中缝分隔
  box(g, 80, 18, 1, 40, pal.dim);

  // 右列 内存（暖橙分段条，与荧光绿形成初号机式撞色）
  textL(g, "内存", 84, 17, 11, pal.orange, F_WQY12);
  textR(g, d.memText, 154, 27, 21, pal.text, F_10X20);
  int segsM = minI(12, maxI(0, divI(d.mem * 12 + 50, 100)));
  for (int i = 0; i < 12; i++) {
    int c = i < segsM ? (i >= 10 ? pal.lime : pal.orange) : pal.dim;
    box(g, 84 + i * 6, 51, 5, 5, c);
  }

  // 底部状态条：IP（超宽自动降 5x8）+ 小方指示灯 + SYNC OK
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  int ipFont = ipFontFor(g, d.ipText);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFont);
  if (ipFont == F_6X13B) box(g, 78, 70, 4, 4, pal.orange);
  textR(g, "SYNC OK", 155, 65, 14, pal.lime, F_5X8);
}

} // namespace fnfo_eva_ui

#endif // FNFO_UI_EVA01_REFERENCE_H
