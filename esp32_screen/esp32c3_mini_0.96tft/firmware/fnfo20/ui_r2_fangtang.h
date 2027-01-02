// R2 方糖专属界面：「硬糖暖白」（160×80，uiType="r2"）
// 设计语汇：复古米白纸底 + 橄榄绿顶栏（左嵌一颗朱红小圆点，呼应外壳下巴朱红圆点嵌件）+
//   10 格圆角硬糖分格条（深橄榄计量色，四舍五入点亮格数中第 9/10 格高负载区点亮朱红提示）+ 中央 10x20 大 IP +
//   底行温度/网速与右下角一枚圆角小方章落款。浅底复古博朗仪表，在浅壳中浑然一体。
// 文字全部为通用 OSD 数据文案，不印型号字样。
// 状态：专属界面设计源码（已与官网 tftSim.ts 逐像素一致性比对验证）；接入 fnfo20 主分发时按需 include。

#ifndef FNFO_UI_R2_FANGTANG_H
#define FNFO_UI_R2_FANGTANG_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_r2_ui {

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

struct R2Pal {
  uint16_t bg;      // 暖米白纸底（同时作为顶栏文字色，保证换底时顶栏字色协调）
  uint16_t head;    // 橄榄绿顶栏底色
  uint16_t dot;     // 朱红点缀：顶栏圆点、超载格、右下小方章
  uint16_t text;    // 深炭文字：标签、百分比、IP
  uint16_t meter;   // 计量格常规点亮色（深橄榄）
  uint16_t track;   // 未点亮格与细分割线色
  uint16_t muted;   // 次要文字：温度与网速
};

struct R2Data {
  const char* ipText;
  const char* clockText;
  const char* tempText;
  const char* rxText;
  const char* txText;
  const char* cpuText;
  const char* memText;
  int cpu;
  int mem;
  const char* nameText;
};

