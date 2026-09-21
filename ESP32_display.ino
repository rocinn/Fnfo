/*
 * fnOS 状态显示屏 —— ESP32 + 0.96寸 I2C OLED (128x64)
 *
 * 硬件接线（OLED -> ESP32 Dev Board）:
 *   GND -> GND
 *   VCC -> 3.3V
 *   SCL -> GPIO22
 *   SDA -> GPIO21
 *
 * 数据输入: USB 串口 115200，NAS 上桥脚本每 1 秒推送一行 JSON:
 *   {"ip":"...","port":5666,"cpu":4.3,"mem":16.0,"cputemp":43,
 *    "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true}
 *
 * 依赖库（库管理器安装）:
 *   - U8g2  by oliver  （中文字体 u8g2_font_wqy12_t_gb2312a）
 *   - ArduinoJson  by Benoit Blanchon  （7.x）
 *
 * 行为:
 *   - 超过 3 秒未收到合法 JSON 显示离线提示，恢复后自动切回
 *   - 时间戳自动 +8h 转北京时间
 */

#include <ArduinoJson.h>
#include <U8g2lib.h>
#include <Wire.h>

U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R0, U8X8_PIN_NONE);

String ip = "--", upStr = "--", cpuS = "--", memS = "--",
       rxS = "--", txS = "--", tmpS = "--", timeS = "--";
bool online = false;
unsigned long lastRx = 0;                     // 上次收到数据的时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）

void setup() {
  Serial.begin(115200);
  display.begin();
  display.enableUTF8Print();
  showMsg("等待NAS数据...");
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

// Unix时间戳(UTC) -> 北京时间 年月日时分秒
void tsToBJT(long ts, int &yy, int &mo, int &dd, int &hh, int &mi, int &ss) {
  long t = ts + 8 * 3600;
  ss = t % 60; t /= 60;
  mi = t % 60; t /= 60;
  hh = t % 24;
  long days = t / 24 + 719468;
  long era = (days >= 0 ? days : days - 146096) / 146097;
  unsigned long doe = days - era * 146097;
  unsigned long yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
  yy = yoe + era * 400;
  unsigned long doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
  unsigned long mp = (5 * doy + 2) / 153;
  dd = doy - (153 * mp + 2) / 5 + 1;
  mo = mp < 10 ? mp + 3 : mp - 9;
  if (mo <= 2) yy += 1;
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
  tmpS = doc["cputemp"].isNull() ? "--" : String(doc["cputemp"].as<int>()) + "C";

  long up = doc["uptime"].as<long>();
  int d = up / 86400, h = up % 86400 / 3600, m = up % 3600 / 60;
  upStr = d ? String(d) + "天" + String(h) + "时" : String(h) + "时" + String(m) + "分";

  rxS = fmtSpeed(doc["rx"].as<long>());
  txS = fmtSpeed(doc["tx"].as<long>());

  int yy, mo, dd, hh, mi, ss;
  tsToBJT(doc["ts"].as<long>(), yy, mo, dd, hh, mi, ss);
  char buf[20];
  sprintf(buf, "%04d-%02d-%02d %02d:%02d:%02d", yy, mo, dd, hh, mi, ss);
  timeS = buf;

  draw();
}

String fmtSpeed(long b) {
  if (b > 1048576) return String(b / 1048576.0, 1) + "MB/s";
  if (b > 1024)    return String(b / 1024) + "KB/s";
  return String(b) + "B/s";
}

void draw() {
  display.clearBuffer();
  display.setFont(u8g2_font_wqy12_t_gb2312a);   // 12px 中文字体

  if (!online) {
    display.setCursor(0, 28);
    display.print("NAS离线，重连中...");
    display.sendBuffer();
    return;
  }

  display.setCursor(0, 12); display.print(ip);
  display.setCursor(0, 25); display.print("CPU " + cpuS + "  内存 " + memS);
  display.setCursor(0, 38); display.print("运行 " + upStr + "  " + tmpS);
  display.setCursor(0, 51); display.print("下" + rxS + " 上" + txS);
  display.setCursor(0, 64); display.print(timeS);
  display.sendBuffer();
}

void showMsg(const char* msg) {
  display.clearBuffer();
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  display.setCursor(0, 14);
  display.print(msg);
  display.sendBuffer();
}
