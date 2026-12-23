// E-01 初号机主题 · 160×80 TFT 界面参考实现（概念预研，非官方固件）
// 目标平台：ESP32-C3 + Arduino_GFX (Arduino_Canvas 160×80) + U8g2 字库（与 fnfo20.ino 相同）
//
// 集成方式（概念参考，未在真机刷写验证）：
//   1. 本文件需在包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含；
//   2. 调用前先用 canvas->setFont(...) 无关，内部会自行切字体；
//   3. 准备 EvaPal 与 EvaData（颜色为 RGB565），调用：
//        fnfo_eva_ui::drawEvaFrame(canvas, page, pal, d);
//      page: 0=战术数据，1=初号机面甲，2=使徒警报；
//      动画相位沿用固件 drawIdle 节奏：blink = ((t + 700) % 2400) < 160（闭眼 160ms），
//      beat = (t % 900) < 450（900ms 周期亮 450ms），两个相位错开 0.7s 与现有 animStateKey() 一致。
//
// 说明：几何原语（fillTri/disc/seg/box）由纯整数运算并落到水平/矩形 fillRect 上，网页预览的场景代码
// 由 concept/generate_screen_assets.py 直接从本文件机械生成，保证网页与参考固件逐像素一致。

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
  uint16_t bg;
  uint16_t panel;
  uint16_t purple;
  uint16_t lime;
  uint16_t orange;
  uint16_t red;
  uint16_t text;
  uint16_t dim;
};

struct EvaData {
  const char* cpuText;
  const char* memText;
  const char* ipText;
  const char* clockText;
  const char* timerText;
  int cpu;
  int mem;
  int remainSec;
  bool blink;
  bool berserk;
  bool beat;
};

struct EvaInk {
  int left;
  int top;
  int w;
  int h;
  int right;
};

// ---- 以下文本度量/打印辅助与 fnfo20.ino 的 measureInk/printInk* 同公式 ----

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

// ---- 纯整数几何原语（只调用 fillRect，跨 JS/C++ 逐像素确定） ----

inline uint16_t col565(int r, int g, int b) {
  return (uint16_t)((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3));
}

inline int minI(int a, int b) { return a < b ? a : b; }
inline int maxI(int a, int b) { return a > b ? a : b; }
inline int divI(int a, int b) { return a / b; }
inline int absI(int a) { return a < 0 ? -a : a; }
inline int mx(int x, int m) { return m ? 160 - x : x; }

inline void box(Arduino_GFX* g, int x, int y, int w, int h, int c) {
  int x1 = minI(160, x + w);
  int y1 = minI(80, y + h);
  int bx = maxI(0, x);
  int by = maxI(0, y);
  if (x1 > bx && y1 > by) g->fillRect(bx, by, x1 - bx, y1 - by, (uint16_t)c);
}

inline void fillTri(Arduino_GFX* g, int x0, int y0, int x1, int y1, int x2, int y2, int c) {
  int minX = maxI(0, minI(x0, minI(x1, x2)));
  int maxX = minI(159, maxI(x0, maxI(x1, x2)));
  int minY = maxI(0, minI(y0, minI(y1, y2)));
  int maxY = minI(79, maxI(y0, maxI(y1, y2)));
  for (int y = minY; y <= maxY; y++) {
    int runX = -1;
    for (int x = minX; x <= maxX + 1; x++) {
      bool inside = false;
      if (x <= maxX) {
        int w0 = (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0);
        int w1 = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1);
        int w2 = (x0 - x2) * (y - y2) - (y0 - y2) * (x - x2);
        inside = (w0 >= 0 && w1 >= 0 && w2 >= 0) || (w0 <= 0 && w1 <= 0 && w2 <= 0);
      }
      if (inside && runX < 0) runX = x;
      if (!inside && runX >= 0) {
        box(g, runX, y, x - runX, 1, c);
        runX = -1;
      }
    }
  }
}