struct TvInk {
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

inline TvInk measureInk(Arduino_GFX* g, const char* s) {
  TvInk r = {0, 0, 0, 0, -1};
  if (!s || s[0] == '\0') return r;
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

inline void textL(Arduino_GFX* g, const char* s, int leftX, int bandY, int bandH, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  TvInk b = measureInk(g, s);
  if (b.w <= 0) return;
  g->setTextColor(color);
  g->setCursor(leftX - b.left, bandY + (bandH - b.h) / 2 - b.top);
  g->print(s);
}

inline void textLFit(Arduino_GFX* g, const char* s, int maxW, int leftX, int bandY, int bandH, uint16_t color, int fontId) {
  if (!s || s[0] == '\0' || maxW <= 0) return;
  char buf[64];
  int n = 0;
  while (s[n] != '\0' && n < 63) { buf[n] = s[n]; n++; }
  buf[n] = '\0';
  g->setFont(fontPtr(fontId));
  while (n > 0 && measureInk(g, buf).w > maxW) {
    int cut = n - 1;
    while (cut > 0 && (static_cast<uint8_t>(buf[cut]) & 0xC0) == 0x80) cut--;
    buf[cut] = '\0';
    n = cut;
  }
  if (buf[0] != '\0') textL(g, buf, leftX, bandY, bandH, color, fontId);
}

inline int measureW(Arduino_GFX* g, const char* s, int fontId) {
  g->setFont(fontPtr(fontId));
  return measureInk(g, s).w;
}

inline void textR(Arduino_GFX* g, const char* s, int rightX, int bandY, int bandH, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  TvInk b = measureInk(g, s);
  if (b.w <= 0) return;
  g->setTextColor(color);
  g->setCursor(rightX - b.right, bandY + (bandH - b.h) / 2 - b.top);
  g->print(s);
}

inline void textC(Arduino_GFX* g, const char* s, int x0, int w, int y0, int h, uint16_t color, int fontId) {
  g->setFont(fontPtr(fontId));
  TvInk b = measureInk(g, s);
  if (b.w <= 0) return;
  int x = x0 + (w - b.w) / 2 - b.left;
  if (x < x0) x = x0;
  g->setTextColor(color);
  g->setCursor(x, y0 + (h - b.h) / 2 - b.top);
  g->print(s);
}

inline int minI(int a, int b) { return a < b ? a : b; }
inline int maxI(int a, int b) { return a > b ? a : b; }
inline int divI(int a, int b) { return a / b; }

inline void box(Arduino_GFX* g, int x, int y, int w, int h, uint16_t c) {
  int x1 = minI(160, x + w);
  int y1 = minI(80, y + h);
  int bx = maxI(0, x);
  int by = maxI(0, y);
  if (x1 > bx && y1 > by) g->fillRect(bx, by, x1 - bx, y1 - by, c);
}

inline void rbox(Arduino_GFX* g, int x, int y, int w, int h, uint16_t c) {
  if (w < 3 || h < 3) {
    box(g, x, y, w, h, c);
    return;
  }
  box(g, x + 1, y, w - 2, h, c);
  box(g, x, y + 1, w, h - 2, c);
}

inline void dot4(Arduino_GFX* g, int x, int y, uint16_t c) {
  box(g, x + 1, y, 2, 4, c);
  box(g, x, y + 1, 4, 2, c);
}

inline void tinyArrow(Arduino_GFX* g, int x, int y, bool down, uint16_t c) {
  if (down) {
    box(g, x + 2, y, 1, 6, c);
    box(g, x, y + 5, 5, 1, c);
    box(g, x + 1, y + 6, 3, 1, c);
    box(g, x + 2, y + 7, 1, 1, c);
  } else {
    box(g, x + 2, y + 2, 1, 6, c);
    box(g, x, y + 2, 5, 1, c);
    box(g, x + 1, y + 1, 3, 1, c);
    box(g, x + 2, y, 1, 1, c);
  }
}

inline int heroIpFont(Arduino_GFX* g, const char* s) {
  if (measureW(g, s, F_10X20) <= 140) return F_10X20;
  if (measureW(g, s, F_6X13B) <= 136) return F_6X13B;
  return F_5X8;
}

// 10 格圆角硬糖分格条：x=35 + i*8，每格 6×7；第 9/10 格（i>=8，四舍五入后负载约 85% 以上区间）点亮朱红提示
inline void candyRow(Arduino_GFX* g, int barY, int pct, uint16_t meterColor, uint16_t overColor, uint16_t trackColor) {
  int p = minI(100, maxI(0, pct));
  int segs = p > 0 ? minI(10, maxI(1, divI(p * 10 + 50, 100))) : 0;
  for (int i = 0; i < 10; i++) {
    uint16_t cc = trackColor;
    if (i < segs) cc = i >= 8 ? overColor : meterColor;
    rbox(g, 35 + i * 8, barY, 6, 7, cc);
  }
}

inline void drawR2Data(Arduino_GFX* g, R2Pal pal, R2Data d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  // 橄榄绿顶栏 + 左嵌朱红圆点 + 设备名 / 右时钟
  box(g, 0, 0, 160, 16, pal.head);
  dot4(g, 7, 6, pal.dot);
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (152 - clockW + 1) : 153;
  int maxNameW = clockLeft - 15 - 6;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText, maxNameW, 15, 0, 16, pal.bg, F_7X13B);
  textR(g, d.clockText, 152, 0, 16, pal.bg, F_6X13B);

  // 两行硬糖分格仪表
  textL(g, "CPU", 8, 20, 14, pal.text, F_7X13B);
  candyRow(g, 23, d.cpu, pal.meter, pal.dot, pal.track);
  textR(g, d.cpuText, 152, 20, 14, pal.text, F_9X15B);
  box(g, 8, 36, 144, 1, pal.track);

  textL(g, "MEM", 8, 38, 14, pal.text, F_7X13B);
  candyRow(g, 41, d.mem, pal.meter, pal.dot, pal.track);
  textR(g, d.memText, 152, 38, 14, pal.text, F_9X15B);

  // 中央大 IP（复古纸底上的深色油墨大字）
  int ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 4, 152, 52, 17, pal.text, ipFont);

  // 底行：左温度（6x10 含 ° 字形），右侧网速（5x8），最右一枚朱红圆角小方章
  textL(g, d.tempText, 8, 70, 10, pal.muted, F_6X10);
  int rb = measureW(g, d.rxText, F_5X8);
  int tb = measureW(g, d.txText, F_5X8);
  int netX = 141 - rb - tb - 19;
  int upX = netX + 8 + rb + 4;
  tinyArrow(g, netX, 71, true, pal.muted);
  textL(g, d.rxText, netX + 8, 70, 10, pal.muted, F_5X8);
  tinyArrow(g, upX, 71, false, pal.muted);
  textL(g, d.txText, upX + 8, 70, 10, pal.muted, F_5X8);
  rbox(g, 146, 72, 6, 6, pal.dot);

  g->setTextWrap(true);
}

} // namespace fnfo_r2_ui

#endif // FNFO_UI_R2_FANGTANG_H
