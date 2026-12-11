/*
 * Fnfo 状态显示屏 2.2.3 —— 机器人等待动画 + 分区卡片数据页 + 双通道推送（串口 / 蓝牙）
 * 屏幕：0.96 寸 TFT ST7735S，80x160（横向使用 160x80），4 线 SPI，8 针
 * 等待/离线：像素小机器人（天线红灯闪 + 眨眼）；数据页布局沿用 1.x ESP32_display_robot_card
 * 2.2.1 省电：CPU 80MHz + loop 节流 + 动画按需重绘（画面效果不变，整板电流 ~110mA → ~60mA 级）
 * 2.2.2 界面：移除「NAS离线，重连中」页（不直观），无数据时统一显示顶栏广播名界面
 *   （FNFO_ + 蓝牙地址后缀，方便与主机端扫描列表对照选定）
 * 2.2.3 界面：页脚改左右两半——左侧显示 NAS 推送的设备名称（name 字段，主机名），
 *   右侧运行时间（去掉「已运行」前缀）；页脚蓝牙地址后缀移除，等待页顶栏仍显示广播名
 *
 * 2.1 数据通道（相对 2.0 移除全部 Wi-Fi/配网逻辑）：
 *   - 串口（第 1 通道，默认）：每行一条 JSON，115200，插上 USB 即始终可用
 *   - 蓝牙 BLE（第 2 通道）：raw protocomm GATT 服务（乐鑫 Security 1 加密），
 *     通过 "fnfo-push" 自定义端点接收加密 JSON。BLE 只用于数据传输，
 *     不再承担 Wi-Fi 配网；设备广播名唯一（FNFO_ + 蓝牙 MAC 末 4 位，见 FNFO_BLE_PREFIX），
 *     PoP 见下方 FNFO_POP
 *   - 多通道数据优先级：串口(0) > 蓝牙(1)——高优先级通道 3 秒内有数据 = 活跃，
 *     期间忽略低优先级数据；高优先级停止 3 秒后低优先级自动接管（故障自动转移）
 *
 * GATT 端点（特征值 UUID16 与 2.0 配网管理器分配保持一致，客户端无需改动）：
 *   prov-session = FF51（Security 1 会话握手，protocomm 内置处理）
 *   proto-ver    = FF53（协议版本，protocomm 内置处理）
 *   fnfo-push    = FF54（加密 JSON 推送，本固件自定义端点）
 *   服务 UUID：FNFO_SERVICE_UUID_TEXT（自定义 128-bit，NAS 侧按该值过滤扫描）
 *
 * 串口命令通道（诊断用，每行一条 JSON，115200）：
 *   {"cmd":"status"}
 *       → 回报固件版本 / 通道状态 / heap 等（{"ok":true,...} 单行 JSON）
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
 *          Partition Scheme 需选 Huge APP (3MB)，为常驻 BLE 推送服务预留空间，
 *          Flash Size 4MB，Core Debug Level: None。
 *
 * 依赖库:
 *   GFX Library for Arduino (by moononournation) —— ST7735 彩屏驱动 + Canvas 帧缓冲
 *   U8g2 (by oliver)                            —— 仅取其中文字库数据（wqy/数字字体）
 *   ArduinoJson 7.x (by Benoit Blanchon)
 *   protocomm（esp32 core 3.x 内置 IDF 组件，含 BLE 传输与 Security 1）
 *
 * 安全约定：本文件任何位置不打印推送负载与 PoP。
 */

#include <U8g2lib.h>                    // 只用字体数据；Arduino_GFX 探测到它会自动开启 U8g2 字体支持
#include <Arduino_GFX_Library.h>
#include <ArduinoJson.h>
#include <esp_mac.h>                    // esp_read_mac：取蓝牙 MAC 生成唯一广播名
#include <protocomm.h>
#include <protocomm_ble.h>
#include <protocomm_security1.h>
#include <esp_event.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

