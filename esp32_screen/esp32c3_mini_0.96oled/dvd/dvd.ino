/*
 * fnOS 状态显示屏 —— 等待动画变体 4：DVD 弹跳文字
 * 与主固件 ESP32_display.ino 唯一差异：无数据等待/离线时整行文字满屏弹跳
 *
 * 硬件接线（OLED -> ESP32-C3 Super Mini）:
 *   GND -> GND
 *   VCC -> 3V3
 *   SCL -> GPIO9
 *   SDA -> GPIO8
 *
 * 烧录注意: 开发板选 ESP32C3 Dev Module，USB CDC On Boot 必须 Enabled，
 *           否则 Serial 走 UART0，收不到 NAS 数据。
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

// DVD 弹跳状态
int dvdX = 28, dvdY = 20;                     // 文本框左上角
int dvdVx = 2, dvdVy = 2;                     // 每帧位移（px）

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

// 以当前字体水平居中打印（y 为基线）；中文必须用 getUTF8Width，getStrWidth 不解码 UTF-8
void centerText(String s, int y) {
  int x = (128 - display.getUTF8Width(s.c_str())) / 2;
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

  display.setFont(u8g2_font_wqy12_t_gb2312a);
  centerText("CPU " + cpuS + "  内存 " + memS, 12);
  display.drawHLine(6, 16, 116);

  display.setFont(u8g2_font_9x15B_tf);           // IP 大字（13 字符 ×9px=117px，恰好放下）
  centerText(ip, 35);
  display.drawHLine(6, 45, 116);

  display.setFont(u8g2_font_wqy12_t_gb2312a);
  centerText("已运行 " + upStr, 59);
  display.sendBuffer();
}

// ---- 变体 4：DVD 弹跳文字 ------------------------------------------------
void drawIdle(unsigned long t, const char* msg) {
  display.clearBuffer();
  display.setFont(u8g2_font_wqy12_t_gb2312a);

  int w = display.getUTF8Width(msg);         // 文本实际宽度
  int maxX = 128 - w;  if (maxX < 0) maxX = 0;
  int maxY = 64 - 14;  if (maxY < 0) maxY = 0;   // 14 = 12px 字高 + 下延余量

  dvdX += dvdVx;
  dvdY += dvdVy;
  if (dvdX <= 0 || dvdX >= maxX) { dvdVx = -dvdVx; dvdX = constrain(dvdX, 0, maxX); }
  if (dvdY <= 0 || dvdY >= maxY) { dvdVy = -dvdVy; dvdY = constrain(dvdY, 0, maxY); }

  display.setCursor(dvdX, dvdY + 12);
  display.print(msg);
  display.sendBuffer();
}
