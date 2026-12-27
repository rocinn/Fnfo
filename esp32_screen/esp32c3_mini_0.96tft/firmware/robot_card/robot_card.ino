/*
 * fnOS 状态显示屏 —— 组合变体：机器人等待动画 + 分区卡片数据页（0.96 寸彩屏版）
 * 屏幕：0.96 寸 TFT ST7735S，80x160（横向使用 160x80），4 线 SPI，8 针
 * 等待/离线：像素小机器人（天线红灯闪 + 眨眼）
 * 数据页：uiType 决定界面——card 分区卡片页（蓝底 IP 横条 + 白底卡片区 + 深色页脚，缺省）/
 *   default 经典三段式（CPU/内存 → 大号居中 IP → 已运行，单色版同款布局）/
 *   bars 进度条卡片（蓝顶 IP + CPU/内存进度条 + 温度/网速 + 设备名/运行时间页脚）/
 *   dash 深色仪表盘（圆点 + 设备名 name + 时钟 + 双进度条 + 网速/IP，无「在线」字样）；
 *   eva E 型号唯一参考数据屏（紫顶 fnOS/时钟 + 翠绿/暖橙 12 段条 + 底部 IP，固定参考配色，无 SYS/SYNC OK）/
 *   d1 D1 内嵌小电视蓝青复古电视 OSD 屏（内嵌细框 + 大 IP + OSD 仪表 + 温度网速）/
 *   d2 D2 外伸小电视品牌粉信号电平台（双 25 段细颗粒竖直电平柱 + 6x10 标签 + 同色大百分比 + 粉色页签 IP 卡）/
 *   tiga F 光之色带平直光条屏（红 CPU / 蓝紫 MEM 19 段原 V 拉平光带、中心向两侧展开 + 大 IP + 温度网速，无蓝点，固定参考配色）；
 *   字段缺失或非法值一律按 card 处理，收到新值即时切换
 *
 * 硬件接线（彩屏 8 针 -> ESP32-C3 Super Mini）:
 *   GND -> GND       VCC -> 3V3
 *   SCL -> GPIO9     SDA -> GPIO8      （与 OLED 版相同的两根线）
 *   RES -> GPIO10    DC  -> GPIO4      CS  -> GPIO5
 *   BLK -> 3V3（背光常亮）
 *
 * 显示微调（烧录后画面不对再改）:
 *   画面整体偏移/卷边 -> 调 TFT_COL_OFFSET / TFT_ROW_OFFSET（不同批次常见 0/1/24/26）
 *   颜色发灰/偏紫     -> TFT_IPS 保持 true（0.96" ST7735S 80x160 需开启 INVON 才与仿真同色；个别批次反相时改 false）
 *   红蓝颜色对调     -> TFT_BGR 改 false
 *   画面上下颠倒     -> 旋转参数 3 改 1
 *   花屏/雪花点      -> setup 里 SPI 频率 40000000 降到 20000000
 *
 * 烧录注意: 开发板选 ESP32C3 Dev Module，USB CDC On Boot 必须 Enabled
 *          （新 sketch 文件夹的板卡设置是独立的，烧前务必检查这一项！），
 *          否则 Serial 走 UART0，收不到 NAS 数据。
 *
 * 依赖库:
 *   GFX Library for Arduino (by moononournation) —— ST7735 彩屏驱动 + Canvas 帧缓冲
 *   U8g2 (by oliver)                            —— 仅取其中文字库数据（wqy/数字字体）
 *   ArduinoJson 7.x (by Benoit Blanchon)
 */

#include <U8g2lib.h>                    // 只用字体数据；Arduino_GFX 探测到它会自动开启 U8g2 字体支持
#include <Arduino_GFX_Library.h>
#include <ArduinoJson.h>
#include "ui_eva01_reference.h"           // E 型号唯一参考数据屏（与 fnfo20 / 网页预览同源）
#include "ui_d1_tv.h"                     // D1 小电视主题屏（界面 6，与 fnfo20 同源共享头文件）
#include "ui_d2_tv.h"                     // D2 小电视主题屏（界面 7，与 fnfo20 同源共享头文件）
#include "ui_tiga.h"                      // F 光之色带主题屏（界面 8，与 fnfo20 同源共享头文件）

// dash 布局顶栏时钟时区偏移（秒）：推送 ts 为 UTC Unix 时间戳，默认东八区 UTC+8
#define FNFO_UTC_OFFSET_SEC (8L * 3600L)

