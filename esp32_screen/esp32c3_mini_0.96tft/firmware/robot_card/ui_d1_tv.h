// D1 型号 · 内嵌小电视主题布局：蓝青复古电视 OSD 屏（160×80，uiType="d1"，状态页/官网界面 6）
// 配合 D1 外壳“内嵌 V 天线 + 圆角电视饰圈，外廓不越界”（按用户评审去掉天线图标、IP 方点与温度小方块）：
//   1px 倒角内嵌细框 + 左 fnOS / 右时钟 + 纯净居中 10x20 大 IP
//   + 两行电视音量条式 CPU/MEM 仪表 + 底部温度与上下行网速信息条（6 槽 DIY 配色）。
// 屏幕文字全部为通用 OSD 文案，不出现 D1 型号字样。
//
// 本文件是 D1 小电视数据屏的唯一正式绘制源码：
//   - fnfo20（固件 ≥2.3.10）与 robot_card（纯串口固件）直接包含本头文件整帧绘制；
//   - d_tv_preview/concept/generate_screen_assets.py 将本文件同步到 robot_card 与 d_tv_preview 镜像，
//     并从本文件机械生成网页场景代码，保证工作台与正式固件绘制源码一致；
//   - 状态页与官网 tftSim.ts 的同坐标实现由 source_data_app/fpk/tools/test_d_sim.mjs 逐像素比对。
//
// 集成方式：在宿主固件包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含本头文件，
// 准备 D1Pal / D1Data 后调用 fnfo_d1_ui::drawD1Data(canvas, pal, data);（调用方负责 flush 与面板极性）。
// 几何原语与分段条均为纯整数运算并落到 fillRect 上；整数除法统一走 divI 便于同源翻译。

#ifndef FNFO_UI_D1_TV_H
#define FNFO_UI_D1_TV_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_d1_ui {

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

struct D1Pal {
  uint16_t bg;      // 深海蓝背景（兼作进度条刻度切口）
  uint16_t panel;   // 底部信息条底色
  uint16_t cyan;    // 蓝青主色：内嵌细框、进度条填充、顶部分隔短线
  uint16_t label;   // 浅青 CPU/MEM 标签
  uint16_t text;    // 柔白文字/数值/IP/时钟/温度/网速
  uint16_t dim;     // 暗轨道与分隔线
};

struct D1Data {
  const char* ipText;
  const char* clockText;
  const char* tempText;
  const char* rxText;
  const char* txText;
  const char* cpuText;
  const char* memText;
  int cpu;   // 0..100 四舍五入百分比
  int mem;   // 0..100 四舍五入百分比
  const char* nameText;   // 实时设备名（推送 name 字段），顶行左侧替代写死的 fnOS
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

// 用指定字库量取字符串墨迹宽（不改变后续 textL/textR 各自设字库的绘制结果）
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

// 1px 倒角内嵌细框（四角 4-连通阶梯，呼应 D1 内嵌不越界）
inline void innerFrame(Arduino_GFX* g, uint16_t c) {
  box(g, 2, 1, 156, 1, c);
  box(g, 2, 78, 156, 1, c);
  box(g, 1, 2, 1, 76, c);
  box(g, 158, 2, 1, 76, c);
  box(g, 2, 2, 1, 1, c);
  box(g, 157, 2, 1, 1, c);
  box(g, 2, 77, 1, 1, c);
  box(g, 157, 77, 1, 1, c);
}

// 大 IP 字号：10x20 宽 ≤148（覆盖含 255.255.255.255 的全部 IPv4）→ 6x13B 宽 ≤140 → 5x8
inline int heroIpFont(Arduino_GFX* g, const char* s) {
  g->setFont(fontPtr(F_10X20));
  if (measureInk(g, s).w <= 148) return F_10X20;
  g->setFont(fontPtr(F_6X13B));
  if (measureInk(g, s).w <= 140) return F_6X13B;
  return F_5X8;
}

// 5×8 小箭头（与 dash/bars 的 drawArrow 同几何）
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

// 复古电视音量条式 OSD 行：左标签 + 中间带刻度轨道 + 右百分比，整行垂直中心对齐
inline void osdMeterRow(Arduino_GFX* g, D1Pal pal, const char* label, const char* valText, int pct, int yBand, int barY) {
  textL(g, label, 10, yBand, 10, pal.label, F_6X10);
  textR(g, valText, 150, yBand, 10, pal.text, F_6X13B);
  int pc = minI(100, maxI(0, pct));
  int w = divI(86 * pc + 50, 100);
  box(g, 34, barY, 86, 6, pal.dim);
  if (w > 0) box(g, 34, barY, w, 6, pal.cyan);
  box(g, 56, barY, 1, 6, pal.bg);
  box(g, 77, barY, 1, 6, pal.bg);
  box(g, 98, barY, 1, 6, pal.bg);
}

// 单页参考布局（无 P1/P2 分页）
inline void drawD1Data(Arduino_GFX* g, D1Pal pal, D1Data d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);
  innerFrame(g, pal.cyan);

  // 顶行：左实时设备名（推送 name，与下方标签 x=10 对齐）/ 右时钟（右缘 x=150），下接分隔线与蓝青短线
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (150 - clockW + 1) : 151;
  int maxNameW = clockLeft - 8 - 10;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText ? d.nameText : "--", maxNameW, 10, 4, 11, pal.text, F_7X13B);
  textR(g, d.clockText, 150, 4, 11, pal.text, F_6X13B);
  box(g, 10, 17, 140, 1, pal.dim);
  box(g, 10, 17, 24, 1, pal.cyan);

  // 中央纯净大 IP（无两侧装饰方点）
  int ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 0, 160, 20, 21, pal.text, ipFont);

  // 两行 OSD 仪表（CPU / MEM）
  osdMeterRow(g, pal, "CPU", d.cpuText, d.cpu, 43, 45);
  osdMeterRow(g, pal, "MEM", d.memText, d.mem, 55, 57);

  // 底部信息条：左温度（纯文字 °C），右上下行（箭头 + 紧凑速率，右端墨迹对齐 x=150）
  box(g, 4, 66, 152, 11, pal.panel);
  textL(g, d.tempText, 10, 66, 11, pal.text, F_6X10);
  g->setFont(fontPtr(F_5X8));
  TvInk rb = measureInk(g, d.rxText);
  TvInk tb = measureInk(g, d.txText);
  int netX = 150 - rb.w - tb.w - 19;
  int upX = netX + 8 + rb.w + 4;
  tinyArrow(g, netX, 67, true, pal.text);
  textL(g, d.rxText, netX + 8, 66, 11, pal.text, F_5X8);
  tinyArrow(g, upX, 67, false, pal.text);
  textL(g, d.txText, upX + 8, 66, 11, pal.text, F_5X8);

  g->setTextWrap(true);
}

} // namespace fnfo_d1_ui

#endif // FNFO_UI_D1_TV_H
