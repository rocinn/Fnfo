// R1 山岚专属界面：「墨玉磁贴」（160×80，uiType="r1"，专属界面预览代号 A1 / 专属屏 R1）
// 设计语汇：呼应 R1 白框内嵌深黑大面板与圆润楔形——深墨底上叠两块圆角磁贴仪表（CPU 冰蓝胶囊条 /
//   MEM 薄荷胶囊条），中部留出黑玻璃呼吸区放 10x20 大 IP，底部圆角细条托住温度与上下行网速。
// 文字全部为通用 OSD 数据文案（CPU / MEM / 温度 / 网速 / 时钟 / 实时设备名 / IP），不印型号字样。
// 状态：专属界面设计源码（已与官网 tftSim.ts 逐像素一致性比对验证）；接入 fnfo20 主分发时按需 include。
//
// 本文件为 R1 专属屏规范绘制源码：纯整数运算并落到 fillRect 上，整数除法统一走 divI 便于同源机械翻译。

#ifndef FNFO_UI_R1_SHANLAN_H
#define FNFO_UI_R1_SHANLAN_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_r1_ui {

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

struct R1Pal {
  uint16_t bg;      // 深墨黑底
  uint16_t panel;   // 圆角磁贴与底栏衬底（深岩灰）
  uint16_t accent;  // 主强调色：CPU 胶囊填充与顶行方点（随外壳点缀色联动）
  uint16_t mint;    // 辅色：MEM 胶囊填充
  uint16_t text;    // 主文字：IP、百分比、设备名
  uint16_t muted;   // 次文字：标签、时钟、温度与网速
  uint16_t track;   // 胶囊暗槽轨道
};

struct R1Data {
  const char* ipText;
  const char* clockText;
  const char* tempText;
  const char* rxText;
  const char* txText;
  const char* cpuText;
  const char* memText;
  int cpu;   // 0..100 四舍五入百分比
  int mem;   // 0..100 四舍五入百分比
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

// 1px 切角圆角矩形：两块正交矩形并集（w<3 或 h<3 退化为普通矩形）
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
  if (measureW(g, s, F_10X20) <= 136) return F_10X20;
  if (measureW(g, s, F_6X13B) <= 134) return F_6X13B;
  return F_5X8;
}

// 磁贴内胶囊进度条：轨道 x=34 w=72 h=6，四舍五入填充（0% 全暗，>0 至少 2px 不断线）
inline void capsuleMeter(Arduino_GFX* g, int barY, int pct, uint16_t onColor, uint16_t trackColor) {
  int p = minI(100, maxI(0, pct));
  int fw = divI(p * 72 + 50, 100);
  if (p > 0 && fw < 2) fw = 2;
  if (fw > 72) fw = 72;
  rbox(g, 34, barY, 72, 6, trackColor);
  if (fw > 0) rbox(g, 34, barY, fw, 6, onColor);
}

inline void drawR1Data(Arduino_GFX* g, R1Pal pal, R1Data d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  // 顶行：左 accent 小方点 + 实时设备名，右时钟
  rbox(g, 7, 5, 4, 4, pal.accent);
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (153 - clockW + 1) : 154;
  int maxNameW = clockLeft - 13 - 6;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText, maxNameW, 13, 0, 14, pal.text, F_7X13B);
  textR(g, d.clockText, 153, 0, 14, pal.muted, F_6X13B);

  // 磁贴一 CPU（y=15..29）
  rbox(g, 6, 15, 148, 15, pal.panel);
  textL(g, "CPU", 11, 15, 15, pal.muted, F_6X10);
  capsuleMeter(g, 19, d.cpu, pal.accent, pal.track);
  textR(g, d.cpuText, 149, 15, 15, pal.text, F_9X15B);

  // 磁贴二 MEM（y=32..46）
  rbox(g, 6, 32, 148, 15, pal.panel);
  textL(g, "MEM", 11, 32, 15, pal.muted, F_6X10);
  capsuleMeter(g, 36, d.mem, pal.mint, pal.track);
  textR(g, d.memText, 149, 32, 15, pal.text, F_9X15B);

  // 画心区大 IP（y=48..68 呼吸留白居中）
  int ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 4, 152, 48, 20, pal.text, ipFont);

  // 底部圆角信息条：左温度，右上下行网速（5x8 速率字体仅含 ASCII）
  rbox(g, 4, 69, 152, 10, pal.panel);
  textL(g, d.tempText, 10, 69, 10, pal.muted, F_6X10);
  int rb = measureW(g, d.rxText, F_5X8);
  int tb = measureW(g, d.txText, F_5X8);
  int netX = 150 - rb - tb - 19;
  int upX = netX + 8 + rb + 4;
  tinyArrow(g, netX, 70, true, pal.muted);
  textL(g, d.rxText, netX + 8, 69, 10, pal.muted, F_5X8);
  tinyArrow(g, upX, 70, false, pal.muted);
  textL(g, d.txText, upX + 8, 69, 10, pal.muted, F_5X8);

  g->setTextWrap(true);
}

} // namespace fnfo_r1_ui

#endif // FNFO_UI_R1_SHANLAN_H