// ---- 引脚 ----
#define TFT_SCK   9                     // 屏丝印 SCL
#define TFT_MOSI  8                     // 屏丝印 SDA
#define TFT_CS    5
#define TFT_DC    4
#define TFT_RST   10
// 屏 BLK（背光）接 3V3 常亮，不占引脚

// ---- 面板参数 ----
#define TFT_COL_OFFSET 26               // 绿板 ST7735S 典型值，画面偏移时先调这里
#define TFT_ROW_OFFSET 1
#define TFT_IPS        true             // 0.96" ST7735S 80x160 需 true（INVON）才与仿真同色，false(INVOFF) 会发灰/偏紫
#define TFT_BGR        true             // 红蓝对调时改 false

// RGB565 主题色（与 fnfo20 / 网页仿真一致：中性灰去蓝味，card/bars 中区纯白，dash 纯黑底）
#define COL565(r, g, b) ((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3))
const uint16_t COL_BG     = COL565(12, 12, 12);       // 中性近黑底
const uint16_t COL_HEADBG = COL565(28, 84, 187);      // 顶栏蓝
const uint16_t COL_FOOTBG = COL565(46, 46, 46);       // 页脚中性深灰
const uint16_t COL_WHITE  = COL565(255, 255, 255);    // 纯白（card/bars 中区底色与亮白文字）
const uint16_t COL_GREY   = COL565(148, 148, 148);    // 分隔线/机器人轮廓中性灰
const uint16_t COL_CPU    = COL565(28, 152, 84);     // CPU 绿（中区白底上用深绿保证对比）
const uint16_t COL_MEM    = COL565(230, 120, 30);    // 内存橙（白底上同样加深）
const uint16_t COL_LABEL  = COL565(102, 104, 108);   // 白底上的标签中性深灰
const uint16_t COL_DIV    = COL565(216, 216, 216);   // 白底上的中缝分隔线
const uint16_t COL_EYE    = COL565(92, 216, 232);     // 机器人眼睛青
const uint16_t COL_LAMP   = COL565(255, 84, 84);      // 天线灯红
// bars 布局专用色
const uint16_t COL_TRACK    = COL565(222, 222, 222);  // 白底上的中性浅灰进度条轨道
const uint16_t COL_MEM_BAR  = COL565(15, 108, 189);   // bars 内存进度条蓝
// dash 布局专用色
const uint16_t COL_DASH_BG  = COL565(0, 0, 0);        // 纯黑底
const uint16_t COL_DASH_ACC = COL565(79, 140, 255);   // 点缀蓝（进度条/百分比/IP）
const uint16_t COL_DASH_SUB = COL565(158, 160, 164);  // 标签与网速中性浅灰
const uint16_t COL_DASH_TIM = COL565(140, 142, 148);  // 时钟中性灰
const uint16_t COL_DASH_BARBG = COL565(44, 46, 50);   // dash 进度条轨道（纯黑底上的中性深灰）
const uint16_t COL_DARKTXT  = COL565(48, 48, 48);     // bars 温度数值深色

struct InkBox { int left, top, w, h, right; };        // 相对光标/基线的精确墨迹框
const uint16_t COL_DASH_WHT = COL565(250, 250, 250);  // 设备名中性亮白

// 「等待NAS数据」待机页专用色：还原早期配色，不随数据页去蓝/纯白/纯黑调整
const uint16_t COL_IDLE_BG   = COL565(10, 12, 20);
const uint16_t COL_IDLE_FOOT = COL565(42, 48, 60);
const uint16_t COL_IDLE_GREY = COL565(140, 148, 160);
const uint16_t COL_IDLE_TEXT = COL565(238, 242, 248);

Arduino_DataBus *bus = new Arduino_HWSPI(TFT_DC, TFT_CS, TFT_SCK, TFT_MOSI);
Arduino_GFX *gfx = new Arduino_ST7735(bus, TFT_RST, 3 /* 横屏 160x80；颠倒改 1 */, TFT_IPS,
                                      80, 160, TFT_COL_OFFSET, TFT_ROW_OFFSET,
                                      TFT_COL_OFFSET, TFT_ROW_OFFSET, TFT_BGR);
Arduino_Canvas *canvas = new Arduino_Canvas(160, 80, gfx);   // 整帧缓冲，避免直接刷屏闪烁