// ---- 配置宏（按需修改后重新烧录）----
#define FNFO_FW_VERSION   "2.2.3"
// BLE 广播名前缀（≤29 字符约束见 protocomm_ble.h MAX_BLE_DEVNAME_LEN）：运行期拼接
// 蓝牙 MAC 末 2 字节 hex 生成唯一广播名（如 FNFO_3A7F），多台设备可区分——屏幕顶栏
// 显示同一名字，主机端扫描后按名/MAC 在下拉列表选定（2.2.5 起主机端不自动发现）
#define FNFO_BLE_PREFIX   "FNFO_"
// protocomm Security 1 PoP：编译期固定，与 NAS 端 ble_worker.py 的 FNFO_POP 一致；
// 仅用于确认「连接者能物理看到设备」，不是秘密（乐鑫 Security 1 限制：≤64 字符可见 ASCII）
#define FNFO_POP          "fnfo2026"
// proto-ver 端点返回的版本串（乐鑫 esp_prov 工具兼容；推送客户端不校验）
#define FNFO_PROTO_VER    "v2.1"
// 自定义 128-bit Service UUID（避免与乐鑫官方示例广播混淆）；NAS 侧按该值过滤扫描
#define FNFO_SERVICE_UUID_TEXT "7c9e4f10-6b52-4f0e-9f31-2d7a64f0b821"

// 传输字节序的字节数组（与上方字符串表示同一 UUID，2.0 真机验收时核对过广播过滤）
uint8_t fnfoServiceUuid[16] = {
  0x21, 0xb8, 0xf0, 0x64, 0x7a, 0x2d, 0x31, 0x9f,
  0x0e, 0x4f, 0x52, 0x6b, 0x10, 0x4f, 0x9e, 0x7c
};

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

// ---- 显示状态（沿用 1.x 语义）----
String ip = "--", upStr = "--", cpuS = "--", memS = "--";
String uiType = "card";                       // 数据显示界面，由 JSON 的 uiType 字段控制（彩屏默认卡片布局）
String devName = "--";                        // 设备名称：NAS 推送的 name 字段（主机名），页脚左侧显示
bool online = false;
unsigned long lastRx = 0;                     // 上次收到数据的时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）
uint8_t lastAnimState = 0xFF;                 // 上次绘制的动画状态键（按需重绘：键不变不刷屏）

// ---- 双通道数据优先级：串口(0) > 蓝牙(1) ----
// 高优先级通道 3 秒内有数据 = "活跃"，期间忽略低优先级通道的数据；
// 高优先级通道停止推送 3 秒后（拔线/断连/关开关），低优先级通道自动接管（故障自动转移）
unsigned long lastRxSerial = 0, lastRxBle = 0;
const unsigned long CHANNEL_FRESH_MS = 3000;

bool channelFresh(unsigned long last) {
  return last != 0 && (millis() - last) < CHANNEL_FRESH_MS;
}

JsonDocument jsonDoc;                         // 串口/BLE 共用的单一 JSON 文档（避免重复分配）

// ---- BLE 推送服务（raw protocomm：无配网管理器、不触碰 Wi-Fi）----
// protocomm_ble 内部经 simple_ble 完成 BT 控制器与 Bluedroid 初始化，
// 与 2.0 配网管理器共用同一条 GATT/Security 1 代码路径。
bool blePushStarted = false;
static protocomm_t *blePc = nullptr;
static unsigned long blePushRetryAt = 0;
volatile bool blePushReady = false;
char pushBuf[1400];
size_t pushLen = 0;
SemaphoreHandle_t pushMutex = nullptr;

char fnfoBleName[12];                         // 运行期广播名 "FNFO_XXXX"（setup 里按蓝牙 MAC 生成）
volatile bool bleConnected = false;           // 蓝牙 GATT 连接状态（事件回调维护，绘制代码只读）

