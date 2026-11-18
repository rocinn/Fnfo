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
 *    "uptime":830379,"rx":7852,"tx":42560,"ts":1789830666,"online":true,"uiType":"card"}
 *
 * 屏幕布局（default，IP 为视觉主体，居中大字）:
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
 *   - uiType 决定数据显示界面：default 经典三段式（缺省）/ card 分区卡片式
 *     （反白顶条放 IP，中部 CPU / 内存左右分区，反白页脚放运行时间）；
 *     字段缺失或非法值一律按 default 处理，收到新值即时切换
 *   - 无数据/离线时显示静态提示文字；超过 3 秒未收到合法 JSON 判定离线，恢复后自动切回
 */

#include <ArduinoJson.h>
#include <U8g2lib.h>
#include <Wire.h>

// C3 Super Mini 板载丝印 SDA=8 / SCL=9；经典 ESP32 Dev Board 为 SDA=21 / SCL=22
#define OLED_SDA 8
#define OLED_SCL 9

U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R0, U8X8_PIN_NONE);

String ip = "--", upStr = "--", cpuS = "--", memS = "--";
String uiType = "default";                    // 数据显示界面，由串口 JSON 的 uiType 字段控制
bool online = false;
unsigned long lastRx = 0;                     // 上次收到数据的时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）

void setup() {
  Serial.begin(115200);
  Serial.println("[fnos-display] boot ok");   // 串口可见此行 = 固件已跑起来，方便远程排障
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

  uiType = doc["uiType"] | "default";   // 数据界面样式；缺失/非法值回退经典布局
  if (uiType != "card") uiType = "default";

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

  if (uiType == "card") drawCard(); else drawClassic();
  display.sendBuffer();
}

// uiType=default：经典三段式（IP 大字居中，与旧版主固件一致）
void drawClassic() {
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  centerText("CPU " + cpuS + "  内存 " + memS, 12);
  display.drawHLine(6, 20, 116);                 // 与上方文字留出明显间隙

  display.setFont(u8g2_font_9x15B_tf);           // IP 大字（13 字符 ×9px=117px，恰好放下）
  centerText(ip, 35);
  display.drawHLine(6, 46, 116);

  display.setFont(u8g2_font_wqy12_t_gb2312a);
  centerText("已运行 " + upStr, 59);
}

// uiType=card：分区卡片式（单色版移植彩屏 robot_card 设计——
// 反白顶条放 IP，卡片框内 CPU / 内存左右分区、标签左上数值右下，反白页脚放运行时间）
void drawCard() {
  // 顶条（0..16）：反白横条，黑字 IP
  display.setFont(u8g2_font_9x15B_tf);
  display.drawBox(0, 0, 128, 17);
  display.setDrawColor(0);                       // 黑字压白底
  centerText(ip, 13);
  display.setDrawColor(1);

  // 中区（20..45）：卡片框内左右分区，中缝分隔线
  display.drawFrame(4, 20, 120, 26);
  display.drawVLine(64, 24, 18);
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  display.setCursor(10, 31);  display.print("CPU");
  display.setCursor(74, 31);  display.print("内存");
  display.setFont(u8g2_font_9x15B_tf);
  display.setCursor(58 - display.getUTF8Width(cpuS.c_str()), 42);   display.print(cpuS);
  display.setCursor(122 - display.getUTF8Width(memS.c_str()), 42);  display.print(memS);

  // 页脚（49..63）：反白横条，黑字运行时间
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  display.drawBox(0, 49, 128, 15);
  display.setDrawColor(0);
  centerText("已运行 " + upStr, 60);
  display.setDrawColor(1);
}

void showMsg(const char* msg) {
  display.clearBuffer();
  display.setFont(u8g2_font_wqy12_t_gb2312a);
  int y = (64 + display.getAscent() - display.getDescent()) / 2;   // 垂直居中
  centerText(msg, y);
  display.sendBuffer();
}