void drawCardData();
void drawClassicData();
void drawBarsData();
void drawDashData();
void drawEvaData();
void drawD1Data();
void drawD2Data();
void draw();
void drawArrow(int x, int yTop, bool down, uint16_t color);
String fmtRate(long bps);
InkBox measureInk(const String& s);
String fitInkW(const String& s, int maxW);
InkBox printInkLeft(const String& s, int leftX, int bandY, int bandH, uint16_t color);
InkBox printInkRight(const String& s, int rightX, int bandY, int bandH, uint16_t color);
InkBox printInkCenter(const String& s, int x0, int w, int y0, int h, uint16_t color);
void drawFooterSplit(const String& name, const String& up, int y0, int h, int leftX, int rightX, uint16_t color);

String ip = "--", upStr = "--", cpuS = "--", memS = "--";
String uiType = "card";                       // 数据显示界面：card / default / bars / dash / eva / d1 / d2 / tiga（由串口 JSON 的 uiType 控制）
String devName = "--";                        // 设备名称：串口 JSON 的 name 字段（bars 页脚左侧与 dash 顶栏显示）
float cpuVal = 0, memVal = 0, cpuTemp = 0;    // 进度条百分比数值与 CPU 温度（bars/dash 用）
bool hasTemp = false;                         // cputemp 是否有效（null 时为 false，显示 --）
long rxBps = 0, txBps = 0, tsSec = 0;         // 上下行速率 B/s（rx/tx）与推送 Unix 时间戳（ts）
bool online = false;
bool everOnline = false;                      // 是否收到过数据（区分"等待"与"离线"）
unsigned long lastRx = 0;                     // 上次收到数据的时刻
unsigned long lastFrame = 0;                  // 上次动画帧时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）
const unsigned long FRAME_MS = 50;            // 动画帧间隔（毫秒）

void setup() {
  // 与 fnfo20 一致：预置 2048B USB 串口 RX 队列（默认 256B 对长 JSON 行/配色字段会溢出丢尾），须在 begin 前调用；
  // TX 超时扩至 1000ms 避免 screenshot 25KB 回传在主机慢读时超时短写
  Serial.setRxBufferSize(2048);
  Serial.setTxTimeoutMs(1000);
  Serial.begin(115200);
  Serial.println("[fnos-display] boot ok");   // 串口可见此行 = 固件已跑起来，方便远程排障
  gfx->begin(40000000);
  canvas->begin();                            // 分配 160x80 帧缓冲（约 25KB）
  canvas->setUTF8Print(true);                 // 中文按 UTF-8 解码（库默认关闭）
  drawIdle(0, "等待NAS数据");
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 2) parseLine(line);
  }

  if (online && millis() - lastRx > OFFLINE_MS) online = false;

  // 无数据时循环播放等待动画
  if (!online && millis() - lastFrame >= FRAME_MS) {
    lastFrame = millis();
    drawIdle(millis(), everOnline ? "NAS离线，重连中" : "等待NAS数据");
  }
}

// 标准 CRC-32（与 zlib.crc32 一致）：screenshot 帧尾校验
static uint32_t fnfo_crc32(const uint8_t* data, size_t len) {
  uint32_t c = 0xFFFFFFFFu;
  for (size_t i = 0; i < len; i++) {
    c ^= data[i];
    for (int b = 0; b < 8; b++) c = (c & 1u) ? ((c >> 1) ^ 0xEDB88320u) : (c >> 1);
  }
  return c ^ 0xFFFFFFFFu;
}

