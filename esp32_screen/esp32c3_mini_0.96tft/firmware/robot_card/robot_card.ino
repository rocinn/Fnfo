/*
 * fnOS 状态显示屏 —— 组合变体：机器人等待动画 + 分区卡片数据页（0.96 寸彩屏版）
 * 屏幕：0.96 寸 TFT ST7735S，80x160（横向使用 160x80），4 线 SPI，8 针
 * 等待/离线：像素小机器人（天线红灯闪 + 眨眼）
 * 数据页：uiType 决定界面——card 分区卡片页（蓝底 IP 横条 + 白底卡片区 + 深色页脚，缺省）/
 *   default 经典三段式（CPU/内存 → 大号居中 IP → 已运行，单色版同款布局）；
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
#define TFT_BGR        true             // 红蓝对调时改 false

// RGB565 主题色
#define COL565(r, g, b) ((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3))
const uint16_t COL_BG     = COL565(10, 12, 20);       // 近黑底
const uint16_t COL_HEADBG = COL565(28, 84, 187);      // 顶栏蓝
const uint16_t COL_FOOTBG = COL565(42, 48, 60);       // 页脚深灰
const uint16_t COL_WHITE  = COL565(238, 242, 248);
const uint16_t COL_GREY   = COL565(140, 148, 160);    // 标签/机器人轮廓灰
const uint16_t COL_CPU    = COL565(28, 152, 84);     // CPU 绿（中区白底上用深绿保证对比）
const uint16_t COL_MEM    = COL565(230, 120, 30);    // 内存橙（白底上同样加深）
const uint16_t COL_LABEL  = COL565(98, 106, 118);    // 白底上的标签深灰
const uint16_t COL_DIV    = COL565(212, 216, 222);   // 白底上的中缝分隔线
const uint16_t COL_EYE    = COL565(92, 216, 232);     // 机器人眼睛青
const uint16_t COL_LAMP   = COL565(255, 84, 84);      // 天线灯红

Arduino_DataBus *bus = new Arduino_HWSPI(TFT_DC, TFT_CS, TFT_SCK, TFT_MOSI);
Arduino_GFX *gfx = new Arduino_ST7735(bus, TFT_RST, 3 /* 横屏 160x80；颠倒改 1 */, false,
                                      80, 160, TFT_COL_OFFSET, TFT_ROW_OFFSET,
                                      TFT_COL_OFFSET, TFT_ROW_OFFSET, TFT_BGR);
Arduino_Canvas *canvas = new Arduino_Canvas(160, 80, gfx);   // 整帧缓冲，避免直接刷屏闪烁

String ip = "--", upStr = "--", cpuS = "--", memS = "--";
String uiType = "card";                       // 数据显示界面，由串口 JSON 的 uiType 字段控制（彩屏默认卡片布局）
bool online = false;
bool everOnline = false;                      // 是否收到过数据（区分"等待"与"离线"）
unsigned long lastRx = 0;                     // 上次收到数据的时刻
unsigned long lastFrame = 0;                  // 上次动画帧时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）
const unsigned long FRAME_MS = 50;            // 动画帧间隔（毫秒）