static esp_err_t pushEndpointHandler(uint32_t session_id, const uint8_t *inbuf,
                                     ssize_t inlen, uint8_t **outbuf, ssize_t *outlen,
                                     void *priv_data) {
  bool accepted = false;
  // 每次 custom_data_request 都是一条完整的换行结尾 JSON；protocomm 已负责解密，
  // 不把不同会话/请求的片段拼接起来，避免断线后的半包污染下一条状态。
  if (inbuf && inlen > 1 && (size_t)inlen < sizeof(pushBuf) && inbuf[inlen - 1] == '\n') {
    xSemaphoreTake(pushMutex, portMAX_DELAY);
    memcpy(pushBuf, inbuf, inlen);
    pushLen = (size_t)inlen;
    blePushReady = true;
    accepted = true;
    xSemaphoreGive(pushMutex);
  }
  static const char okResp[] = "{\"ok\":true}";
  static const char badResp[] = "{\"ok\":false,\"error\":\"bad_payload\"}";
  const char *resp = accepted ? okResp : badResp;
  size_t respLen = strlen(resp);
  *outbuf = (uint8_t *)malloc(respLen + 1);
  if (*outbuf) {
    memcpy(*outbuf, resp, respLen + 1);
    *outlen = respLen;
  } else {
    *outlen = 0;
  }
  return ESP_OK;
}

// protocomm BLE 传输在主机 GATT 连上/断开时向默认事件循环投递事件
// （protocomm_ble.h 的 PROTOCOMM_TRANSPORT_BLE_EVENT）；仅翻转状态位，
// 屏幕绘制在 loop 线程读取，不做任何耗时操作。
static void bleProtoEvtHandler(void *arg, esp_event_base_t base, int32_t id, void *data) {
  if (id == PROTOCOMM_TRANSPORT_BLE_CONNECTED) bleConnected = true;
  else if (id == PROTOCOMM_TRANSPORT_BLE_DISCONNECTED) bleConnected = false;
}

void startBlePush() {
  if (blePushStarted) return;
  if (blePc) {                                // 上次启动失败遗留的半初始化实例
    protocomm_delete(blePc);
    blePc = nullptr;
  }
  blePc = protocomm_new();
  if (!blePc) {
    Serial.println("[fnfo] protocomm_new failed");
    return;
  }

  // 特征值 UUID16 与 2.0 配网管理器分配保持一致（prov-session=FF51 / proto-ver=FF53 /
  // fnfo-push=FF54）；名称必须在 nu_lookup 中，处理函数在 BLE 服务启动后绑定。
  static protocomm_ble_name_uuid_t nuLookup[] = {
    { "prov-session", 0xFF51 },
    { "proto-ver",    0xFF53 },
    { "fnfo-push",    0xFF54 },
  };
  protocomm_ble_config_t bleCfg = {};
  strlcpy(bleCfg.device_name, fnfoBleName, sizeof(bleCfg.device_name));
  memcpy(bleCfg.service_uuid, fnfoServiceUuid, sizeof(bleCfg.service_uuid));
  bleCfg.nu_lookup = nuLookup;
  bleCfg.nu_lookup_count = sizeof(nuLookup) / sizeof(nuLookup[0]);

  esp_err_t err = protocomm_ble_start(blePc, &bleCfg);
  if (err != ESP_OK) {
    Serial.printf("[fnfo] protocomm_ble_start failed: %d\n", err);
    protocomm_delete(blePc);
    blePc = nullptr;
    return;
  }
  // PoP 参数必须静态存储：protocomm.h 要求 sec_params 指针在安全会话存续期间持续有效，
  // 栈上变量在函数返回后即失效，客户端握手时读到的是覆写后的垃圾内存（实测握手即崩溃重启）。
  static protocomm_security1_params_t pop;
  pop.data = (const uint8_t *)FNFO_POP;
  pop.len = (uint16_t)strlen(FNFO_POP);
  if (protocomm_set_version(blePc, "proto-ver", FNFO_PROTO_VER) != ESP_OK
      || protocomm_set_security(blePc, "prov-session", &protocomm_security1, &pop) != ESP_OK
      || protocomm_add_endpoint(blePc, "fnfo-push", pushEndpointHandler, NULL) != ESP_OK) {
    Serial.println("[fnfo] protocomm endpoint setup failed");
    protocomm_ble_stop(blePc);
    protocomm_delete(blePc);
    blePc = nullptr;
    return;
  }
  blePushStarted = true;
  Serial.printf("[fnfo] BLE push service ready (%s)\n", fnfoBleName);
}

