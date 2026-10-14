/*
 * fnOS 状态显示屏 —— ESP32-C3 Super Mini + 0.96寸 I2C OLED (128x64)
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
 * 数据输入: USB 串口 115200，NAS 上桥脚本每 1 秒推送一行 JSON:
 *   {"ip":"...","port":5666,"cpu":4.3,"mem":16.0,"cputemp":43,
 *    "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true}
 *
 * 屏幕布局（IP 为视觉主体，居中大字）:
 *     CPU 4%   内存 16%
 *   ────────────────────
 *     192.168.5.135      <- 9x15 粗体居中
 *   ────────────────────
 *     已运行 9天14时
 *
 * 依赖库（库管理器安装）:
 *   - U8g2  by oliver  （中文字体 u8g2_font_wqy12_t_gb2312a）
 *   - ArduinoJson  by Benoit Blanchon  （7.x）
 *
 * 行为:
 *   - 只显示 IP / CPU / 内存 / 运行时间；协议其余字段（温度/网速/时间戳）不显示
 *   - 超过 3 秒未收到合法 JSON 显示离线提示，恢复后自动切回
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
unsigned long lastRx = 0;                     // 上次收到数据的时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）

void setup() {
  Serial.begin(115200);
  Wire.begin(OLED_SDA, OLED_SCL);
  display.begin();
  display.enableUTF8Print();
  showMsg("等待NAS数据");
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 2) parseLine(line);
  }

  // 超过3秒没收到数据 -> 显示离线（只切换一次，不重复刷屏）
  if (online && millis() - lastRx > OFFLINE_MS) {
    online = false;
    draw();
  }
}

void parseLine(String line) {
  JsonDocument doc;
  if (deserializeJson(doc, line)) return;

  lastRx = millis();               // 解析成功即视为心跳

  online = doc["online"] | false;
  if (!online) { draw(); return; }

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

  if (!online) {
    display.setFont(u8g2_font_wqy12_t_gb2312a);   // 12px 中文字体
    centerText("NAS离线，重连中...", 35);
    display.sendBuffer();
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

void showMsg(const char* msg) {
  display.clearBuffer();
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  int y = (64 + display.getAscent() - display.getDescent()) / 2;   // 垂直居中
  centerText(msg, y);
  display.sendBuffer();
}