void setup() {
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

void parseLine(String line) {
  JsonDocument doc;
  if (deserializeJson(doc, line)) return;

  lastRx = millis();               // 解析成功即视为心跳

  online = doc["online"] | false;
  if (!online) { draw(); return; }
  everOnline = true;

  uiType = doc["uiType"] | "card";      // 数据界面样式；缺失/非法值回退卡片布局
  if (uiType != "default") uiType = "card";

  ip   = doc["ip"].as<String>();
  cpuS = String(doc["cpu"].as<float>(), 0) + "%";
  memS = String(doc["mem"].as<float>(), 0) + "%";

  long up = doc["uptime"].as<long>();
  int d = up / 86400, h = up % 86400 / 3600, m = up % 3600 / 60;
  upStr = d ? String(d) + "天" + String(h) + "时" : String(h) + "时" + String(m) + "分";

  draw();
}

// 在 [x0, x0+w) 水平居中，并垂直居中于 [y0, y0+h)（当前字体）
// Arduino_GFX 的 U8g2 字体同样以基线为 y，但没有 getAscent/getDescent；
// 用 y=100 作探针跑一次 getTextBounds：by 为文本框顶，(100-by) 即框顶到基线的距离
void centerTextIn(String s, int x0, int w, int y0, int h) {
  int16_t bx, by;
  uint16_t bw, bh;
  canvas->getTextBounds(s.c_str(), 0, 100, &bx, &by, &bw, &bh);
  int x = x0 + (w - (int)bw) / 2;
  if (x < x0) x = x0;
  canvas->setCursor(x, y0 + (h - (int)bh) / 2 + (100 - by));
  canvas->print(s);
}

void draw() {
  if (!online) {                            // 数据在线时的瞬时状态由 loop 的动画接管
    drawIdle(millis(), everOnline ? "NAS离线，重连中" : "等待NAS数据");
    return;
  }

  if (uiType == "default") drawClassicData(); else drawCardData();
  canvas->flush();
}

// uiType=card：分区卡片数据页（顶部蓝底 IP 横条 + 中部白底卡片区 + 底部深色页脚）
void drawCardData() {
  canvas->fillScreen(COL_BG);

  // ---- 顶栏（0..23）：蓝底白字 IP（10x20 大号，15 字符 x 10px = 150 仍放得下） ----
  canvas->fillRect(0, 0, 160, 24, COL_HEADBG);
  canvas->setFont(u8g2_font_10x20_tf);
  canvas->setTextColor(COL_WHITE);
  centerTextIn(ip, 0, 160, 0, 19);          // 居中区取 0..19：墨迹整体上提约 4px

  // ---- 中区（24..58）：白底卡片横条，CPU / 内存 左右分区，标签+数值同行，条内上下居中 ----
  canvas->fillRect(0, 24, 160, 35, COL_WHITE);
  canvas->drawFastVLine(80, 29, 25, COL_DIV);
  canvas->setFont(u8g2_font_9x18B_tf);      // 先探数值墨迹定基线（数值墨迹在 24..58 垂直居中）
  int16_t bx, by; uint16_t bw, bh;
  canvas->getTextBounds(cpuS.c_str(), 0, 100, &bx, &by, &bw, &bh);
  int cpuW = bw;
  int base = 20 + (35 - (int)bh) / 2 + (100 - by);
  canvas->getTextBounds(memS.c_str(), 0, 100, &bx, &by, &bw, &bh);

  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  canvas->setTextColor(COL_LABEL);
  canvas->setCursor(10, base);  canvas->print("CPU");
  canvas->setCursor(88, base);  canvas->print("内存");

  canvas->setFont(u8g2_font_9x18B_tf);
  canvas->setTextColor(COL_CPU);
  canvas->setCursor(76 - cpuW, base);  canvas->print(cpuS);  // 数值右对齐到分区内侧
  canvas->setTextColor(COL_MEM);
  canvas->setCursor(156 - bw, base);   canvas->print(memS);  // 此处 bw 已是内存宽度

  // ---- 页脚（59..79）：深灰条铺满到底边，文字按可见底边（约 77）居中 ----
  // 该面板旋转 3 方向的窗口映射比可视区域多出 1~2px，逻辑 79 行会被切掉一点，
  // 故色块照画到 79（保证是纯色被裁切、不会露白），文字居中区收在 59..77。
  canvas->fillRect(0, 59, 160, 21, COL_FOOTBG);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  canvas->setTextColor(COL_WHITE);
  centerTextIn("已运行 " + upStr, 0, 160, 57, 18);
}

// uiType=default：经典三段式（OLED 版同款布局移植到 160x80——CPU/内存 → 大号居中 IP → 已运行）
void drawClassicData() {
  canvas->fillScreen(COL_BG);

  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  canvas->setTextColor(COL_WHITE);
  centerTextIn("CPU " + cpuS + "  内存 " + memS, 0, 160, 0, 18);

  canvas->drawFastHLine(6, 22, 148, COL_GREY);   // 与上方文字留出明显间隙（文字墨迹底约到 17 行）
  canvas->setFont(u8g2_font_10x20_tf);
  centerTextIn(ip, 0, 160, 26, 24);              // IP 为视觉主体，10x20 大号居中
  canvas->drawFastHLine(6, 55, 148, COL_GREY);

  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  centerTextIn("已运行 " + upStr, 0, 160, 58, 18);
}

// ---- 等待动画：像素小机器人 ----------------------------------------------
// 天线红灯 0.9 秒周期闪烁；眼睛每 2.4 秒眨 160ms（相位错开 0.7 秒）
// 所有部件以 x=79.5 严格轴对称：杆 2px 居中，灯 6x6 正压杆上（不偏左右）
// 机器人占 0..62 区上中部（光学居中略上提），提示语放底部信息条（与数据页页脚同款）
void drawIdle(unsigned long t, const char* msg) {
  canvas->fillScreen(COL_BG);

  canvas->fillRect(79, 18, 2, 5, COL_GREY);               // 天线杆（2px 宽，中心 79.5）
  if ((t % 900) < 450) canvas->fillRect(77, 12, 6, 6, COL_LAMP);  // 天线红灯闪烁
  canvas->drawRect(60, 23, 40, 26, COL_GREY);             // 方脑袋（60..99, 23..48）

  bool blink = ((t + 700) % 2400) < 160;
  if (blink) {
    canvas->fillRect(68, 32, 7, 2, COL_EYE);              // 眨眼：两条横线
    canvas->fillRect(85, 32, 7, 2, COL_EYE);
  } else {
    canvas->fillRect(69, 30, 6, 6, COL_EYE);              // 睁眼：方块瞳孔
    canvas->fillRect(85, 30, 6, 6, COL_EYE);
  }
  canvas->fillRect(73, 42, 14, 2, COL_GREY);              // 嘴

  canvas->fillRect(0, 59, 160, 21, COL_FOOTBG);           // 底部信息条铺满到底边（裁切部分为纯色）
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  canvas->setTextColor(COL_WHITE);
  centerTextIn(msg, 0, 160, 57, 18);                      // 文字按可见底边(≈77)上下居中
  canvas->flush();
}