void applyJson(JsonDocument& doc, uint8_t channel);
void parseLine(String line);
void drawIdleForState();
uint8_t animStateKey();
void drawIdleIfChanged();
void drawIdle(unsigned long t, const char* msg);
void drawIdleBody(unsigned long t, const char* msg);
void draw();
void drawCardData();
void drawClassicData();
int textWidthOf(const String& s);
String fitTextW(const String& s, int maxW);
void drawFooterSplit(const String& name, const String& up, int y0);
void centerTextIn(String s, int x0, int w, int y0, int h);

void setup() {
  setCpuFrequencyMhz(80);                     // 省电：BLE / USB CDC / APB(80MHz) 与 SPI 40MHz 均不受 CPU 降频影响
  Serial.begin(115200);
  Serial.println("[fnfo-2.1] boot");
  gfx->begin(40000000);
  canvas->begin();                            // 分配 160x80 帧缓冲（约 25KB）
  canvas->setUTF8Print(true);                 // 中文按 UTF-8 解码（库默认关闭）
  drawIdle(0, "启动中");

  pushMutex = xSemaphoreCreateMutex();
  // protocomm_ble / security1 通过 IDF 默认事件循环投递配对、会话与断开事件；
  // 旧固件里该循环由 WiFi/配网库隐式创建，纯 BLE 固件必须自行创建，
  // 否则事件投递失败、protocomm 内部状态机失灵导致握手期间随机断连。
  esp_event_loop_create_default();
  // 蓝牙连接指示：主机 GATT 连上/断开时翻转 bleConnected（见 bleProtoEvtHandler）
  esp_event_handler_register(PROTOCOMM_TRANSPORT_BLE_EVENT, ESP_EVENT_ANY_ID,
                             bleProtoEvtHandler, NULL);
  // 唯一广播名：FNFO_ + 蓝牙 MAC 末 2 字节 hex，屏幕顶栏与主机扫描列表按此对照
  uint8_t btMac[6] = {0};
  esp_read_mac(btMac, ESP_MAC_BT);
  snprintf(fnfoBleName, sizeof(fnfoBleName), FNFO_BLE_PREFIX "%02X%02X", btMac[4], btMac[5]);
  startBlePush();                             // BLE 数据服务（无 Wi-Fi，独占射频，无需延迟）
  blePushRetryAt = millis() + 3000;           // 启动失败时由 loop 定期重试
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length() > 2) parseLine(line);
  }

  // BLE 服务启动失败时定期重试（蓝牙栈暂忙等瞬态场景）
  if (!blePushStarted && millis() >= blePushRetryAt) {
    blePushRetryAt = millis() + 3000;
    startBlePush();
  }

  if (online && millis() - lastRx > OFFLINE_MS) online = false;

  // 无数据时按需播放状态动画：状态键（灯相位/眨眼/文案/布局）变化才整帧重绘
  if (!online) drawIdleIfChanged();

  // ---- BLE 通道数据消费（GATT 写入累积完成 → 蓝牙优先级通道） ----
  if (blePushReady) {
    xSemaphoreTake(pushMutex, portMAX_DELAY);
    static char bleLine[1400];
    size_t n = pushLen;
    memcpy(bleLine, pushBuf, n);
    pushLen = 0;
    blePushReady = false;
    xSemaphoreGive(pushMutex);
    bleLine[n] = 0;
    jsonDoc.clear();
    if (deserializeJson(jsonDoc, bleLine, n) == DeserializationError::Ok) {
      applyJson(jsonDoc, 1);                  // 蓝牙通道（优先级：串口 > 蓝牙）
    }
  }

  // 节流空闲循环：loop 原本全速忙转（CPU 常驻 ~40mA），让出 CPU 后整板功耗降 ~30mA
  delay(10);
}

// ---------------------------------------------------------------- JSON 解析：串口与 BLE 共用
void applyJson(JsonDocument& doc, uint8_t channel) {
  // 通道优先级：串口(0) > 蓝牙(1)。高优先级通道活跃时忽略低优先级数据，
  // 低优先级通道仍记录到达时间（用于接管判定）
  if (channel == 1 && channelFresh(lastRxSerial)) { lastRxBle = millis(); return; }
  if (channel == 0) lastRxSerial = millis();
  else lastRxBle = millis();

  lastRx = millis();                          // 解析成功即视为心跳
  online = doc["online"] | false;
  if (!online) { draw(); return; }

  uiType = doc["uiType"] | "card";            // 数据界面样式；缺失/非法值回退卡片布局
  if (uiType != "default") uiType = "card";
  devName = doc["name"] | "--";               // 设备名称（NAS 主机名）；旧版桥无此字段时保持 --

  ip   = doc["ip"].as<String>();
  cpuS = String(doc["cpu"].as<float>(), 0) + "%";
  memS = String(doc["mem"].as<float>(), 0) + "%";

  long up = doc["uptime"].as<long>();
  int d = up / 86400, h = up % 86400 / 3600, m = up % 3600 / 60;
  upStr = d ? String(d) + "天" + String(h) + "时" : String(h) + "时" + String(m) + "分";

  draw();
}