void parseLine(String line) {
  JsonDocument doc;
  if (deserializeJson(doc, line)) return;

  const char *cmd = doc["cmd"] | "";
  if (strcmp(cmd, "screenshot") == 0) {
    // 回读画布原始像素（SCREENSHOT:25600\n + 小端 RGB565 + \nCRC32\n），不更新心跳、不重绘
    const uint8_t *fbData = (const uint8_t *)canvas->getFramebuffer();
    const size_t fbLen = 160 * 80 * sizeof(uint16_t);
    uint32_t crc = fnfo_crc32(fbData, fbLen);
    Serial.print("SCREENSHOT:");
    Serial.print((int)fbLen);
    Serial.print("\n");
    for (size_t off = 0; off < fbLen; off += 512) {
      size_t rem = fbLen - off;
      Serial.write(fbData + off, rem < 512 ? rem : 512);
      Serial.flush();
      delay(2);
    }
    Serial.printf("\n%08X\n", (unsigned int)crc);
    Serial.flush();
    return;
  }

  lastRx = millis();               // 解析成功即视为心跳

  online = doc["online"] | false;
  if (!online) { draw(); return; }
  everOnline = true;

  uiType = doc["uiType"] | "card";      // 数据界面样式；缺失/非法值回退卡片布局
  if (uiType != "default" && uiType != "bars" && uiType != "dash" && uiType != "eva" && uiType != "d1" && uiType != "d2" && uiType != "tiga") uiType = "card";
  devName = doc["name"] | "--";

  ip   = doc["ip"].as<String>();
  // 避免 String(float, 0) 最小宽度 2 给 0..9 补前导空格
  cpuS = String((int)(doc["cpu"].as<float>() + 0.5f)) + "%";
  memS = String((int)(doc["mem"].as<float>() + 0.5f)) + "%";
  cpuVal = doc["cpu"] | 0.0f;
  memVal = doc["mem"] | 0.0f;
  hasTemp = !doc["cputemp"].isNull();
  cpuTemp = hasTemp ? doc["cputemp"].as<float>() : 0.0f;
  rxBps = doc["rx"] | 0L;
  txBps = doc["tx"] | 0L;
  tsSec = doc["ts"] | 0L;

  long up = doc["uptime"].as<long>();
  int d = up / 86400, h = up % 86400 / 3600, m = up % 3600 / 60;
  upStr = d ? String(d) + "天" + String(h) + "时" : String(h) + "时" + String(m) + "分";

  draw();
}

// uiType=bars / dash 与 fnfo20 校准版一致；card / default 保留 1.x 文案并做精确墨迹居中。
// 精确墨迹测量：探针取 (0, 35)，使字符墨迹框严格落在库 getTextBounds 初值
// (minx=159, miny=79, maxx=0, maxy=0) 内部（y1 ∈ (0,79)，x 从 0 起对未超宽串不触发 wrap），
// 从而避开原 y=100 探针导致的 by 被钳到 79 / bh 虚增偏差。left/top 为相对光标 x 与基线的偏移。
InkBox measureInk(const String& s) {
  InkBox r = {0, 0, 0, 0, -1};
  if (s.length() == 0) return r;
  int16_t bx, by; uint16_t bw, bh;
  canvas->getTextBounds(s.c_str(), 0, 35, &bx, &by, &bw, &bh);
  if (bw == 0 || bh == 0) return r;
  r.left = bx; r.top = by - 35; r.w = (int)bw; r.h = (int)bh; r.right = r.left + r.w - 1;
  return r;
}

// 按真实墨迹宽截断（UTF-8 整字截断，不切断中文）
String fitInkW(const String& s, int maxW) {
  if (maxW <= 0) return "";
  if (measureInk(s).w <= maxW) return s;
  String out = s;
  while (out.length() > 1) {
    int cut = (int)out.length() - 1;
    while (cut > 0 && (out[cut] & 0xC0) == 0x80) cut--;
    out.remove(cut);
    if (measureInk(out).w <= maxW) break;
  }
  return out;
}

// 左墨迹对齐 leftX，并在 [bandY, bandY+bandH) 行带内按墨迹垂直居中
InkBox printInkLeft(const String& s, int leftX, int bandY, int bandH, uint16_t color) {
  InkBox b = measureInk(s);
  if (b.w <= 0) return b;
  canvas->setTextColor(color);
  canvas->setCursor(leftX - b.left, bandY + (bandH - b.h) / 2 - b.top);
  canvas->print(s);
  return b;
}

// 右墨迹对齐 rightX，并在 [bandY, bandY+bandH) 行带内按墨迹垂直居中
InkBox printInkRight(const String& s, int rightX, int bandY, int bandH, uint16_t color) {
  InkBox b = measureInk(s);
  if (b.w <= 0) return b;
  canvas->setTextColor(color);
  canvas->setCursor(rightX - b.right, bandY + (bandH - b.h) / 2 - b.top);
  canvas->print(s);
  return b;
}

// 在 [x0, x0+w) × [y0, y0+h) 内按墨迹框水平与垂直精确居中
InkBox printInkCenter(const String& s, int x0, int w, int y0, int h, uint16_t color) {
  InkBox b = measureInk(s);
  if (b.w <= 0) return b;
  canvas->setTextColor(color);
  int x = x0 + (w - b.w) / 2 - b.left;
  if (x < x0) x = x0;
  canvas->setCursor(x, y0 + (h - b.h) / 2 - b.top);
  canvas->print(s);
  return b;
}

