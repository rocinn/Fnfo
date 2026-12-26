// D2 型号 · 外伸小电视主题布局：品牌粉信号电平台（160×80，uiType="d2"，状态页/官网界面 7）
// 配合 D2 外壳“顶边外伸短粗 V 天线，剪影最鲜明”与品牌粉面板：
//   左侧两根 25 段细颗粒竖直 LED 电平柱（底向上点亮，CPU 品牌粉 / MEM 信号青，6x10 标签）
//   + 右侧同色系大号百分比、fnOS/时钟 + 右下粉色页签 IP 卡 + 左下居中温度（按用户评审去掉信号格与温度小方块）。
// 屏幕文字全部为通用文案，不出现 D2 型号字样。
//
// 本文件是 D2 小电视数据屏的唯一正式绘制源码：
//   - fnfo20（固件 ≥2.3.10）与 robot_card（纯串口固件）直接包含本头文件整帧绘制；
//   - d_tv_preview/concept/generate_screen_assets.py 将本文件同步到 robot_card 与 d_tv_preview 镜像，
//     并从本文件机械生成网页场景代码，保证工作台与正式固件绘制源码一致；
//   - 状态页与官网 tftSim.ts 的同坐标实现由 source_data_app/fpk/tools/test_d_sim.mjs 逐像素比对。
//
// 集成方式：在宿主固件包含 <Arduino_GFX_Library.h> 与 <U8g2lib.h> 之后包含本头文件，
// 准备 D2Pal / D2Data 后调用 fnfo_d2_ui::drawD2Data(canvas, pal, data);（调用方负责 flush 与面板极性）。
// 几何原语与分段条均为纯整数运算并落到 fillRect 上；整数除法统一走 divI 便于同源翻译。

#ifndef FNFO_UI_D2_TV_H
#define FNFO_UI_D2_TV_H

#include <stdint.h>
#include <Arduino_GFX_Library.h>
#include <U8g2lib.h>

namespace fnfo_d2_ui {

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

struct D2Pal {
  uint16_t bg;      // 深莓背景
  uint16_t panel;   // 右下 IP 卡片底色
  uint16_t pink;    // 品牌粉：CPU 电平柱/百分比、fnOS、IP 左页签
  uint16_t cyan;    // 信号青：MEM 电平柱/百分比
  uint16_t label;   // 淡粉 CPU/MEM 柱顶标签
  uint16_t text;    // 亮白时钟/IP/温度
  uint16_t track;   // 电平柱暗槽与分隔线
};

struct D2Data {
  const char* ipText;
  const char* clockText;
  const char* tempText;
  const char* cpuText;
  const char* memText;
  int cpu;   // 0..100 四舍五入百分比
  int mem;   // 0..100 四舍五入百分比
  const char* nameText;   // 实时设备名（推送 name 字段），右区顶行替代写死的 fnOS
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

// 单根 25 段细颗粒竖直电平柱：从底部向上点亮，x 为左缘、首行 y=16、步距 2、段高 1（末段在 y=64，总跨度不变）
inline void vuColumn(Arduino_GFX* g, int x, int segs, uint16_t onColor, uint16_t offColor) {
  for (int i = 0; i < 25; i++) {
    int fromBottom = 24 - i;
    uint16_t c = fromBottom < segs ? onColor : offColor;
    box(g, x, 16 + i * 2, 13, 1, c);
  }
}

// 单页参考布局（无 P1/P2 分页）
inline void drawD2Data(Arduino_GFX* g, D2Pal pal, D2Data d) {
  g->setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  // 左区：柱顶 CPU/MEM 标签（6x10 稍大一号）+ 双 25 段细颗粒竖直电平柱（CPU 粉 / MEM 青）+ 底部居中温度
  textC(g, "CPU", 0, 30, 4, 11, pal.label, F_6X10);
  textC(g, "MEM", 22, 30, 4, 11, pal.label, F_6X10);
  int cpu = minI(100, maxI(0, d.cpu));
  int mem = minI(100, maxI(0, d.mem));
  // 每段对应 4%（向上取整）：0% 全暗、非零至少亮 1 格，个位数负载也能逐级点亮
  int segsC = minI(25, maxI(0, divI(cpu * 25 + 99, 100)));
  int segsM = minI(25, maxI(0, divI(mem * 25 + 99, 100)));
  vuColumn(g, 9, segsC, pal.pink, pal.track);
  vuColumn(g, 31, segsM, pal.cyan, pal.track);

  textC(g, d.tempText, 0, 52, 67, 11, pal.text, F_6X10);
  box(g, 53, 5, 1, 71, pal.track);

  // 右区顶行：粉色实时设备名（推送 name）+ 白色时钟（无中间信号格图标）
  int clockW = measureW(g, d.clockText, F_6X13B);
  int clockLeft = clockW > 0 ? (156 - clockW + 1) : 157;
  int maxNameW = clockLeft - 8 - 60;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText ? d.nameText : "--", maxNameW, 60, 4, 12, pal.pink, F_7X13B);
  textR(g, d.clockText, 156, 4, 12, pal.text, F_6X13B);
  box(g, 60, 18, 97, 1, pal.track);

  // 右侧与电平柱同色的大号百分比
  textL(g, d.cpuText, 60, 22, 20, pal.pink, F_10X20);
  textL(g, d.memText, 60, 43, 20, pal.cyan, F_10X20);

  // 右下 IP 卡：品牌粉左页签；6x13B 墨迹宽 ≤90 保留大字（覆盖 192.168.100.200），超宽降 5x8
  box(g, 58, 65, 100, 14, pal.panel);
  box(g, 58, 65, 3, 14, pal.pink);
  g->setFont(fontPtr(F_6X13B));
  int ipFont = F_6X13B;
  if (measureInk(g, d.ipText).w > 90) ipFont = F_5X8;
  textL(g, d.ipText, 64, 65, 14, pal.text, ipFont);

  g->setTextWrap(true);
}

} // namespace fnfo_d2_ui

#endif // FNFO_UI_D2_TV_H
