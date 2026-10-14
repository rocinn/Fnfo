/*
 * fnOS 状态显示屏 —— 组合变体：机器人等待动画 + 分区卡片数据页
 * 等待/离线：像素小机器人（天线灯闪 + 眨眼）
 * 数据页：IP 框形置顶（视觉主体），CPU / 内存 左右分区大数字，底部反白页脚放运行时间
 *
 * 硬件接线（OLED -> ESP32-C3 Super Mini）:
 *   GND -> GND
 *   VCC -> 3V3
 *   SCL -> GPIO9
 *   SDA -> GPIO8
 *
 * 烧录注意: 开发板选 ESP32C3 Dev Module，USB CDC On Boot 必须 Enabled
 *          （新 sketch 文件夹的板卡设置是独立的，烧前务必检查这一项！），
 *          否则 Serial 走 UART0，收不到 NAS 数据。
 *
 * 依赖库: U8g2 (by oliver)、ArduinoJson 7.x (by Benoit Blanchon)
 */

#include <ArduinoJson.h>
#include <U8g2lib.h>
#include <Wire.h>

// C3 Super Mini 板载丝印 SDA=8 / SCL=9；经典 ESP32 Dev Board 为 SDA=21 / SCL=22
#define OLED_SDA 8
#define OLED_SCL 9

U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R0, U8X8_PIN_NONE);

String ip = "--", upStr = "--", cpuS = "--", memS = "--";
bool online = false;
bool everOnline = false;                      // 是否收到过数据（区分"等待"与"离线"）
unsigned long lastRx = 0;                     // 上次收到数据的时刻
unsigned long lastFrame = 0;                  // 上次动画帧时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）
const unsigned long FRAME_MS = 50;            // 动画帧间隔（毫秒）

void setup() {
  Serial.begin(115200);
  Wire.begin(OLED_SDA, OLED_SCL);
  display.begin();
  display.enableUTF8Print();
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

  ip   = doc["ip"].as<String>();
  cpuS = String(doc["cpu"].as<float>(), 0) + "%";
  memS = String(doc["mem"].as<float>(), 0) + "%";

  long up = doc["uptime"].as<long>();
  int d = up / 86400, h = up % 86400 / 3600, m = up % 3600 / 60;
  upStr = d ? String(d) + "天" + String(h) + "时" : String(h) + "时" + String(m) + "分";

  draw();
}

// 在 [x0, x0+w) 区间内以当前字体水平居中打印（y 为基线）
// 中文必须用 getUTF8Width，getStrWidth 不解码 UTF-8
void centerTextIn(String s, int x0, int w, int y) {
  int x = x0 + (w - display.getUTF8Width(s.c_str())) / 2;
  if (x < x0) x = x0;
  display.setCursor(x, y);
  display.print(s);
}

// 右对齐打印（当前字体，xEnd 为右边界，y 为基线）
void printRightAnchored(String s, int xEnd, int y) {
  int x = xEnd - display.getUTF8Width(s.c_str());
  if (x < 0) x = 0;
  display.setCursor(x, y);
  display.print(s);
}

void draw() {
  display.clearBuffer();

  if (!online) {                            // 数据在线时的瞬时状态由 loop 的动画接管
    drawIdle(millis(), everOnline ? "NAS离线，重连中" : "等待NAS数据");
    return;
  }

  // ---- 顶部：IP 框形置顶（框高 21px；宽度自适应字号） ----
  display.drawFrame(0, 0, 128, 21);
  display.setFont(u8g2_font_9x15B_tf);
  if (display.getUTF8Width(ip.c_str()) > 124)    // 最长 IPv4=15 字符需 135px 放不下大字
    display.setFont(u8g2_font_7x14B_tf);         // 自动降号：7x14B 15 字符=105px 稳放下
  int a = display.getAscent(), d = display.getDescent();
  centerTextIn(ip, 0, 128, (21 + a - d) / 2 - 2);  // -2：数字无下降部，光学上移修正

  // ---- 中部：左右分区单行（小标签+中号数字共用基线） ----
  display.drawVLine(64, 23, 26);                 // 竖分隔线
  display.setFont(u8g2_font_7x14B_tf);           // 数值用中号粗体（9x15B 偏大）
  int va = display.getAscent(), vd = display.getDescent();
  int base = 22 + (28 + va - vd) / 2;            // 中区(22..49)内按数值度量垂直居中

  display.setFont(u8g2_font_wqy12_t_gb2312a);
  display.setCursor(6, base);  display.print("CPU");
  display.setCursor(70, base); display.print("内存");   // 离中线分隔线留 6px

  display.setFont(u8g2_font_7x14B_tf);
  printRightAnchored(cpuS, 58, base);
  printRightAnchored(memS, 124, base);

  // ---- 底部：反白页脚放运行时间 ----
  display.drawBox(0, 50, 128, 14);
  display.setDrawColor(0);                       // 反白：黑字打在白带上
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  a = display.getAscent(); d = display.getDescent();
  centerTextIn("已运行 " + upStr, 0, 128, 50 + (14 + a - d) / 2);
  display.setDrawColor(1);
  display.sendBuffer();
}

// ---- 等待动画：像素小机器人 ----------------------------------------------
// 天线灯 0.9 秒周期闪烁（3x3 对杆严格对称）；眼睛每 2.4 秒眨 160ms（相位错开 0.7 秒）
void drawIdle(unsigned long t, const char* msg) {
  display.clearBuffer();

  display.drawLine(64, 8, 64, 13);                        // 天线杆
  if ((t % 900) < 450) display.drawBox(63, 5, 3, 3);     // 天线灯闪烁
  display.drawFrame(48, 13, 32, 22);                      // 方脑袋

  bool blink = ((t + 700) % 2400) < 160;
  if (blink) {
    display.drawBox(55, 19, 5, 1);                        // 眨眼：两条横线
    display.drawBox(68, 19, 5, 1);
  } else {
    display.drawBox(56, 17, 4, 4);                        // 睁眼：方块瞳孔
    display.drawBox(68, 17, 4, 4);
  }
  display.drawBox(58, 29, 12, 1);                         // 嘴

  display.setFont(u8g2_font_wqy12_t_gb2312a);
  centerTextIn(msg, 0, 128, 57);
  display.sendBuffer();
}