// 页脚左名称 / 右运行时间：两段在同一 [y0, y0+h) 行带内各自按墨迹垂直居中（中心线一致），
// 名称可用宽按右侧时间实际墨迹左边界动态计算并至少留 8px 间隙。
void drawFooterSplit(const String& name, const String& up, int y0, int h, int leftX, int rightX, uint16_t color) {
  InkBox ub = measureInk(up);
  int upLeftInk = ub.w > 0 ? (rightX - ub.w + 1) : rightX;
  int maxNameW = upLeftInk - 8 - leftX;
  if (maxNameW > 72) maxNameW = 72;
  String n = fitInkW(name, maxNameW);
  printInkLeft(n, leftX, y0, h, color);
  printInkRight(up, rightX, y0, h, color);
}

void drawArrow(int x, int yTop, bool down, uint16_t color) {
  if (down) {
    canvas->fillRect(x + 2, yTop, 1, 6, color);
    canvas->drawFastHLine(x, yTop + 5, 5, color);
    canvas->drawFastHLine(x + 1, yTop + 6, 3, color);
    canvas->drawFastHLine(x + 2, yTop + 7, 1, color);
  } else {
    canvas->fillRect(x + 2, yTop + 2, 1, 6, color);
    canvas->drawFastHLine(x, yTop + 2, 5, color);
    canvas->drawFastHLine(x + 1, yTop + 1, 3, color);
    canvas->drawFastHLine(x + 2, yTop, 1, color);
  }
}

// 网速紧凑格式化（B/s）：B / x.xK(<10K) / xxK / xxxK(<1024K) / x.xM(<10M) / xxM，保证 ≤4 字符为主
String fmtRate(long bps) {
  if (bps < 0) bps = 0;
  if (bps < 1024L) return String((int)bps) + "B";
  float kb = bps / 1024.0f;
  if (kb < 10.0f) return String(kb, 1) + "K";
  if (kb < 1024.0f) {
    int v = (int)(kb + 0.5f);
    if (v < 1024) return String(v) + "K";
  }
  float mb = kb / 1024.0f;
  if (mb < 10.0f) return String(mb, 1) + "M";
  return String((long)(mb + 0.5f)) + "M";
}

// uiType=card：分区卡片（顶栏 IP 墨迹居中于 0..23；白底左右分区同行带墨迹居中；页脚文字在 59..79 色块内墨迹居中）
void drawCardData() {
  canvas->fillScreen(COL_BG);
  canvas->fillRect(0, 0, 160, 24, COL_HEADBG);
  canvas->setFont(u8g2_font_10x20_tf);
  printInkCenter(ip, 0, 160, 0, 24, COL_WHITE);

  canvas->fillRect(0, 24, 160, 35, COL_WHITE);
  canvas->drawFastVLine(80, 29, 25, COL_DIV);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkLeft("CPU", 8, 24, 35, COL_LABEL);
  printInkLeft("内存", 88, 24, 35, COL_LABEL);
  canvas->setFont(u8g2_font_9x18B_tf);
  printInkRight(cpuS, 72, 24, 35, COL_CPU);
  printInkRight(memS, 152, 24, 35, COL_MEM);

  canvas->fillRect(0, 59, 160, 21, COL_FOOTBG);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkCenter("已运行 " + upStr, 0, 160, 59, 21, COL_WHITE);
}

// uiType=default：经典三段式（顶行 CPU 居左 / 内存居右，对齐 x=6..153 / 分隔线 + 大号居中 IP + 分隔线 / 页脚在 57..79 底部区域内居中）
void drawClassicData() {
  canvas->fillScreen(COL_BG);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkLeft("CPU " + cpuS, 6, 0, 20, COL_WHITE);
  printInkRight("内存 " + memS, 153, 0, 20, COL_WHITE);

  canvas->drawFastHLine(6, 21, 148, COL_GREY);
  canvas->setFont(u8g2_font_10x20_tf);
  printInkCenter(ip, 0, 160, 22, 34, COL_WHITE);
  canvas->drawFastHLine(6, 56, 148, COL_GREY);

  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkCenter("已运行 " + upStr, 0, 160, 57, 23, COL_WHITE);
}