void parseLine(String line) {
  jsonDoc.clear();
  if (deserializeJson(jsonDoc, line)) return;

  // 串口诊断命令通道（设备插在 NAS USB 上即物理接入）
  const char *cmd = jsonDoc["cmd"] | "";
  if (strcmp(cmd, "status") == 0) {
    JsonDocument st;
    st["ok"] = true;
    st["fw"] = FNFO_FW_VERSION;
    st["ble_ready"] = blePushStarted;
    st["ble_name"] = fnfoBleName;
    st["free_heap"] = ESP.getFreeHeap();
    st["last_rx_ms"] = lastRx ? millis() - lastRx : 0;
    st["last_serial_rx_ms"] = lastRxSerial ? millis() - lastRxSerial : 0;
    st["last_ble_rx_ms"] = lastRxBle ? millis() - lastRxBle : 0;
    serializeJson(st, Serial);
    Serial.println();
    return;
  }

  applyJson(jsonDoc, 0);                       // 串口通道（最高优先级）
}

// ---------------------------------------------------------------- 显示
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
    drawIdleIfChanged();                    // 离线页同样按需重绘（桥每秒推 online:false 时不再整帧重刷）
    return;
  }

  lastAnimState = 0xFF;                     // 数据页覆盖动画页：强制掉线后的首帧动画重绘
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
  drawFooterSplit(devName, upStr, 57);        // 左设备名称 / 右运行时间（2.2.3）
}

// uiType=default：经典三段式（OLED 版同款布局移植到 160x80——CPU/内存 → 大号居中 IP → 页脚左名称右时间）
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
  drawFooterSplit(devName, upStr, 58);        // 左设备名称 / 右运行时间（2.2.3）
}

// 文本宽度探针（当前字体；y=100 探针法与 centerTextIn 一致）
int textWidthOf(const String& s) {
  int16_t bx, by;
  uint16_t bw, bh;
  canvas->getTextBounds(s.c_str(), 0, 100, &bx, &by, &bw, &bh);
  return bw;
}

// UTF-8 按完整字符截断到 maxW 宽度内（逐字符回退再量宽，不切断多字节中文避免乱码）
String fitTextW(const String& s, int maxW) {
  if (textWidthOf(s) <= maxW) return s;
  String out = s;
  while (out.length() > 1) {
    int cut = (int)out.length() - 1;
    while (cut > 0 && (out[cut] & 0xC0) == 0x80) cut--;   // 回退到 UTF-8 首字节
    out.remove(cut);
    if (textWidthOf(out) <= maxW) break;
  }
  return out;
}

// 页脚左右两半（2.2.3）：左侧设备名称（NAS 推送 name 字段，过宽按整字截断），
// 右侧运行时间（去掉「已运行」前缀）；时间异常过宽时压缩名称，保证两段不重叠。
// 两段共用一条基线：纯 ASCII 与中英混合的墨迹框高度不同，若各自按自身墨迹居中
// 会上下错位；此处取两段墨迹框的并集在 18px 带内整体居中，再反推共同基线。
// 需在页脚字体（wqy14）与文字色已设置后调用；y0 与原 centerTextIn 页脚一致。
void drawFooterSplit(const String& name, const String& up, int y0) {
  int leftMax = 154 - 6 - textWidthOf(up) - 8; // 名称可用宽 = 总宽 - 右时间 - 两端边距 - 中缝间隙
  if (leftMax > 68) leftMax = 68;              // 左右各占一半：0..74 / 86..154
  if (leftMax < 12) leftMax = 12;
  String n = fitTextW(name, leftMax);
  int16_t bx, by;
  uint16_t bw, bh;
  canvas->getTextBounds(n.c_str(), 0, 100, &bx, &by, &bw, &bh);
  int nTop = 100 - by, nBot = by + (int)bh - 100;      // 名称墨迹在基线上/下方的距离
  canvas->getTextBounds(up.c_str(), 0, 100, &bx, &by, &bw, &bh);
  int uTop = 100 - by, uBot = by + (int)bh - 100;      // 时间墨迹在基线上/下方的距离
  int dTop = max(nTop, uTop), dBot = max(nBot, uBot);  // 并集墨迹框
  int base = y0 + (18 - (dTop + dBot)) / 2 + dTop;     // 整体居中后的共同基线
  int upW = bw;
  canvas->setCursor(6, base);
  canvas->print(n);
  canvas->setCursor(154 - upW, base);
  canvas->print(up);
}