inline int isqrt(int n) {
  if (n <= 0) return 0;
  int lo = 0;
  int hi = 256;
  while (lo < hi) {
    int mid = divI(lo + hi + 1, 2);
    if (mid * mid <= n) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

inline void disc(Arduino_GFX* g, int cx, int cy, int r, int c) {
  for (int dy = -r; dy <= r; dy++) {
    int s = isqrt(r * r - dy * dy);
    box(g, cx - s, cy + dy, 2 * s + 1, 1, c);
  }
}

// 方形笔头 Bresenham 线段（th 建议 1 或 3）
inline void seg(Arduino_GFX* g, int x0, int y0, int x1, int y1, int th, int c) {
  int dx = absI(x1 - x0);
  int dy = -absI(y1 - y0);
  int sx = x0 < x1 ? 1 : -1;
  int sy = y0 < y1 ? 1 : -1;
  int err = dx + dy;
  int half = divI(th, 2);
  while (true) {
    box(g, x0 - half, y0 - half, th, th, c);
    if (x0 == x1 && y0 == y1) break;
    int e2 = 2 * err;
    if (e2 >= dy) { err += dy; x0 += sx; }
    if (e2 <= dx) { err += dx; y0 += sy; }
  }
}

// 尖头六边形（AT 力场 / 战术蜂巢元素），纯整数顶点
inline void hexagon(Arduino_GFX* g, int cx, int cy, int rx, int ry, int c) {
  int hy = divI(ry, 2);
  int y0 = cy - ry;
  int y1 = cy - hy;
  int y2 = cy + hy;
  int y3 = cy + ry;
  fillTri(g, cx, cy, cx, y0, cx + rx, y1, c);
  fillTri(g, cx, cy, cx + rx, y1, cx + rx, y2, c);
  fillTri(g, cx, cy, cx + rx, y2, cx, y3, c);
  fillTri(g, cx, cy, cx, y3, cx - rx, y2, c);
  fillTri(g, cx, cy, cx - rx, y2, cx - rx, y1, c);
  fillTri(g, cx, cy, cx - rx, y1, cx, y0, c);
}

// ---- 页面 0：战术数据（fnOS CPU / 内存 / IP / 时钟，分段能量条） ----

inline void drawSync(Arduino_GFX* g, EvaPal pal, EvaData d) {
  box(g, 0, 0, 160, 80, pal.bg);
  box(g, 0, 0, 160, 15, pal.panel);
  box(g, 0, 0, 3, 15, d.berserk ? pal.red : pal.lime);
  textL(g, "EVA-01", 6, 0, 15, d.berserk ? pal.red : pal.lime, F_7X13B);
  textC(g, d.berserk ? "BERSERK" : "fnOS SYNC", 46, 70, 0, 15, pal.orange, F_5X8);
  textR(g, d.clockText, 154, 0, 15, pal.text, F_6X13B);

  textL(g, "CPU", 5, 17, 11, pal.lime, F_6X10);
  textR(g, d.cpuText, 75, 27, 21, pal.text, F_10X20);
  int segsC = minI(12, maxI(0, divI(d.cpu * 12 + 50, 100)));
  for (int i = 0; i < 12; i++) {
    int c = i < segsC ? (i >= 10 ? pal.orange : pal.lime) : pal.dim;
    box(g, 5 + i * 6, 51, 5, 5, c);
  }

  box(g, 80, 18, 1, 40, pal.dim);

  textL(g, "内存", 84, 17, 11, pal.orange, F_WQY12);
  textR(g, d.memText, 154, 27, 21, pal.text, F_10X20);
  int segsM = minI(12, maxI(0, divI(d.mem * 12 + 50, 100)));
  for (int i = 0; i < 12; i++) {
    int c = i < segsM ? (i >= 10 ? pal.red : pal.orange) : pal.dim;
    box(g, 84 + i * 6, 51, 5, 5, c);
  }

  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFontFor(g, d.ipText));
  textC(g, "A.T.", 76, 34, 65, 14, pal.purple, F_5X8);
  textR(g, d.berserk ? "B-09" : "SYNC OK", 155, 65, 14, d.berserk ? pal.red : pal.lime, F_5X8);
}

// ---- 页面 1：初号机面甲（独角 / 怒眉黄绿眼 / 四眼细节 / 绿面颊 / 橙进气口，2.4s 眨眼） ----

inline void drawFaceSide(Arduino_GFX* g, EvaPal pal, int m, bool blink, int eyeCol) {
  // 头盔左侧外甲扇形三角剖分（中心 O=(80,42) 位于对称轴上）
  fillTri(g, mx(80, m), 42, mx(80, m), 24, mx(65, m), 24, pal.purple);
  fillTri(g, mx(80, m), 42, mx(65, m), 24, mx(46, m), 32, pal.purple);
  fillTri(g, mx(80, m), 42, mx(46, m), 32, mx(38, m), 43, pal.purple);
  fillTri(g, mx(80, m), 42, mx(38, m), 43, mx(50, m), 57, pal.purple);
  fillTri(g, mx(80, m), 42, mx(50, m), 57, mx(80, m), 62, pal.purple);

  // 头盔装甲分件暗线
  seg(g, mx(46, m), 32, mx(63, m), 30, 1, pal.dim);
  seg(g, mx(50, m), 57, mx(72, m), 55, 1, pal.dim);

  // 深色面甲眼窝
  fillTri(g, mx(80, m), 33, mx(60, m), 32, mx(50, m), 37, pal.bg);
  fillTri(g, mx(80, m), 33, mx(50, m), 37, mx(54, m), 45, pal.bg);
  fillTri(g, mx(80, m), 33, mx(54, m), 45, mx(80, m), 45, pal.bg);

  if (blink) {
    seg(g, mx(55, m), 41, mx(70, m), 40, 3, eyeCol);
  } else {
    fillTri(g, mx(50, m), 37, mx(71, m), 38, mx(54, m), 44, eyeCol);
    fillTri(g, mx(71, m), 38, mx(68, m), 45, mx(54, m), 44, eyeCol);
    box(g, mx(63, m), 39, 2, 4, pal.bg);
    // 次级副眼光点（初号机四眼特征的点阵化提示）
    box(g, mx(57, m), 47, 2, 2, eyeCol);
  }

  // 绿色面颊护甲条
  seg(g, mx(43, m), 46, mx(51, m), 55, 3, pal.lime);

  // 下颌两侧橙色进气口
  fillTri(g, mx(33, m), 55, mx(44, m), 56, mx(38, m), 62, pal.orange);
}

inline void drawShoulderHint(Arduino_GFX* g, EvaPal pal, int m) {
  fillTri(g, mx(10, m), 62, mx(15, m), 21, mx(25, m), 23, pal.dim);
  fillTri(g, mx(13, m), 58, mx(17, m), 27, mx(21, m), 28, pal.lime);
}

inline void drawFace(Arduino_GFX* g, EvaPal pal, EvaData d) {
  box(g, 0, 0, 160, 80, pal.bg);
  for (int i = 0; i < 4; i++) {
    box(g, 0, 21 + i * 12, 160, 1, pal.panel);
  }

  box(g, 0, 0, 160, 15, pal.panel);
  box(g, 0, 0, 3, 15, d.berserk ? pal.red : pal.purple);
  textL(g, "初号机", 6, 0, 15, d.berserk ? pal.red : pal.lime, F_WQY12);
  textC(g, "TEST TYPE", 50, 62, 0, 15, pal.text, F_5X8);
  textR(g, d.berserk ? "B-09" : "STANDBY", 154, 0, 15, d.berserk ? pal.red : pal.orange, F_5X8);

  drawShoulderHint(g, pal, 0);
  drawShoulderHint(g, pal, 1);

  int eyeCol = d.berserk ? pal.red : pal.lime;
  drawFaceSide(g, pal, 0, d.blink, eyeCol);
  drawFaceSide(g, pal, 1, d.blink, eyeCol);

  // 中央独角（最后画，压住头冠中线，对称轴严格 x=80）
  fillTri(g, 73, 28, 80, 3, 80, 28, pal.purple);
  fillTri(g, 80, 28, 80, 3, 87, 28, pal.purple);
  seg(g, 80, 8, 77, 25, 1, pal.text);
  // 角根绿色领环
  fillTri(g, 72, 28, 80, 24, 80, 28, pal.lime);
  fillTri(g, 80, 28, 80, 24, 88, 28, pal.lime);

  // 底部信息条：左 IP，中 0.9s 呼吸灯，右连接状态
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  int ipFont = ipFontFor(g, d.ipText);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFont);
  if (ipFont == F_6X13B) disc(g, 80, 72, 2, d.beat ? (d.berserk ? pal.red : pal.lime) : pal.dim);
  textR(g, d.berserk ? "暴走" : "LINK OK", 155, 65, 14, d.berserk ? pal.red : pal.lime, d.berserk ? F_WQY12 : F_5X8);
}