// uiType=bars：进度条卡片——蓝顶 IP（0..15 墨迹居中）+ 白底三行（16..64 三个 16/16/17px 行带各自居中）
// + 深色页脚（65..79，页脚文字在整个 65..79 色块内墨迹居中）。
void drawBarsData() {
  const int BAR_X = 30, BAR_W = 92;            // 进度条轨道 x 30..121（高 7px）
  canvas->fillScreen(COL_BG);

  // 顶栏收窄为 16px（0..15），IP 墨迹居中
  canvas->fillRect(0, 0, 160, 16, COL_HEADBG);
  canvas->setFont(u8g2_font_9x15B_tf);
  printInkCenter(ip, 0, 160, 0, 16, COL_WHITE);

  // 中区白底加高到 49px（16..64）：三行分配 16 / 16 / 17px
  canvas->fillRect(0, 16, 160, 49, COL_WHITE);

  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  printInkLeft("CPU", 4, 16, 16, COL_LABEL);
  canvas->fillRect(BAR_X, 20, BAR_W, 7, COL_TRACK);
  int w = constrain((int)(BAR_W * cpuVal / 100.0f + 0.5f), 0, BAR_W);
  if (w > 0) canvas->fillRect(BAR_X, 20, w, 7, COL_CPU);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(cpuS, 155, 16, 16, COL_CPU);

  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  printInkLeft("内存", 4, 32, 16, COL_LABEL);
  canvas->fillRect(BAR_X, 36, BAR_W, 7, COL_TRACK);
  w = constrain((int)(BAR_W * memVal / 100.0f + 0.5f), 0, BAR_W);
  if (w > 0) canvas->fillRect(BAR_X, 36, w, 7, COL_MEM_BAR);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(memS, 155, 32, 16, COL_MEM_BAR);

  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  InkBox lblB = printInkLeft("温度", 4, 48, 17, COL_LABEL);
  String tempVal = hasTemp ? String((int)(cpuTemp + 0.5f)) + "°C" : String("--");
  printInkLeft(tempVal, 4 + lblB.right + 5, 48, 17, COL_DARKTXT);

  canvas->setFont(u8g2_font_6x10_tf);
  String rxS = fmtRate(rxBps), txS = fmtRate(txBps);
  InkBox rxB = measureInk(rxS), txB = measureInk(txS);
  const int gA = 3, gB = 5, gC = 3;            // 箭头→下行 3px、下行→箭头 5px、箭头→上行 3px 净空隙
  int totalW = 5 + gA + rxB.w + gB + 5 + gC + txB.w;
  int x = 155 - totalW + 1;                    // 整组右墨迹对齐到 155
  drawArrow(x, 52, true, COL_LABEL);
  x += 5 + gA;
  printInkLeft(rxS, x, 48, 17, COL_LABEL);
  x += rxB.w + gB;
  drawArrow(x, 52, false, COL_LABEL);
  x += 5 + gC;
  printInkLeft(txS, x, 48, 17, COL_LABEL);

  // 页脚色块收窄为 15px（65..79），文字在整个页脚色块内墨迹居中
  canvas->fillRect(0, 65, 160, 15, COL_FOOTBG);
  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  drawFooterSplit(devName, upStr, 65, 15, 6, 153, COL_WHITE);
}

