// R3 听松专属界面：「宣纸朱印」（160×80，uiType="r3"）
// 设计语汇：中式装裱小画芯——宣纸暖白底 + 1px 装裱细内框（顶边左段宋瓷天青镶色起笔）+
//   居中墨色大字 IP 作画芯 + 两行天青 12 段纤细尺格（左标签 / 右墨色百分比）+
//   左下题跋温度与网速 + 右下角一枚白文「山」纹朱砂方章（与外壳下巴右下方印位置内外呼应）。
// 文字全部为通用 OSD 数据文案，不印型号字样；朱印纹样为纯几何白文篆刻线条，不依赖字库。
// 状态：专属界面设计源码（已与官网 tftSim.ts 逐像素一致性比对验证）；接入 fnfo20 主分发时按需 include。

#ifndef FNFO_UI_R3_TINGSONG_H
#define FNFO_UI_R3_TINGSONG_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_r3_ui {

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

struct R3Pal {
  uint16_t paper;   // 宣纸白底（同时作为印章阴文透纸色）
  uint16_t ink;     // 墨色：设备名、IP、百分比
  uint16_t azure;   // 宋瓷天青：细格点亮段与内框起笔色
  uint16_t seal;    // 朱砂：方章印泥色
  uint16_t muted;   // 灰墨：时钟、标签、温度与网速
  uint16_t track;   // 未点亮细格
  uint16_t line;    // 装裱内框细线色
};

struct R3Data {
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
  if (measureW(g, s, F_10X20) <= 134) return F_10X20;
  if (measureW(g, s, F_6X13B) <= 132) return F_6X13B;
  return F_5X8;
}

// 12 段宋瓷天青纤细尺格：x=33 + i*7，每段 5×4，留白通透
inline void azureScaleRow(Arduino_GFX* g, int barY, int pct, uint16_t onColor, uint16_t trackColor) {
  int p = minI(100, maxI(0, pct));
  int segs = p > 0 ? minI(12, maxI(1, divI(p * 12 + 50, 100))) : 0;
  for (int i = 0; i < 12; i++) {
    box(g, 33 + i * 7, barY, 5, 4, i < segs ? onColor : trackColor);
  }
}

// 12×12 白文「山」纹小方章：朱砂圆角印面 + 独立三峰一底白文（2px 净红缝，小尺寸清晰不糊）
inline void sealStamp(Arduino_GFX* g, int x, int y, uint16_t redColor, uint16_t paperColor) {
  rbox(g, x, y, 12, 12, redColor);
  box(g, x + 2, y + 4, 1, 5, paperColor);
  box(g, x + 5, y + 2, 2, 7, paperColor);
  box(g, x + 9, y + 4, 1, 5, paperColor);
  box(g, x + 2, y + 8, 8, 1, paperColor);
}

inline void drawR3Data(Arduino_GFX* g, R3Pal pal, R3Data d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.paper);

  // 装裱 1px 细内框（直角框线），顶边左段天青镶色起笔
  box(g, 2, 2, 156, 1, pal.line);
  box(g, 2, 77, 156, 1, pal.line);
  box(g, 2, 3, 1, 74, pal.line);
  box(g, 157, 3, 1, 74, pal.line);
  box(g, 3, 2, 64, 1, pal.azure);

  // 题跋行：左设备名 / 右时钟
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (149 - clockW + 1) : 150;
  int maxNameW = clockLeft - 11 - 6;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText, maxNameW, 11, 4, 11, pal.ink, F_7X13B);
  textR(g, d.clockText, 149, 4, 11, pal.muted, F_6X13B);

  // 画芯大 IP（居中墨色大字，上下留白）
  int ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 8, 144, 16, 18, pal.ink, ipFont);

  // 两行天青 12 段细格尺（细格与天青百分比同色系，浓墨留给画芯 IP）
  textL(g, "CPU", 11, 36, 11, pal.muted, F_6X10);
  azureScaleRow(g, 40, d.cpu, pal.azure, pal.track);
  textR(g, d.cpuText, 149, 36, 11, pal.azure, F_6X13B);

  textL(g, "MEM", 11, 49, 11, pal.muted, F_6X10);
  azureScaleRow(g, 53, d.mem, pal.azure, pal.track);
  textR(g, d.memText, 149, 49, 11, pal.azure, F_6X13B);

  // 左下题跋温度与网速（右端止于 x=126，给右下印章留出 12px 白边）
  textL(g, d.tempText, 11, 63, 11, pal.muted, F_6X10);
  int rb = measureW(g, d.rxText, F_5X8);
  int tb = measureW(g, d.txText, F_5X8);
  int netX = 126 - rb - tb - 19;
  int upX = netX + 8 + rb + 4;
  tinyArrow(g, netX, 64, true, pal.muted);
  textL(g, d.rxText, netX + 8, 63, 11, pal.muted, F_5X8);
  tinyArrow(g, upX, 64, false, pal.muted);
  textL(g, d.txText, upX + 8, 63, 11, pal.muted, F_5X8);

  // 右下角落款朱印
  sealStamp(g, 138, 62, pal.seal, pal.paper);

  g->setTextWrap(true);
}

} // namespace fnfo_r3_ui

#endif // FNFO_UI_R3_TINGSONG_H
