// F 型号 · 光之色带主题布局：赤红/蓝紫双平直光带计量条（160×80，uiType="tiga"，状态页/官网界面 8）
// 将原 19 段 V 形光带原样拉平为水平直条：段数（19）、块尺寸（4×3）、横坐标（x=78+4j，跨度 x=42..117）与
//   10 光阶点亮公式完全不变，仅把 y 拉成同一水平线；仍由中心向左右两侧对称展开点亮，屏幕内不画蓝点。
//   顶行实时设备名/时钟 + 细线 → 左标签/右百分比的 CPU/MEM 直条 + 中央 10x20 大 IP + 底部温度与上下行网速条（6 槽 DIY）。
// 屏幕文字全部为通用 OSD 文案，不出现 F / F-01 / Tiga 等型号或角色名称字样。
//
// 本文件是 F 光之色带数据屏的唯一正式绘制源码：
//   - fnfo20（固件 ≥2.3.15）与 robot_card（纯串口固件）直接包含本头文件整帧绘制；
//   - tiga_preview/concept/generate_screen_assets.py 将本文件同步到 robot_card 与 tiga_preview 镜像，
//     并从本文件机械生成网页场景代码（screen-tiga-scenes.js），保证工作台与正式固件绘制源码一致；
//   - 状态页与官网 tftSim.ts 的同坐标实现由 source_data_app/fpk/tools/test_tiga_sim.mjs 逐像素比对。
//
// 集成方式：在宿主固件包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含本头文件，
// 准备 TigaPal / TigaData 后调用 fnfo_tiga_ui::drawTigaData(canvas, pal, data);（调用方负责 flush 与面板极性）。
// 几何原语与分段光带均为纯整数运算并落到 fillRect 上；整数除法统一走 divI 便于同源翻译。

#ifndef FNFO_UI_TIGA_H
#define FNFO_UI_TIGA_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_tiga_ui {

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

struct TigaPal {
  uint16_t bg;      // 深空蓝黑背景
  uint16_t panel;   // 底部温度/网速信息条底色
  uint16_t red;     // 赤红：CPU 平直光带点亮段、CPU 标签
  uint16_t purple;  // 蓝紫：MEM 平直光条点亮段、MEM 标签
  uint16_t text;    // 银白文字：设备名、时钟、百分比、IP、温度、网速
  uint16_t track;   // 未点亮平直光条暗槽与分隔线
};

struct TigaData {
  const char* ipText;
  const char* clockText;
  const char* tempText;
  const char* rxText;
  const char* txText;
  const char* cpuText;
  const char* memText;
  int cpu;   // 0..100 四舍五入百分比
  int mem;   // 0..100 四舍五入百分比
  const char* nameText;   // 实时设备名（推送 name 字段），顶行左侧显示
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

// 与 fnfo20.ino 的 measureInk 完全同公式（(0,35) 探针）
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

// 用指定字库量取字符串墨迹宽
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

// 5×8 小箭头（与 dash/bars/d1 的箭头同几何）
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

// 大 IP 字号：10x20 宽 ≤148（覆盖含 255.255.255.255 的全部 IPv4）→ 6x13B 宽 ≤140 → 5x8
inline int heroIpFont(Arduino_GFX* g, const char* s) {
  g->setFont(fontPtr(F_10X20));
  if (measureInk(g, s).w <= 148) return F_10X20;
  g->setFont(fontPtr(F_6X13B));
  if (measureInk(g, s).w <= 140) return F_6X13B;
  return F_5X8;
}

// 单条 19 段平直光带计量条（原 V 光带直接拉平）：j=-9..9 共 19 段 4×3 块，x=78+4j（x=42..117），
// 所有块同一 y=barY（barY..barY+2，无 V 落差）；环号 r=|j|（0..9），r < segs 点亮（从中心向左右两侧对称展开）。
inline void flatMeter(Arduino_GFX* g, int barY, int segs, uint16_t onColor, uint16_t offColor) {
  for (int j = -9; j <= 9; j++) {
    int r = j < 0 ? -j : j;
    uint16_t c = r < segs ? onColor : offColor;
    box(g, 78 + j * 4, barY, 4, 3, c);
  }
}

// 单页参考布局（无 P1/P2 分页）
inline void drawTigaData(Arduino_GFX* g, TigaPal pal, TigaData d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  // 顶行：左实时设备名（推送 name，x=8）/ 右时钟（右缘 x=152），下接统一 track 细分割线
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (152 - clockW + 1) : 153;
  int maxNameW = clockLeft - 8 - 8;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText, maxNameW, 8, 0, 13, pal.text, F_7X13B);
  textR(g, d.clockText, 152, 0, 13, pal.text, F_6X13B);
  box(g, 8, 13, 144, 1, pal.track);

  // CPU 赤红平直光带（原 V 拉平，19 段由中心向两侧展开）+ 左标签/右百分比（无蓝点）
  int cpu = minI(100, maxI(0, d.cpu));
  int mem = minI(100, maxI(0, d.mem));
  // 与初版完全相同的 10 级光阶四舍五入：非零负载至少点亮中心格，0% 全暗
  int segsC = cpu > 0 ? minI(10, maxI(1, divI(cpu * 10 + 50, 100))) : 0;
  int segsM = mem > 0 ? minI(10, maxI(1, divI(mem * 10 + 50, 100))) : 0;
  flatMeter(g, 21, segsC, pal.red, pal.track);
  textL(g, "CPU", 8, 17, 12, pal.red, F_7X13B);
  textR(g, d.cpuText, 152, 17, 12, pal.text, F_7X13B);

  // MEM 蓝紫平直光带（与 CPU 同几何同中心 x=79.5）+ 左标签/右百分比
  flatMeter(g, 38, segsM, pal.purple, pal.track);
  textL(g, "MEM", 8, 34, 12, pal.purple, F_7X13B);
  textR(g, d.memText, 152, 34, 12, pal.text, F_7X13B);

  // 中央大 IP（所有合法 IPv4 保留 10x20 大字）
  int ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 0, 160, 47, 15, pal.text, ipFont);

  // 底部信息条：左温度（°C / --），右上下行（箭头 + 速率，右端墨迹对齐 x=152）
  box(g, 0, 64, 160, 16, pal.panel);
  textL(g, d.tempText, 8, 64, 16, pal.text, F_6X10);
  g->setFont(fontPtr(F_5X8));
  TvInk rb = measureInk(g, d.rxText);
  TvInk tb = measureInk(g, d.txText);
  int netX = 152 - rb.w - tb.w - 19;
  int upX = netX + 8 + rb.w + 4;
  tinyArrow(g, netX, 68, true, pal.text);
  textL(g, d.rxText, netX + 8, 64, 16, pal.text, F_5X8);
  tinyArrow(g, upX, 68, false, pal.text);
  textL(g, d.txText, upX + 8, 64, 16, pal.text, F_5X8);

  g->setTextWrap(true);
}

} // namespace fnfo_tiga_ui

#endif // FNFO_UI_TIGA_H