// uiType=dash：深色仪表盘——顶行左设备名 devName（无圆点）右时钟、无顶行分割线；
// 下方 CPU/内存进度条放大加粗，底部大字 6x13B 显示网速与 IP（无「在线」字样）。
void drawDashData() {
  canvas->fillScreen(COL_DASH_BG);

  // 顶栏收窄为 14px（0..13）：名称左对齐 x=4（无圆点），右侧时钟，无下方分割线
  String timeStr = "";
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    char tb[6];
    snprintf(tb, sizeof(tb), "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
    timeStr = tb;
  }
  canvas->setFont(u8g2_font_6x13_tf);
  int timeW = timeStr.length() ? measureInk(timeStr).w : 0;
  int timeLeftInk = timeStr.length() ? (155 - timeW + 1) : 160;
  int maxNameW = timeLeftInk - 8 - 4;            // 名称左墨迹 4，与时钟至少留 8px 间隙
  if (maxNameW < 24) maxNameW = 24;
  String n = fitInkW(devName, maxNameW);
  printInkLeft(n, 4, 0, 14, COL_DASH_WHT);
  if (timeStr.length()) printInkRight(timeStr, 155, 0, 14, COL_DASH_TIM);

  // CPU：文字行带 y0=17, h=14（17..30），进度条 y=32..37（高 6px）
  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  printInkLeft("CPU", 4, 17, 14, COL_DASH_SUB);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(cpuS, 155, 17, 14, COL_DASH_ACC);
  canvas->fillRect(4, 32, 152, 6, COL_DASH_BARBG);
  int w = constrain((int)(152.0f * cpuVal / 100.0f + 0.5f), 0, 152);
  if (w > 0) canvas->fillRect(4, 32, w, 6, COL_DASH_ACC);

  // 内存：文字行带 y0=41, h=14（41..54），进度条 y=56..61（高 6px）
  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  printInkLeft("内存", 4, 41, 14, COL_DASH_SUB);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(memS, 155, 41, 14, COL_DASH_ACC);
  canvas->fillRect(4, 56, 152, 6, COL_DASH_BARBG);
  w = constrain((int)(152.0f * memVal / 100.0f + 0.5f), 0, 152);
  if (w > 0) canvas->fillRect(4, 56, w, 6, COL_DASH_ACC);

  // 底部一行放大为 6x13B 粗体（步进仍 6px，左右宽裕）：行带 y0=64, h=12，箭头 yTop=66
  canvas->setFont(u8g2_font_6x13B_tf);
  String rxS = fmtRate(rxBps), txS = fmtRate(txBps);
  InkBox rxB = measureInk(rxS), txB = measureInk(txS);
  const int gA = 3, gB = 4, gC = 3;
  int totalW = 5 + gA + rxB.w + gB + 5 + gC + txB.w;
  InkBox ipB = measureInk(ip);
  int ipLeftInk = 155 - ipB.w + 1;
  const uint8_t *ipFont = u8g2_font_6x13B_tf;
  if (4 + totalW - 1 > ipLeftInk - 6) {          // 15 位超长 IP 或超大速率时 IP 降到 5x8 保持净间隙
    ipFont = u8g2_font_5x8_tf;
    ipB = measureInk(ip);
    ipLeftInk = 155 - ipB.w + 1;
  }
  canvas->setTextColor(COL_DASH_SUB);
  int x = 4;
  drawArrow(x, 66, true, COL_DASH_SUB);
  x += 5 + gA;
  canvas->setFont(u8g2_font_6x13B_tf);
  printInkLeft(rxS, x, 64, 12, COL_DASH_SUB);
  x += rxB.w + gB;
  drawArrow(x, 66, false, COL_DASH_SUB);
  x += 5 + gC;
  printInkLeft(txS, x, 64, 12, COL_DASH_SUB);
  canvas->setFont(ipFont);
  printInkRight(ip, 155, 64, 12, COL_DASH_WHT);
}

