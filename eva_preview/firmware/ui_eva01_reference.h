// E 型号 · 紫绿撞色数据屏唯一参考布局（160×80，uiType="eva"，状态页界面 5）
// 配合外壳“只要配色、不要初号机外形”：紫罗兰顶栏 + 白字 fnOS + 翠绿 CPU 分段条 + 暖橙内存分段条 + IP/时钟，
// 屏幕文字不出现 EVA/01 等角色编号或名称。
//
// 本文件是 EVA 数据屏的唯一正式绘制源码：
//   - fnfo20（固件 ≥2.3.9）与 robot_card（纯串口固件）直接包含本头文件整帧绘制；
//   - eva_preview/concept/generate_screen_assets.py 将本文件同步到 robot_card 与 eva_preview 镜像，
//     并从本文件机械生成网页场景代码，保证网页与正式固件绘制源码一致；
//   - 网页与状态页 tftSim.ts 的同坐标实现由 source_data_app/fpk/tools/test_eva_sim.mjs 逐像素比对。
//
// 集成方式：在宿主固件包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含本头文件，
// 准备 EvaPal / EvaData 后调用 fnfo_eva_ui::drawEvaData(canvas, pal, data);（调用方负责 flush 与面板极性）。
// 几何原语与分段条均为纯整数运算并落到 fillRect 上。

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
  uint16_t purple;  // EVA 紫（顶栏与底部分隔线）
  uint16_t lime;    // 翠绿（CPU 与状态强调；本槽键名为兼容 EvaPal 保留 lime）
  uint16_t orange;  // 暖橙（内存与热段点缀）
  uint16_t text;    // 亮白数值文字
  uint16_t dim;     // 进度条暗槽与中缝
};

struct EvaData {
  const char* cpuText;
  const char* memText;
  const char* ipText;
  const char* clockText;
  int cpu;   // 0..100
  int mem;   // 0..100
  const char* nameText;   // 实时设备名（推送 name 字段），顶栏左侧替代写死的 fnOS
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

// IP 字号选择：必须用候选字体显式量宽（不能沿用上一处文字残留字体）。
// 首选 9x15B（墨迹高 11px、较原 6x13B 略收敛清晰；全部 IPv4 墨迹宽 ≤134px 均满足 ≤138px），
// 超宽非标准串依次降 6x13B（≤146px）、5x8；量宽期间关闭自动换行避免折行量宽失真。
inline int ipFontFor(Arduino_GFX* g, const char* s) {
  g->setTextWrap(false);
  g->setFont(u8g2_font_9x15B_tf);
  int w = measureInk(g, s).w;
  if (w <= 138) { g->setTextWrap(true); return F_9X15B; }
  g->setFont(u8g2_font_6x13B_tf);
  w = measureInk(g, s).w;
  g->setTextWrap(true);
  if (w <= 146) return F_6X13B;
  return F_5X8;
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

// 左对齐绘制并按最大墨迹宽 UTF-8 整字截断（设备名防超长撞时钟）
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

// 用指定字库量取字符串墨迹宽（不改变后续 textL/textR 各自设字库的绘制结果）
inline int measureW(Arduino_GFX* g, const char* s, int fontId) {
  g->setFont(fontPtr(fontId));
  return measureInk(g, s).w;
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

// 唯一参考布局：战术数据屏（单页，无 P1/P2 分页）
inline void drawEvaData(Arduino_GFX* g, EvaPal pal, EvaData d) {
  box(g, 0, 0, 160, 80, pal.bg);

  // 顶栏：紫罗兰底 + 左侧翠绿识别条 + 实时设备名（推送 name）/ 时钟
  box(g, 0, 0, 160, 15, pal.purple);
  box(g, 0, 0, 3, 15, pal.lime);
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (154 - clockW + 1) : 155;
  int maxNameW = clockLeft - 8 - 6;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText ? d.nameText : "--", maxNameW, 6, 0, 15, pal.text, F_7X13B);
  textR(g, d.clockText, 154, 0, 15, pal.text, F_6X13B);

  // 左列 CPU（标签大一号 F_7X13B；18 段更细颗粒 3×7、步距 4px，末两段高负载用暖橙提醒）
  textL(g, "CPU", 5, 16, 12, pal.lime, F_7X13B);
  textR(g, d.cpuText, 75, 28, 12, pal.text, F_10X20);
  int segsC = minI(18, maxI(0, divI(d.cpu * 18 + 50, 100)));
  for (int i = 0; i < 18; i++) {
    int c = i < segsC ? (i >= 16 ? pal.orange : pal.lime) : pal.dim;
    box(g, 5 + i * 4, 44, 3, 7, c);
  }

  // 中缝分隔（与加高后的颗粒条底边对齐到 y=50）
  box(g, 80, 16, 1, 35, pal.dim);

  // 右列 内存（标签大一号 F_WQY14；18 段更细颗粒 3×7、步距 4px，末两段高负载用翠绿提醒）
  textL(g, "内存", 84, 16, 12, pal.orange, F_WQY14);
  textR(g, d.memText, 154, 28, 12, pal.text, F_10X20);
  int segsM = minI(18, maxI(0, divI(d.mem * 18 + 50, 100)));
  for (int i = 0; i < 18; i++) {
    int c = i < segsM ? (i >= 16 ? pal.lime : pal.orange) : pal.dim;
    box(g, 84 + i * 4, 44, 3, 7, c);
  }

  // 底部状态条：分割线下移至 y=56，IP 9x15B（超宽降 6x13B / 5x8）同步下移至墨迹 y=64..74，无右侧小方块
  box(g, 0, 56, 160, 24, pal.panel);
  box(g, 0, 56, 160, 1, pal.purple);
  int ipFont = ipFontFor(g, d.ipText);
  textL(g, d.ipText, 6, 58, 23, pal.text, ipFont);
}

} // namespace fnfo_eva_ui

#endif // FNFO_UI_EVA01_REFERENCE_H