// 动画状态键：天线灯相位 + 眨眼相位 + 等待页布局/文案相关状态位。
// 按需重绘：键不变就不整帧刷屏（原 20fps 全帧重绘 → 等效 ~3fps，视觉节奏不变，CPU/SPI 占用大降）
uint8_t animStateKey() {
  unsigned long t = millis();
  uint8_t key = ((t % 900) < 450) ? 1 : 0;    // 天线红灯相位（900ms 周期，亮 450ms）
  if (((t + 700) % 2400) < 160) key |= 2;     // 眨眼相位（2.4s 周期，闭眼 160ms）
  if (blePushStarted) key |= 8;               // 顶栏广播名布局
  if (bleConnected) key |= 16;                // 「蓝牙已连接」文案
  return key;
}

// 离线动画页按需重绘入口：状态键变化才真正整帧重绘
void drawIdleIfChanged() {
  uint8_t key = animStateKey();
  if (key == lastAnimState) return;
  lastAnimState = key;
  drawIdleForState();
}

// 无数据动画：蓝牙服务就绪即显示顶栏唯一广播名界面（含蓝牙地址后缀，掉线/等待共用——
// 2.2.2 移除「NAS离线，重连中」页：不直观，且与主机端扫描选定设备无关）；底部信息条
// 按 GATT 连接状态换文案。蓝牙栈异常未就绪时退回纯等待页（机器人本体与动画参数不变）
void drawIdleForState() {
  if (blePushStarted) {
    // 蓝牙服务就绪：顶栏显示唯一广播名（FNFO_+MAC 末 4 位），方便对照主机扫描到的设备；
    // 底部信息条按连接状态换文案——主机 GATT 连上即提示已连接
    canvas->fillScreen(COL_BG);
    canvas->fillRect(0, 0, 160, 16, COL_HEADBG);
    canvas->setFont(u8g2_font_wqy14_t_gb2312a);
    canvas->setTextColor(COL_WHITE);
    int16_t nx, ny;
    uint16_t nw, nh;
    canvas->getTextBounds(fnfoBleName, 0, 100, &nx, &ny, &nw, &nh);
    int nx0 = (160 - (int)nw) / 2;
    if (nx0 < 0) nx0 = 0;
    canvas->setCursor(nx0, 11);
    canvas->print(fnfoBleName);
    drawIdleBody(millis(), bleConnected ? "蓝牙已连接" : "等待NAS数据");
    return;
  }
  drawIdle(millis(), "等待NAS数据");
}

// ---- 等待动画：像素小机器人 ----------------------------------------------
// 天线红灯 0.9 秒周期闪烁；眼睛每 2.4 秒眨 160ms（相位错开 0.7 秒）
// 所有部件以 x=79.5 严格轴对称：杆 2px 居中，灯 6x6 正压杆上（不偏左右）
// 机器人占 0..62 区上中部（光学居中略上提），提示语放底部信息条（与数据页页脚同款）
void drawIdle(unsigned long t, const char* msg) {
  canvas->fillScreen(COL_BG);
  drawIdleBody(t, msg);
}

// 机器人本体 + 底部信息条（drawIdleForState 需要先叠画顶栏广播名时单独调用）
void drawIdleBody(unsigned long t, const char* msg) {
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