// uiType=eva：E 型号唯一参考数据屏——与 fnfo20 / 网页预览共用 ui_eva01_reference.h；
// 1.x 纯串口固件沿用固定参考配色（不解析 DIY colors 字段，与其它页一致）。
void drawEvaData() {
  fnfo_eva_ui::EvaPal pal = {
    COL565(27, 16, 40), COL565(45, 26, 68), COL565(147, 89, 226), COL565(24, 201, 107),
    COL565(245, 146, 22), COL565(255, 255, 255), COL565(66, 40, 99)
  };
  char clockBuf[6] = "";
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    snprintf(clockBuf, sizeof(clockBuf), "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
  }
  fnfo_eva_ui::EvaData d = {
    cpuS.c_str(), memS.c_str(), ip.c_str(), clockBuf,
    (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_eva_ui::drawEvaData(canvas, pal, d);
}

// uiType=d1 / d2：与 fnfo20 共用 ui_d1_tv.h / ui_d2_tv.h；纯串口固件使用固定参考配色（不解析 DIY colors）。
void drawD1Data() {
  fnfo_d1_ui::D1Pal pal = {
    COL565(7, 28, 41), COL565(14, 44, 64), COL565(35, 173, 229), COL565(124, 214, 247),
    COL565(247, 251, 255), COL565(22, 67, 92)
  };
  char clockBuf[6] = "";
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    snprintf(clockBuf, sizeof(clockBuf), "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
  }
  String tempText = hasTemp ? String((int)(cpuTemp + 0.5f)) + "°C" : String("--");
  String rxText = fmtRate(rxBps), txText = fmtRate(txBps);
  fnfo_d1_ui::D1Data d = {
    ip.c_str(), clockBuf, tempText.c_str(), rxText.c_str(), txText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_d1_ui::drawD1Data(canvas, pal, d);
}

void drawD2Data() {
  fnfo_d2_ui::D2Pal pal = {
    COL565(26, 13, 23), COL565(51, 23, 43), COL565(251, 114, 153), COL565(35, 173, 229),
    COL565(243, 184, 203), COL565(255, 248, 250), COL565(61, 33, 56)
  };
  char clockBuf[6] = "";
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    snprintf(clockBuf, sizeof(clockBuf), "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
  }
  String tempText = hasTemp ? String((int)(cpuTemp + 0.5f)) + "°C" : String("--");
  fnfo_d2_ui::D2Data d = {
    ip.c_str(), clockBuf, tempText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_d2_ui::drawD2Data(canvas, pal, d);
}

// uiType=tiga：与 fnfo20 共用 ui_tiga.h；纯串口固件使用固定参考配色（不解析 DIY colors）。
void drawTigaData() {
  fnfo_tiga_ui::TigaPal pal = {
    COL565(11, 18, 32), COL565(23, 35, 56), COL565(229, 50, 62), COL565(139, 107, 255),
    COL565(240, 244, 250), COL565(38, 51, 73)
  };
  char clockBuf[6] = "";
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    snprintf(clockBuf, sizeof(clockBuf), "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
  }
  String tempText = hasTemp ? String((int)(cpuTemp + 0.5f)) + "°C" : String("--");
  String rxText = fmtRate(rxBps), txText = fmtRate(txBps);
  fnfo_tiga_ui::TigaData d = {
    ip.c_str(), clockBuf, tempText.c_str(), rxText.c_str(), txText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_tiga_ui::drawTigaData(canvas, pal, d);
}

// 数据页用 INVON 极性（与仿真同色）；「等待NAS数据」待机页切回 INVOFF 极性，保持原显示效果
void setPanelPolarity(bool forIdle) {
  if (!TFT_IPS) return;
  static bool curForIdle = false;
  if (curForIdle == forIdle) return;
  curForIdle = forIdle;
  gfx->invertDisplay(forIdle);
}

void draw() {
  if (!online) {
    drawIdle(millis(), everOnline ? "NAS离线，重连中" : "等待NAS数据");
    return;
  }
  setPanelPolarity(false);
  if (uiType == "default") drawClassicData();
  else if (uiType == "bars") drawBarsData();
  else if (uiType == "dash") drawDashData();
  else if (uiType == "eva") drawEvaData();
  else if (uiType == "d1") drawD1Data();
  else if (uiType == "d2") drawD2Data();
  else if (uiType == "tiga") drawTigaData();
  else drawCardData();
  canvas->flush();
}

// ---- 等待动画：像素小机器人 ----------------------------------------------
// 天线红灯 0.9 秒周期闪烁；眼睛每 2.4 秒眨 160ms（相位错开 0.7 秒）
// 所有部件以 x=79.5 严格轴对称：杆 2px 居中，灯 6x6 正压杆上（不偏左右）
// 机器人占 0..62 区上中部（光学居中略上提），提示语放底部信息条（与数据页页脚同款）
void drawIdle(unsigned long t, const char* msg) {
  canvas->fillScreen(COL_IDLE_BG);

  canvas->fillRect(79, 18, 2, 5, COL_IDLE_GREY);          // 天线杆（2px 宽，中心 79.5）
  if ((t % 900) < 450) canvas->fillRect(77, 12, 6, 6, COL_LAMP);  // 天线红灯闪烁
  canvas->drawRect(60, 23, 40, 26, COL_IDLE_GREY);        // 方脑袋（60..99, 23..48）

  bool blink = ((t + 700) % 2400) < 160;
  if (blink) {
    canvas->fillRect(68, 32, 7, 2, COL_EYE);              // 眨眼：两条横线
    canvas->fillRect(85, 32, 7, 2, COL_EYE);
  } else {
    canvas->fillRect(69, 30, 6, 6, COL_EYE);              // 睁眼：方块瞳孔
    canvas->fillRect(85, 30, 6, 6, COL_EYE);
  }
  canvas->fillRect(73, 42, 14, 2, COL_IDLE_GREY);         // 嘴

  canvas->fillRect(0, 59, 160, 21, COL_IDLE_FOOT);        // 底部信息条铺满到底边（裁切部分为纯色）
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkCenter(msg, 0, 160, 59, 18, COL_IDLE_TEXT);     // 文字墨迹在可见带(59..76)精确居中
  setPanelPolarity(true);
  canvas->flush();
}