// ---- 页面 2：使徒警报（A.T. FIELD 六边形力场 + 内部电源倒计时） ----

inline void drawAlert(Arduino_GFX* g, EvaPal pal, EvaData d) {
  box(g, 0, 0, 160, 80, pal.bg);
  // 顶部警示斜纹带
  box(g, 0, 0, 160, 6, pal.orange);
  for (int i = -1; i < 22; i++) {
    seg(g, i * 8, 5, i * 8 + 5, 0, 2, pal.panel);
  }

  // 警报横幅
  box(g, 0, 7, 160, 17, pal.panel);
  box(g, 0, 7, 42, 17, pal.red);
  textC(g, "警报", 0, 42, 7, 17, pal.text, F_WQY14);
  textL(g, "使徒警报", 48, 7, 17, pal.orange, F_WQY14);
  textR(g, "BLUE", 155, 7, 17, pal.lime, F_6X13B);

  // 左侧 A.T. FIELD 六边形力场环（900ms 相位脉动）
  int ringCol = d.beat ? pal.orange : pal.red;
  hexagon(g, 35, 44, 23, 20, ringCol);
  hexagon(g, 35, 44, 17, 15, pal.bg);
  hexagon(g, 35, 44, 10, 9, pal.orange);
  disc(g, 35, 44, 4, pal.lime);
  seg(g, 7, 44, 14, 44, 1, pal.lime);
  seg(g, 56, 44, 61, 44, 1, pal.lime);

  // 右侧内部电源大字倒计时
  textL(g, "内部电源", 66, 26, 13, pal.orange, F_WQY12);
  textR(g, "BAT", 154, 26, 13, pal.dim, F_5X8);
  textL(g, d.timerText, 65, 39, 22, d.berserk ? pal.red : pal.lime, F_10X20);

  // 电池余量柱（右侧 x=139..149）
  int batH = minI(18, maxI(0, divI(d.remainSec * 18, 300)));
  box(g, 139, 40, 11, 20, pal.dim);
  box(g, 140, 41, 9, 18, pal.bg);
  int fillH = minI(18, maxI(0, divI(d.remainSec * 18, 300)));
  box(g, 140, 59 - fillH, 9, fillH, batH <= 5 ? pal.red : pal.lime);
  box(g, 142, 38, 5, 2, pal.dim);

  // 底部 MAGI / 状态栏
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.red);
  textL(g, "MAGI 3/3", 5, 65, 14, pal.lime, F_6X13B);
  textC(g, "AT.F", 70, 32, 65, 14, pal.orange, F_5X8);
  textR(g, d.berserk ? "B-09" : "CODE 801", 155, 65, 14, d.berserk ? pal.red : pal.orange, F_5X8);
}

// ---- 统一入口：page 0/1/2；暴走态叠加红橙交替警戒边框 ----

inline void drawEvaFrame(Arduino_GFX* g, int page, EvaPal pal, EvaData d) {
  if (page == 1) drawFace(g, pal, d);
  else if (page == 2) drawAlert(g, pal, d);
  else drawSync(g, pal, d);

  if (d.berserk) {
    int bc = d.beat ? pal.red : pal.orange;
    box(g, 0, 0, 160, 2, bc);
    box(g, 0, 78, 160, 2, bc);
    box(g, 0, 0, 2, 80, bc);
    box(g, 158, 0, 2, 80, bc);
  }
}

} // namespace fnfo_eva_ui

#endif // FNFO_UI_EVA01_REFERENCE_H
