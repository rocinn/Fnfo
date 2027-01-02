/*
 * Fnfo 状态显示屏 2.3.4 —— 机器人等待动画 + 多布局数据页 + 双通道推送（串口 / 蓝牙）
 * 屏幕：0.96 寸 TFT ST7735S，80x160（横向使用 160x80），4 线 SPI，8 针
 * 等待/离线：像素小机器人（天线红灯闪 + 眨眼）；数据页布局沿用 1.x ESP32_display_robot_card
 * 2.2.1 省电：CPU 80MHz + loop 节流 + 动画按需重绘（画面效果不变，整板电流 ~110mA → ~60mA 级）
 * 2.2.2 界面：移除「NAS离线，重连中」页（不直观），无数据时统一显示顶栏广播名界面
 *   （FNFO_ + 蓝牙地址后缀，方便与主机端扫描列表对照选定）
 * 2.2.3 界面：页脚改左右两半——左侧显示 NAS 推送的设备名称（name 字段，主机名），
 *   右侧运行时间（去掉「已运行」前缀）；页脚蓝牙地址后缀移除，等待页顶栏仍显示广播名
 * 2.3.0 界面：uiType 新增 bars（蓝顶 IP + CPU/内存进度条 + 温度/网速 + 设备名/运行时间页脚）
 *   与 dash（深色仪表盘：圆点 + 设备名 name + 时钟 + 双进度条 + 底部网速/IP，无「在线」字样）
 * 2.3.1 诊断：串口新增 {"cmd":"screenshot"}，回传画布当前像素（SCREENSHOT:25600\n + 25600B
 *   小端 RGB565 原始帧缓冲），供本机按真机实际像素核对布局
 *      排版校准：全部数据页改用 (0,35) 探针的精确墨迹框做左/右/居中对齐，避开库 getTextBounds
 *      初值（miny=79/maxy=0）导致的基线偏移；页脚文字统一收在可见安全区（墨迹底 ≤75），底部不贴边
 * 2.3.2 显示：新增 TFT_IPS（默认 true），数据页开启 INVON 修正 INVOFF 下颜色发灰/偏紫，
 *   card/bars 中区改纯白、dash 背景改纯黑、数据页中性灰去蓝味，与网页仿真一致
 * 2.3.3 修复：「等待NAS数据」待机页自动切回 INVOFF 极性并保留原 RGB 配色，
 *   修复 2.3.2 全局 INVON 导致待机页偏色的问题，待机显示效果与 2.3.1 完全一致
 * 2.3.4 界面：dash 右下角 IP 由点缀蓝改为中性亮白（COL_DASH_WHT），纯黑底上更清晰；
 *   default 顶行改为 CPU 居左、内存居右（与分隔线及页脚同对齐 x=6..153）
 * 2.3.5 配色：数据页 18 个颜色运行期可变，推送 JSON 新增可选 colors 字段（仅当前 uiType
 *   布局的 #RRGGBB 覆盖键值，逐键校验、非法回默认，每帧先恢复默认再叠加；status 命令
 *   回报 colors_set）。待机页顶栏改用固定常量 COL_IDLE_HEAD，观感与 2.3.4 及以前一致
 * 2.3.6 界面：状态页布局选择只标 1/2/3/4（不再显示布局中文名）；card（界面 2）配色
 *   槽位调整：移除「背景」，「文字」拆为只管顶栏/页脚的「顶栏页脚文字」与独立「中间」
 *   槽位（改文字不再连带中间色块），「div/label/cpu/mem」对应竖直中缝/CPU内存文字/CPU值/内存值
 * 2.3.7 界面：bars（界面 3）同思路调整：移除「背景」，「文字」只管顶栏/页脚并新增独立
 *   「中间」槽位（COL_BARS_TXT/COL_BARS_MID），「track」=进度条右半部分，「label」=CPU内存
 *   温度文字，「temp」=温度值（原 value），新增「net」=上传下载（箭头+上下行数值，COL_BARS_NET）
 * 2.3.8 界面：dash（界面 4）槽位调整：「accent」收窄为进度条颜色（COL_DASH_ACC 只画条），
 *   百分比数值独立「value」（COL_DASH_VAL），删除「sub」，拆出「label」=CPU/内存文字
 *   （COL_DASH_LBL）与「net」=上传/下载（COL_DASH_NET），「track」=进度条右半部分
 * 2.3.9 界面：新增 eva（界面 5，E 型号唯一参考布局 uiType="eva"）——紫罗兰顶栏 fnOS/时钟 + 翠绿 CPU
 *   18 段条 + 暖橙内存 18 段条 + 底部 IP（直接调用 ui_eva01_reference.h，与预览同源，无 SYS/SYNC OK 字样）；
 *   支持 7 槽 DIY 配色（bg/panel/purple/lime/orange/text/dim）
 * 2.3.9 串口修复：USB 串口 RX 队列在 Serial.begin 前由默认 256B 扩至 2048B，修复多槽 DIY 配色等 >256B
 *   JSON 行在刷屏期间溢出丢尾字节被整行丢弃的固有问题（HWCDC / TinyUSB CDC 通用）；TX 超时扩至 1000ms
 *   并在 screenshot 25KB 回传后 flush，修复 USB Serial-JTAG 下截图偶发短写/连环超时
 * 2.3.10 界面：新增 d1（界面 6，D1 内嵌小电视「蓝青复古电视 OSD」uiType="d1"）与 d2（界面 7，
 *   D2 外伸小电视「品牌粉信号电平台」uiType="d2"），直接调用共享规范头文件 ui_d1_tv.h / ui_d2_tv.h
 *   （与 d_tv_preview 同源生成），d1 支持 6 槽、d2 支持 7 槽 DIY 配色；旧固件收到 d1/d2 回退 card
 * 2.3.11 界面：eva（5）/ d1（6）/ d2（7）顶栏左侧写死的 fnOS 改为实时设备名（推送 name 字段 devName），
 *   超宽按 7x13B 墨迹自动整字截断并与右侧时钟保留 ≥8px 间隙（dash 4 本就用 devName）
 * 2.3.12 界面：eva（5）布局优化——CPU/内存标签加大（7x13B/WQY14）、数值上移、左右 18 段 3×7 细颗粒条、
 *   底部分割线下移至 y=56、底部 9x15B 适中字号 IP（无右端小方块）
 * 2.3.14 界面：default（1）/ card（2）/ bars（3）底部页脚文字行带对齐整个底部区域
 *   （分别为 57..79、59..79、65..79），文字在底部区域/色块内按墨迹上下居中（原行带偏上 1~2px）
 * 2.3.18 通道：fnfo-push（BLE）端点支持 {"cmd":"backlight","on":...,"level":...}，
 *   背光命令不进入遥测缓冲区/不触发 applyJson，在 loop 安全点执行 setBacklight 并即时返回确认 JSON
 * 2.3.17 调光：TFT_BL_PIN 默认 GPIO3，BLK 接 GPIO3 时用 5kHz LEDC PWM 按 level(0..100) 调背光亮度；
 *   命令扩展为 {"cmd":"backlight","on":true/false,"level":0..100}（level 可省略，沿用当前亮度）
 * 2.3.16 背光：新增串口命令 {"cmd":"backlight","on":true/false}（应答 {"ok":true,"backlight":...}），
 *   支持 exe 状态页背光开关；BLK 接 3V3 直供时用面板 DISPON/DISPOFF 熄/亮屏，也可定义 TFT_BL_PIN 驱动 GPIO
 * 2.3.15 界面：新增 tiga（界面 8，F 光之色带主题屏 uiType="tiga"）——赤红 CPU / 蓝紫 MEM 两条 19 段
 *   平直光带计量条（原 V 光带直接拉平，4×3 段块从中心向两侧展开点亮，屏幕内无蓝点）+ 顶行实时设备名/时钟 + 中央 10x20 大 IP
 *   + 底部温度与上下行网速条（直接调用共享规范头文件 ui_tiga.h，与 tiga_preview 同源生成），
 *   支持 6 槽 DIY 配色（bg/panel/red/purple/text/track）；旧固件收到 tiga 回退 card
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
 *   {"cmd":"screenshot"}
 *       → 回报 SCREENSHOT:25600 换行 + 160×80×2 字节小端 RGB565 画布帧缓冲（不刷屏、不改状态）
 *
 * 硬件接线（彩屏 8 针 -> ESP32-C3 Super Mini）:
 *   GND -> GND       VCC -> 3V3
 *   SCL -> GPIO9     SDA -> GPIO8      （与 OLED 版相同的两根线）
 *   RES -> GPIO10    DC  -> GPIO4      CS  -> GPIO5
 *   BLK -> GPIO3（2.3.17 起默认 PWM 调光/开关；若接 3V3 常亮需把 TFT_BL_PIN 改为 -1）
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
#include "ui_eva01_reference.h"           // E 型号唯一参考数据屏（与 eva_preview 共用同一绘制源码）
#include "ui_d1_tv.h"                     // D1 内嵌小电视主题数据屏（界面 6，与 d_tv_preview 同源）
#include "ui_d2_tv.h"                     // D2 外伸小电视主题数据屏（界面 7，与 d_tv_preview 同源）
#include "ui_tiga.h"                      // F 光之色带主题数据屏（界面 8，与 tiga_preview 同源）
#include "ui_r1_shanlan.h"                // R1 山岚专属数据屏「墨玉磁贴」（界面 9，uiType="r1"）
#include "ui_r2_fangtang.h"               // R2 方糖专属数据屏「硬糖暖白」（界面 10，uiType="r2"）
#include "ui_r3_tingsong.h"               // R3 听松专属数据屏「宣纸朱印」（界面 11，uiType="r3"）
#include <esp_mac.h>                    // esp_read_mac：取蓝牙 MAC 生成唯一广播名
#include <protocomm.h>
#include <protocomm_ble.h>
#include <protocomm_security1.h>
#include <esp_event.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

// ---- 配置宏（按需修改后重新烧录）----
#define FNFO_FW_VERSION   "2.3.19"
// dash 布局顶栏时钟时区偏移（秒）：推送 ts 为 UTC Unix 时间戳，默认东八区 UTC+8
#define FNFO_UTC_OFFSET_SEC (8L * 3600L)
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
// 屏 BLK（背光）接 GPIO3 时用 LEDC PWM 调亮度并支持开关（推荐，背光 LED 真正断电/调流）；
// 若 BLK 仍接 3V3 电源脚直供，可改回 -1（仅用面板 DISPON/DISPOFF 控制熄屏/亮屏，无法调 LED 亮度）
#define TFT_BL_PIN 3
#define TFT_BL_PWM_FREQ 5000
#define TFT_BL_PWM_RES  8

// ---- 面板参数 ----
#define TFT_COL_OFFSET 26               // 绿板 ST7735S 典型值，画面偏移时先调这里
#define TFT_ROW_OFFSET 1
#define TFT_IPS        true             // 0.96" ST7735S 80x160 需 true（INVON）才与仿真同色，false(INVOFF) 会发灰/偏紫
#define TFT_BGR        true             // 红蓝对调时改 false

// RGB565 主题色（与网页仿真 tftSim.ts 保持一致：中性灰去蓝味，card/bars 中区纯白，dash 纯黑底）
// 2.3.5：数据页 18 个颜色运行期可变——由推送 JSON 的 colors 字段按布局覆盖（见 UI_COLOR_KEYS），
// 缺省/非法/旧桥不发时保持下述默认值
#define COL565(r, g, b) ((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3))
uint16_t COL_BG     = COL565(12, 12, 12);       // 中性近黑底
uint16_t COL_HEADBG = COL565(28, 84, 187);      // 顶栏蓝
uint16_t COL_FOOTBG = COL565(46, 46, 46);       // 页脚中性深灰
uint16_t COL_WHITE  = COL565(255, 255, 255);    // 纯白（card/bars 中区底色与亮白文字）
uint16_t COL_GREY   = COL565(148, 148, 148);    // 分隔线/机器人轮廓中性灰
uint16_t COL_CPU    = COL565(28, 152, 84);     // CPU 绿（中区白底上用深绿保证对比）
uint16_t COL_MEM    = COL565(230, 120, 30);    // 内存橙（白底上同样加深）
uint16_t COL_LABEL  = COL565(102, 104, 108);   // 白底上的标签中性深灰
uint16_t COL_DIV    = COL565(216, 216, 216);   // 白底上的中缝分隔线
const uint16_t COL_EYE    = COL565(92, 216, 232);     // 机器人眼睛青
const uint16_t COL_LAMP   = COL565(255, 84, 84);      // 天线灯红
// bars 布局专用色
uint16_t COL_TRACK    = COL565(222, 222, 222);  // 白底上的中性浅灰进度条轨道
uint16_t COL_MEM_BAR  = COL565(15, 108, 189);   // bars 内存进度条蓝
uint16_t COL_DARKTXT  = COL565(48, 48, 48);     // bars 温度数值深色
// dash 布局专用色
uint16_t COL_DASH_BG  = COL565(0, 0, 0);        // 纯黑底
uint16_t COL_DASH_ACC = COL565(79, 140, 255);   // 点缀蓝（进度条/百分比/IP）
uint16_t COL_DASH_TIM = COL565(140, 142, 148);  // 时钟中性灰
uint16_t COL_DASH_BARBG = COL565(44, 46, 50);   // dash 进度条轨道（纯黑底上的中性深灰）

struct InkBox { int left, top, w, h, right; };        // 相对光标/基线的精确墨迹框（right = left + w - 1）
uint16_t COL_DASH_WHT = COL565(250, 250, 250);  // 设备名中性亮白
// 2.3.6 card 专用（2.3.5 的 card.text 拆分解耦）：中区底色与顶栏/页脚文字各自独立成
// 配色槽位（「中间」「顶栏页脚文字」），互不影响
uint16_t COL_CARD_TXT = COL565(255, 255, 255);  // card 顶栏 IP / 页脚文字
uint16_t COL_CARD_MID = COL565(255, 255, 255);  // card 中区底色（中间色块）
// 2.3.7 bars 专用：与 card 同思路解耦——中区底色/顶栏页脚文字/上下行数值各自独立槽位
uint16_t COL_BARS_TXT = COL565(255, 255, 255);  // bars 顶栏 IP / 页脚文字
uint16_t COL_BARS_MID = COL565(255, 255, 255);  // bars 中区底色（中间色块）
uint16_t COL_BARS_NET = COL565(102, 104, 108);  // bars 上传下载（箭头 + 上下行数值）
// 2.3.8 dash 专用：百分比数值 / CPU内存文字 / 上传下载 各自独立槽位（原共用 accent/sub）
uint16_t COL_DASH_VAL = COL565(79, 140, 255);   // dash CPU/内存值（百分比数值）
uint16_t COL_DASH_LBL = COL565(158, 160, 164);  // dash CPU/内存文字（标签）
uint16_t COL_DASH_NET = COL565(158, 160, 164);  // dash 上传/下载（箭头 + 上下行数值）
// 2.3.9 eva 专用：与 ui_eva01_reference.h 的 EvaPal 七字段一一对应（独立于其它布局变量）
uint16_t COL_EVA_BG     = COL565(27, 16, 40);     // #1B1028 深紫黑底
uint16_t COL_EVA_PANEL  = COL565(45, 26, 68);     // #2D1A44 底部信息条
uint16_t COL_EVA_PURPLE = COL565(147, 89, 226);   // #9359E2 紫罗兰顶栏与底部细线
uint16_t COL_EVA_LIME   = COL565(24, 201, 107);   // #18C96B 翠绿强调（键名 lime 沿用 EvaPal 字段）
uint16_t COL_EVA_ORANGE = COL565(245, 146, 22);   // #F59216 暖橙强调
uint16_t COL_EVA_TEXT   = COL565(255, 255, 255);  // #FFFFFF 亮白文字/数值/IP
uint16_t COL_EVA_DIM    = COL565(66, 40, 99);     // #422863 分段条暗槽与中缝
// 2.3.10 d1 / d2 专用：分别与 ui_d1_tv.h D1Pal（6 字段）、ui_d2_tv.h D2Pal（7 字段）一一对应
uint16_t COL_D1_BG    = COL565(7, 28, 41);       // #071C29 D1 深海蓝背景
uint16_t COL_D1_PANEL = COL565(14, 44, 64);      // #0E2C40 D1 底部信息条
uint16_t COL_D1_CYAN  = COL565(35, 173, 229);    // #23ADE5 D1 蓝青内框与进度条
uint16_t COL_D1_LABEL = COL565(124, 214, 247);   // #7CD6F7 D1 浅青 CPU/MEM 标签
uint16_t COL_D1_TEXT  = COL565(247, 251, 255);   // #F7FBFF D1 柔白文字/数值/IP
uint16_t COL_D1_DIM   = COL565(22, 67, 92);      // #16435C D1 轨道与分隔线
uint16_t COL_D2_BG    = COL565(26, 13, 23);      // #1A0D17 D2 深莓背景
uint16_t COL_D2_PANEL = COL565(51, 23, 43);      // #33172B D2 IP 卡片底色
uint16_t COL_D2_PINK  = COL565(251, 114, 153);   // #FB7299 D2 品牌粉（CPU/页签）
uint16_t COL_D2_CYAN  = COL565(35, 173, 229);    // #23ADE5 D2 信号青（内存/信号格）
uint16_t COL_D2_LABEL = COL565(243, 184, 203);   // #F3B8CB D2 柱顶标签
uint16_t COL_D2_TEXT  = COL565(255, 248, 250);   // #FFF8FA D2 时钟/IP/温度
uint16_t COL_D2_TRACK = COL565(61, 33, 56);      // #3D2138 D2 暗槽与分隔线
// 2.3.15 tiga 专用：与 ui_tiga.h TigaPal（6 字段）一一对应
uint16_t COL_TIGA_BG     = COL565(11, 18, 32);    // #0B1220 F 深空蓝黑背景
uint16_t COL_TIGA_PANEL  = COL565(23, 35, 56);    // #172338 F 底部温度/网速信息条
uint16_t COL_TIGA_RED    = COL565(229, 50, 62);   // #E5323E F 赤红 CPU 光条与标签
uint16_t COL_TIGA_PURPLE = COL565(139, 107, 255); // #8B6BFF F 蓝紫 MEM 光条与标签
uint16_t COL_TIGA_TEXT   = COL565(240, 244, 250); // #F0F4FA F 银白文字
uint16_t COL_TIGA_TRACK  = COL565(38, 51, 73);    // #263349 F 暗轨道与分隔线
// 界面 9/10/11 Ergo 专属屏专用色变量（各 7 槽，与 UI_COLOR_KEYS 对应）
uint16_t COL_R1_BG = COL565(14, 17, 23);
uint16_t COL_R1_PANEL = COL565(27, 32, 43);
uint16_t COL_R1_ACC = COL565(91, 184, 255);
uint16_t COL_R1_MINT = COL565(70, 214, 176);
uint16_t COL_R1_TEXT = COL565(244, 246, 250);
uint16_t COL_R1_MUTED = COL565(138, 148, 166);
uint16_t COL_R1_TRACK = COL565(44, 52, 68);
uint16_t COL_R2_BG = COL565(242, 239, 230);
uint16_t COL_R2_HEAD = COL565(110, 123, 91);
uint16_t COL_R2_DOT = COL565(207, 46, 32);
uint16_t COL_R2_TEXT = COL565(35, 38, 43);
uint16_t COL_R2_METER = COL565(79, 91, 67);
uint16_t COL_R2_TRACK = COL565(218, 214, 202);
uint16_t COL_R2_MUTED = COL565(107, 112, 100);
uint16_t COL_R3_PAPER = COL565(244, 241, 233);
uint16_t COL_R3_INK = COL565(37, 42, 40);
uint16_t COL_R3_AZURE = COL565(94, 147, 140);
uint16_t COL_R3_SEAL = COL565(194, 43, 31);
uint16_t COL_R3_MUTED = COL565(120, 124, 118);
uint16_t COL_R3_TRACK = COL565(222, 217, 205);
uint16_t COL_R3_LINE = COL565(213, 217, 210);

// ---- 数据界面 DIY 配色（2.3.5）----
// (布局, 键) → 颜色变量 + 默认值。与官网 tftSim.ts 的 UI_COLOR_DEFAULTS 同构，
// 由 source_data_app/fpk/tools/check_ui_colors.py 校验一致。同一变量被多布局共享
// （如 COL_BG），每帧 JSON 只携带当前 uiType 的键，不会互相踩踏。
struct UiColorKey { const char* layout; const char* key; uint16_t* var; uint16_t def; };
static UiColorKey UI_COLOR_KEYS[] = {
  {"default", "bg",   &COL_BG,     COL565(12, 12, 12)},
  {"default", "text", &COL_WHITE,  COL565(255, 255, 255)},
  {"default", "line", &COL_GREY,   COL565(148, 148, 148)},
  {"card", "head",  &COL_HEADBG, COL565(28, 84, 187)},
  {"card", "foot",  &COL_FOOTBG, COL565(46, 46, 46)},
  {"card", "text",  &COL_CARD_TXT, COL565(255, 255, 255)},
  {"card", "mid",   &COL_CARD_MID, COL565(255, 255, 255)},
  {"card", "div",   &COL_DIV,    COL565(216, 216, 216)},
  {"card", "label", &COL_LABEL,  COL565(102, 104, 108)},
  {"card", "cpu",   &COL_CPU,    COL565(28, 152, 84)},
  {"card", "mem",   &COL_MEM,    COL565(230, 120, 30)},
  {"bars", "head",   &COL_HEADBG,  COL565(28, 84, 187)},
  {"bars", "foot",   &COL_FOOTBG,  COL565(46, 46, 46)},
  {"bars", "text",   &COL_BARS_TXT, COL565(255, 255, 255)},
  {"bars", "mid",    &COL_BARS_MID, COL565(255, 255, 255)},
  {"bars", "track",  &COL_TRACK,   COL565(222, 222, 222)},
  {"bars", "label",  &COL_LABEL,   COL565(102, 104, 108)},
  {"bars", "cpu",    &COL_CPU,     COL565(28, 152, 84)},
  {"bars", "membar", &COL_MEM_BAR, COL565(15, 108, 189)},
  {"bars", "temp",   &COL_DARKTXT, COL565(48, 48, 48)},
  {"bars", "net",    &COL_BARS_NET, COL565(102, 104, 108)},
  {"dash", "bg",     &COL_DASH_BG,   COL565(0, 0, 0)},
  {"dash", "accent", &COL_DASH_ACC,  COL565(79, 140, 255)},
  {"dash", "value",  &COL_DASH_VAL,  COL565(79, 140, 255)},
  {"dash", "label",  &COL_DASH_LBL,  COL565(158, 160, 164)},
  {"dash", "net",    &COL_DASH_NET,  COL565(158, 160, 164)},
  {"dash", "time",   &COL_DASH_TIM,  COL565(140, 142, 148)},
  {"dash", "name",   &COL_DASH_WHT,  COL565(250, 250, 250)},
  {"dash", "track",  &COL_DASH_BARBG,COL565(44, 46, 50)},
  {"eva", "bg",     &COL_EVA_BG,     COL565(27, 16, 40)},
  {"eva", "panel",  &COL_EVA_PANEL,  COL565(45, 26, 68)},
  {"eva", "purple", &COL_EVA_PURPLE, COL565(147, 89, 226)},
  {"eva", "lime",   &COL_EVA_LIME,   COL565(24, 201, 107)},
  {"eva", "orange", &COL_EVA_ORANGE, COL565(245, 146, 22)},
  {"eva", "text",   &COL_EVA_TEXT,   COL565(255, 255, 255)},
  {"eva", "dim",    &COL_EVA_DIM,    COL565(66, 40, 99)},
  {"d1", "bg",     &COL_D1_BG,    COL565(7, 28, 41)},
  {"d1", "panel",  &COL_D1_PANEL, COL565(14, 44, 64)},
  {"d1", "cyan",   &COL_D1_CYAN,  COL565(35, 173, 229)},
  {"d1", "label",  &COL_D1_LABEL, COL565(124, 214, 247)},
  {"d1", "text",   &COL_D1_TEXT,  COL565(247, 251, 255)},
  {"d1", "dim",    &COL_D1_DIM,   COL565(22, 67, 92)},
  {"d2", "bg",     &COL_D2_BG,    COL565(26, 13, 23)},
  {"d2", "panel",  &COL_D2_PANEL, COL565(51, 23, 43)},
  {"d2", "pink",   &COL_D2_PINK,  COL565(251, 114, 153)},
  {"d2", "cyan",   &COL_D2_CYAN,  COL565(35, 173, 229)},
  {"d2", "label",  &COL_D2_LABEL, COL565(243, 184, 203)},
  {"d2", "text",   &COL_D2_TEXT,  COL565(255, 248, 250)},
  {"d2", "track",  &COL_D2_TRACK, COL565(61, 33, 56)},
  {"tiga", "bg",     &COL_TIGA_BG,     COL565(11, 18, 32)},
  {"tiga", "panel",  &COL_TIGA_PANEL,  COL565(23, 35, 56)},
  {"tiga", "red",    &COL_TIGA_RED,    COL565(229, 50, 62)},
  {"tiga", "purple", &COL_TIGA_PURPLE, COL565(139, 107, 255)},
  {"tiga", "text",   &COL_TIGA_TEXT,   COL565(240, 244, 250)},
  {"tiga", "track",  &COL_TIGA_TRACK,  COL565(38, 51, 73)},
  {"r1", "bg", &COL_R1_BG, COL565(14, 17, 23)},
  {"r1", "panel", &COL_R1_PANEL, COL565(27, 32, 43)},
  {"r1", "accent", &COL_R1_ACC, COL565(91, 184, 255)},
  {"r1", "mint", &COL_R1_MINT, COL565(70, 214, 176)},
  {"r1", "text", &COL_R1_TEXT, COL565(244, 246, 250)},
  {"r1", "muted", &COL_R1_MUTED, COL565(138, 148, 166)},
  {"r1", "track", &COL_R1_TRACK, COL565(44, 52, 68)},
  {"r2", "bg", &COL_R2_BG, COL565(242, 239, 230)},
  {"r2", "head", &COL_R2_HEAD, COL565(110, 123, 91)},
  {"r2", "dot", &COL_R2_DOT, COL565(207, 46, 32)},
  {"r2", "text", &COL_R2_TEXT, COL565(35, 38, 43)},
  {"r2", "meter", &COL_R2_METER, COL565(79, 91, 67)},
  {"r2", "track", &COL_R2_TRACK, COL565(218, 214, 202)},
  {"r2", "muted", &COL_R2_MUTED, COL565(107, 112, 100)},
  {"r3", "paper", &COL_R3_PAPER, COL565(244, 241, 233)},
  {"r3", "ink", &COL_R3_INK, COL565(37, 42, 40)},
  {"r3", "azure", &COL_R3_AZURE, COL565(94, 147, 140)},
  {"r3", "seal", &COL_R3_SEAL, COL565(194, 43, 31)},
  {"r3", "muted", &COL_R3_MUTED, COL565(120, 124, 118)},
  {"r3", "track", &COL_R3_TRACK, COL565(222, 217, 205)},
  {"r3", "line", &COL_R3_LINE, COL565(213, 217, 210)},
};

// 待机页顶栏固定蓝：不参与 DIY 配色（保持 2.3.4 及以前待机页观感不变）
const uint16_t COL_IDLE_HEAD = COL565(28, 84, 187);

// 严格解析 "#RRGGBB"（长度 7 + 6 位 hex），失败返回 false
static bool parseHexColor(const char* s, uint16_t* out) {
  if (!s || strlen(s) != 7 || s[0] != '#') return false;
  uint32_t v = 0;
  for (int i = 1; i <= 6; i++) {
    char c = s[i]; uint8_t d;
    if (c >= '0' && c <= '9') d = c - '0';
    else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
    else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
    else return false;
    v = (v << 4) | d;
  }
  *out = COL565((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF);
  return true;
}

// 每帧先全量恢复默认，再叠加当前布局的 colors 覆盖；返回生效键数。
// 语义：桥端重置=清空存储后不再携带 colors → 恒默认；旧桥不发 colors → 恒默认。
static uint8_t applyUiColors(JsonDocument& doc, const char* layout) {
  const size_t n = sizeof(UI_COLOR_KEYS) / sizeof(UI_COLOR_KEYS[0]);
  for (size_t i = 0; i < n; i++) *UI_COLOR_KEYS[i].var = UI_COLOR_KEYS[i].def;
  JsonObjectConst colors = doc["colors"].as<JsonObjectConst>();
  if (colors.isNull()) return 0;
  uint8_t applied = 0;
  for (JsonPairConst kv : colors) {
    uint16_t v;
    if (!parseHexColor(kv.value().as<const char*>(), &v)) continue;
    for (size_t i = 0; i < n; i++) {
      if (strcmp(UI_COLOR_KEYS[i].layout, layout) == 0
          && strcmp(UI_COLOR_KEYS[i].key, kv.key().c_str()) == 0) {
        *UI_COLOR_KEYS[i].var = v;
        applied++;
        break;
      }
    }
  }
  return applied;
}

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

// ---- 显示状态（沿用 1.x 语义）----
String ip = "--", upStr = "--", cpuS = "--", memS = "--";
String uiType = "card";                       // 数据显示界面：card / default / bars / dash / eva / d1 / d2 / tiga / r1 / r2 / r3（由 JSON 的 uiType 控制）
String devName = "--";                        // 设备名称：主机推送的 name 字段（主机名），bars 页脚左侧与 dash 顶栏显示
float cpuVal = 0, memVal = 0, cpuTemp = 0;    // 进度条百分比数值与 CPU 温度（bars/dash 用）
bool hasTemp = false;                         // cputemp 是否有效（无传感器推送 null 时为 false，显示 --）
long rxBps = 0, txBps = 0, tsSec = 0;         // 上下行速率 B/s（rx/tx）与推送 Unix 时间戳（ts）
bool online = false;
unsigned long lastRx = 0;                     // 上次收到数据的时刻
const unsigned long OFFLINE_MS = 3000;        // 超时判定阈值（毫秒）
uint8_t lastAnimState = 0xFF;                 // 上次绘制的动画状态键（按需重绘：键不变不刷屏）
bool backlightOn = true;                      // 屏幕背光开关状态（2.3.16 起支持串口 backlight 命令）
uint8_t backlightLevel = 100;                 // 背光亮度百分比 0..100（2.3.17 起 TFT_BL_PIN PWM 调光）
uint8_t colorsApplied = 0;                    // 2.3.5：当前帧生效的配色覆盖键数（诊断用）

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
// BLE 背光命令独立暂存：不占用单槽遥测 pushBuf（避免互覆盖），在 loop 安全点驱动 PWM/面板
volatile bool bleBlCmdReady = false;
bool bleBlCmdOn = true;
uint8_t bleBlCmdLevel = 100;

char fnfoBleName[12];                         // 运行期广播名 "FNFO_XXXX"（setup 里按蓝牙 MAC 生成）
volatile bool bleConnected = false;           // 蓝牙 GATT 连接状态（事件回调维护，绘制代码只读）

static esp_err_t pushEndpointHandler(uint32_t session_id, const uint8_t *inbuf,
                                     ssize_t inlen, uint8_t **outbuf, ssize_t *outlen,
                                     void *priv_data) {
  // 背光命令在协议端点内识别：应答携带实际生效参数，且绝不进入 applyJson（否则会被当成离线遥测）
  if (inbuf && inlen > 1 && (size_t)inlen < 256) {
    char cmdLine[256];
    memcpy(cmdLine, inbuf, (size_t)inlen);
    cmdLine[inlen] = 0;
    if (strstr(cmdLine, "\"backlight\"") != nullptr) {
      JsonDocument bdoc;
      if (deserializeJson(bdoc, cmdLine, (size_t)inlen) == DeserializationError::Ok
          && strcmp(bdoc["cmd"] | "", "backlight") == 0) {
        bool on = bdoc["on"] | true;
        int lvl = bdoc["level"] | (backlightLevel > 0 ? (int)backlightLevel : 100);
        if (lvl < 0) lvl = 0;
        if (lvl > 100) lvl = 100;
        xSemaphoreTake(pushMutex, portMAX_DELAY);
        bleBlCmdOn = on;
        bleBlCmdLevel = (uint8_t)lvl;
        bleBlCmdReady = true;
        xSemaphoreGive(pushMutex);
        char ack[128];
        int n = snprintf(ack, sizeof(ack),
                         "{\"ok\":true,\"backlight\":%s,\"level\":%d,\"bl_pin\":%d}",
                         on ? "true" : "false", lvl, TFT_BL_PIN);
        if (n > 0 && n < (int)sizeof(ack)) {
          *outbuf = (uint8_t *)malloc((size_t)n + 1);
          if (*outbuf) {
            memcpy(*outbuf, ack, (size_t)n + 1);
            *outlen = n;
            return ESP_OK;
          }
        }
        *outlen = 0;
        return ESP_OK;
      }
    }
  }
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
void setBacklight(bool on, uint8_t level);
void drawIdleForState();
uint8_t animStateKey();
void drawIdleIfChanged();
void drawIdle(unsigned long t, const char* msg);
void drawIdleBody(unsigned long t, const char* msg);
void draw();
void drawCardData();
void drawClassicData();
void drawBarsData();
void drawDashData();
void drawEvaData();
void drawD1Data();
void drawD2Data();
void drawR1Data();
void drawR2Data();
void drawR3Data();
void drawArrow(int x, int yTop, bool down, uint16_t color);
String fmtRate(long bps);
InkBox measureInk(const String& s);
String fitInkW(const String& s, int maxW);
InkBox printInkLeft(const String& s, int leftX, int bandY, int bandH, uint16_t color);
InkBox printInkRight(const String& s, int rightX, int bandY, int bandH, uint16_t color);
InkBox printInkCenter(const String& s, int x0, int w, int y0, int h, uint16_t color);
void drawFooterSplit(const String& name, const String& up, int y0, int h, int leftX, int rightX, uint16_t color);
void setup() {
  setCpuFrequencyMhz(80);                     // 省电：BLE / USB CDC / APB(80MHz) 与 SPI 40MHz 均不受 CPU 降频影响
  // USB CDC / Serial-JTAG RX 队列默认仅 256B：带 colors 的 JSON 行常达 280–600B，刷屏/SPI 忙时 ISR 队列满会丢尾字节
  // 导致整行 JSON 解析失败；必须在 Serial.begin() 之前预置大队列（覆盖协议 1400B 缓冲上限并留余量）
  Serial.setRxBufferSize(2048);
  // 默认 TX 超时仅 100ms：screenshot 一次写 25KB 在 Windows 主机慢读时需 ~100ms+，超时会导致短写并把
  // HWCDC 内部 connected 标志清 false 造成后续回包连环丢弃；扩到 1000ms 并保留断线保护
  Serial.setTxTimeoutMs(1000);
  Serial.begin(115200);
  Serial.println("[fnfo-2.1] boot");
  gfx->begin(40000000);
  if (TFT_BL_PIN >= 0) {
    ledcAttach(TFT_BL_PIN, TFT_BL_PWM_FREQ, TFT_BL_PWM_RES);   // BLK 接 GPIO 时 5kHz PWM 调光
    ledcWrite(TFT_BL_PIN, 255);
  }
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

  // ---- BLE 背光命令消费（loop 安全点操作 SPI/PWM；不更新遥测心跳与通道优先级） ----
  if (bleBlCmdReady) {
    xSemaphoreTake(pushMutex, portMAX_DELAY);
    bool blOn = bleBlCmdOn;
    uint8_t blLvl = bleBlCmdLevel;
    bleBlCmdReady = false;
    xSemaphoreGive(pushMutex);
    setBacklight(blOn, blLvl);
  }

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
  if (uiType != "default" && uiType != "bars" && uiType != "dash" && uiType != "eva" && uiType != "d1" && uiType != "d2" && uiType != "tiga" && uiType != "r1" && uiType != "r2" && uiType != "r3") uiType = "card";
  colorsApplied = applyUiColors(doc, uiType.c_str());   // DIY 配色：先恢复默认再叠加本帧 colors
  devName = doc["name"] | "--";               // 设备名称（推送 name 字段）；旧版桥无此字段时保持 --

  ip   = doc["ip"].as<String>();
  // 不用 String(float, 0)：其底层 dtostrf 最小宽度 2 会给个位数补前导空格（如 " 5"），干扰墨迹排版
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

// 标准 CRC-32（与 zlib.crc32 完全一致）：用于 screenshot 帧尾校验，识别 USB 传输丢包/错位
static uint32_t fnfo_crc32(const uint8_t* data, size_t len) {
  uint32_t c = 0xFFFFFFFFu;
  for (size_t i = 0; i < len; i++) {
    c ^= data[i];
    for (int b = 0; b < 8; b++) c = (c & 1u) ? ((c >> 1) ^ 0xEDB88320u) : (c >> 1);
  }
  return c ^ 0xFFFFFFFFu;
}

// 背光开关与亮度：TFT_BL_PIN 有效时用 LEDC PWM 调节背光 LED 电流（level 0..100%）；
// 同时发送面板 DISPON/DISPOFF，保证 level=0 或关闭时面板彻底熄灭，画布内容保持不丢
void setBacklight(bool on, uint8_t level) {
  if (level > 100) level = 100;
  backlightOn = on;
  backlightLevel = level;
  if (TFT_BL_PIN >= 0) {
    uint32_t duty = on ? ((uint32_t)level * 255u + 50u) / 100u : 0u;
    ledcWrite(TFT_BL_PIN, duty);
  }
  bool panelOn = on && (TFT_BL_PIN < 0 || level > 0);
  bus->sendCommand(panelOn ? 0x29 : 0x28);    // ST7735 DISPON / DISPOFF
  if (on) {
    lastAnimState = 0xFF;                     // 强制待机/数据页下一帧整帧重绘
    canvas->flush();
  }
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
    st["colors_set"] = colorsApplied;      // 2.3.5：生效的非默认配色键数
    st["backlight"] = backlightOn;
    st["level"] = backlightLevel;
    st["bl_pin"] = TFT_BL_PIN;
    serializeJson(st, Serial);
    Serial.println();
    return;
  }

  if (strcmp(cmd, "backlight") == 0) {
    bool on = jsonDoc["on"] | true;
    int lvl = jsonDoc["level"] | (backlightLevel > 0 ? (int)backlightLevel : 100);
    if (lvl < 0) lvl = 0;
    if (lvl > 100) lvl = 100;
    setBacklight(on, (uint8_t)lvl);
    JsonDocument br;
    br["ok"] = true;
    br["backlight"] = backlightOn;
    br["level"] = backlightLevel;
    br["bl_pin"] = TFT_BL_PIN;
    serializeJson(br, Serial);
    Serial.println();
    Serial.flush();
    return;                                  // 命令通道：不触发 applyJson / 心跳刷新
  }

  if (strcmp(cmd, "screenshot") == 0) {
    // 回读画布原始像素供本机核对真实布局：只读帧缓冲，不触发重绘/刷屏、不改变心跳与通道优先级
    // 2.3.9：512B 小块节拍发送降低 USB 主机驱动突发溢出，末尾附 \n<8位CRC32>\n 供 2.4.1 桥校验/重传；
    // 旧工具只按定长前 25600B 截取，格式向后兼容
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

  applyJson(jsonDoc, 0);                       // 串口通道（最高优先级）
}

// ---------------------------------------------------------------- 显示
// 数据页用 INVON 极性（与仿真同色）；「等待NAS数据」待机页切回 2.3.1 的 INVOFF 极性，保持原显示效果
void setPanelPolarity(bool forIdle) {
  if (!TFT_IPS) return;                     // TFT_IPS=false 时保持全局 INVOFF
  static bool curForIdle = false;           // gfx->begin() 初始为 INVON
  if (curForIdle == forIdle) return;
  curForIdle = forIdle;
  gfx->invertDisplay(forIdle);              // _ips=true 时：true→INVOFF（原待机效果），false→INVON（数据页）
}

void draw() {
  if (!online) {                            // 数据在线时的瞬时状态由 loop 的动画接管
    drawIdleIfChanged();                    // 离线页同样按需重绘（桥每秒推 online:false 时不再整帧重刷）
    return;
  }

  setPanelPolarity(false);
  lastAnimState = 0xFF;                     // 数据页覆盖动画页：强制掉线后的首帧动画重绘
  if (uiType == "default") drawClassicData();
  else if (uiType == "bars") drawBarsData();
  else if (uiType == "dash") drawDashData();
  else if (uiType == "eva") drawEvaData();
  else if (uiType == "d1") drawD1Data();
  else if (uiType == "d2") drawD2Data();
  else if (uiType == "tiga") drawTigaData();
  else if (uiType == "r1") drawR1Data();
  else if (uiType == "r2") drawR2Data();
  else if (uiType == "r3") drawR3Data();
  else drawCardData();
  canvas->flush();
}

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
  printInkCenter(ip, 0, 160, 0, 24, COL_CARD_TXT);

  canvas->fillRect(0, 24, 160, 35, COL_CARD_MID);
  canvas->drawFastVLine(80, 29, 25, COL_DIV);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkLeft("CPU", 8, 24, 35, COL_LABEL);
  printInkLeft("内存", 88, 24, 35, COL_LABEL);
  canvas->setFont(u8g2_font_9x18B_tf);
  printInkRight(cpuS, 72, 24, 35, COL_CPU);
  printInkRight(memS, 152, 24, 35, COL_MEM);

  canvas->fillRect(0, 59, 160, 21, COL_FOOTBG);
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  drawFooterSplit(devName, upStr, 59, 21, 6, 153, COL_CARD_TXT);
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
  drawFooterSplit(devName, upStr, 57, 23, 6, 153, COL_WHITE);
}

// uiType=bars：进度条卡片——蓝顶 IP（0..15 墨迹居中）+ 白底三行（16..64 三个 16/16/17px 行带各自居中）
// + 深色页脚（65..79，页脚文字在整个 65..79 色块内墨迹居中）。
void drawBarsData() {
  const int BAR_X = 30, BAR_W = 92;            // 进度条轨道 x 30..121（高 7px）
  canvas->fillScreen(COL_BG);

  // 顶栏收窄为 16px（0..15），IP 墨迹居中
  canvas->fillRect(0, 0, 160, 16, COL_HEADBG);
  canvas->setFont(u8g2_font_9x15B_tf);
  printInkCenter(ip, 0, 160, 0, 16, COL_BARS_TXT);

  // 中区白底加高到 49px（16..64）：三行分配 16 / 16 / 17px
  canvas->fillRect(0, 16, 160, 49, COL_BARS_MID);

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
  drawArrow(x, 52, true, COL_BARS_NET);
  x += 5 + gA;
  printInkLeft(rxS, x, 48, 17, COL_BARS_NET);
  x += rxB.w + gB;
  drawArrow(x, 52, false, COL_BARS_NET);
  x += 5 + gC;
  printInkLeft(txS, x, 48, 17, COL_BARS_NET);

  // 页脚色块收窄为 15px（65..79），文字在整个页脚色块内墨迹居中
  canvas->fillRect(0, 65, 160, 15, COL_FOOTBG);
  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  drawFooterSplit(devName, upStr, 65, 15, 6, 153, COL_BARS_TXT);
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
  printInkLeft("CPU", 4, 17, 14, COL_DASH_LBL);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(cpuS, 155, 17, 14, COL_DASH_VAL);
  canvas->fillRect(4, 32, 152, 6, COL_DASH_BARBG);
  int w = constrain((int)(152.0f * cpuVal / 100.0f + 0.5f), 0, 152);
  if (w > 0) canvas->fillRect(4, 32, w, 6, COL_DASH_ACC);

  // 内存：文字行带 y0=41, h=14（41..54），进度条 y=56..61（高 6px）
  canvas->setFont(u8g2_font_wqy12_t_gb2312a);
  printInkLeft("内存", 4, 41, 14, COL_DASH_LBL);
  canvas->setFont(u8g2_font_7x13B_tf);
  printInkRight(memS, 155, 41, 14, COL_DASH_VAL);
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
  canvas->setTextColor(COL_DASH_NET);
  int x = 4;
  drawArrow(x, 66, true, COL_DASH_NET);
  x += 5 + gA;
  canvas->setFont(u8g2_font_6x13B_tf);
  printInkLeft(rxS, x, 64, 12, COL_DASH_NET);
  x += rxB.w + gB;
  drawArrow(x, 66, false, COL_DASH_NET);
  x += 5 + gC;
  printInkLeft(txS, x, 64, 12, COL_DASH_NET);
  canvas->setFont(ipFont);
  printInkRight(ip, 155, 64, 12, COL_DASH_WHT);
}

// uiType=eva：E 型号唯一参考数据屏——直接调用 ui_eva01_reference.h（坐标/字库与网页预览同源），
// 颜色经 EvaPal 由当前帧 DIY 配色变量提供，时钟沿用 dash 的 ts + UTC+8 规则。
void drawEvaData() {
  fnfo_eva_ui::EvaPal pal = {
    COL_EVA_BG, COL_EVA_PANEL, COL_EVA_PURPLE, COL_EVA_LIME,
    COL_EVA_ORANGE, COL_EVA_TEXT, COL_EVA_DIM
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

// uiType=d1：D1 内嵌小电视「蓝青复古电视 OSD」——直接调用 ui_d1_tv.h（与 d_tv_preview 机械生成场景同源），
// 颜色经 D1Pal 由当前帧 DIY 配色变量提供；温度/网速格式化与 bars 一致，时钟沿用 UTC+8 规则。
void drawD1Data() {
  fnfo_d1_ui::D1Pal pal = {
    COL_D1_BG, COL_D1_PANEL, COL_D1_CYAN, COL_D1_LABEL,
    COL_D1_TEXT, COL_D1_DIM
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

// uiType=d2：D2 外伸小电视「品牌粉信号电平台」——直接调用 ui_d2_tv.h（与 d_tv_preview 机械生成场景同源）。
void drawD2Data() {
  fnfo_d2_ui::D2Pal pal = {
    COL_D2_BG, COL_D2_PANEL, COL_D2_PINK, COL_D2_CYAN,
    COL_D2_LABEL, COL_D2_TEXT, COL_D2_TRACK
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

// uiType=tiga：F 光之色带「赤红/蓝紫双平直光条」——直接调用 ui_tiga.h（与 tiga_preview 机械生成场景同源），
// 颜色经 TigaPal 由当前帧 DIY 配色变量提供；温度/网速格式化与 bars 一致，时钟沿用 UTC+8 规则。
void drawTigaData() {
  fnfo_tiga_ui::TigaPal pal = {
    COL_TIGA_BG, COL_TIGA_PANEL, COL_TIGA_RED, COL_TIGA_PURPLE,
    COL_TIGA_TEXT, COL_TIGA_TRACK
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

// uiType=r1 / r2 / r3：Ergo 三款专属屏（界面 9 墨玉磁贴 / 界面 10 硬糖暖白 / 界面 11 宣纸朱印），
// 分别调用 ui_r1_shanlan.h / ui_r2_fangtang.h / ui_r3_tingsong.h（与官网 tftSim.ts 经 test_ergo_sim.mjs 逐像素比对一致）。
static void buildErgoCommon(char* clockBuf, size_t clockSz, String& tempText, String& rxText, String& txText) {
  clockBuf[0] = '\0';
  if (tsSec > 0) {
    long t = (tsSec + FNFO_UTC_OFFSET_SEC) % 86400L;
    if (t < 0) t += 86400L;
    snprintf(clockBuf, clockSz, "%02d:%02d", (int)(t / 3600), (int)((t % 3600) / 60));
  }
  tempText = hasTemp ? String((int)(cpuTemp + 0.5f)) + "°C" : String("--");
  rxText = fmtRate(rxBps);
  txText = fmtRate(txBps);
}

void drawR1Data() {
  fnfo_r1_ui::R1Pal pal = {
    COL_R1_BG, COL_R1_PANEL, COL_R1_ACC, COL_R1_MINT,
    COL_R1_TEXT, COL_R1_MUTED, COL_R1_TRACK
  };
  char clockBuf[6];
  String tempText, rxText, txText;
  buildErgoCommon(clockBuf, sizeof(clockBuf), tempText, rxText, txText);
  fnfo_r1_ui::R1Data d = {
    ip.c_str(), clockBuf, tempText.c_str(), rxText.c_str(), txText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_r1_ui::drawR1Data(canvas, pal, d);
}

void drawR2Data() {
  fnfo_r2_ui::R2Pal pal = {
    COL_R2_BG, COL_R2_HEAD, COL_R2_DOT, COL_R2_TEXT,
    COL_R2_METER, COL_R2_TRACK, COL_R2_MUTED
  };
  char clockBuf[6];
  String tempText, rxText, txText;
  buildErgoCommon(clockBuf, sizeof(clockBuf), tempText, rxText, txText);
  fnfo_r2_ui::R2Data d = {
    ip.c_str(), clockBuf, tempText.c_str(), rxText.c_str(), txText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_r2_ui::drawR2Data(canvas, pal, d);
}

void drawR3Data() {
  fnfo_r3_ui::R3Pal pal = {
    COL_R3_PAPER, COL_R3_INK, COL_R3_AZURE, COL_R3_SEAL,
    COL_R3_MUTED, COL_R3_TRACK, COL_R3_LINE
  };
  char clockBuf[6];
  String tempText, rxText, txText;
  buildErgoCommon(clockBuf, sizeof(clockBuf), tempText, rxText, txText);
  fnfo_r3_ui::R3Data d = {
    ip.c_str(), clockBuf, tempText.c_str(), rxText.c_str(), txText.c_str(),
    cpuS.c_str(), memS.c_str(), (int)(cpuVal + 0.5f), (int)(memVal + 0.5f), devName.c_str()
  };
  fnfo_r3_ui::drawR3Data(canvas, pal, d);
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
    canvas->fillScreen(COL_IDLE_BG);
    canvas->fillRect(0, 0, 160, 16, COL_IDLE_HEAD);
    canvas->setFont(u8g2_font_wqy14_t_gb2312a);
    printInkCenter(fnfoBleName, 0, 160, 0, 16, COL_IDLE_TEXT);
    drawIdleBody(millis(), bleConnected ? "蓝牙已连接" : "等待NAS数据");
    return;
  }
  drawIdle(millis(), "等待NAS数据");
}

// ---- 等待动画：像素小机器人 ----------------------------------------------
// 天线红灯 0.9 秒周期闪烁；眼睛每 2.4 秒眨 160ms（相位错开 0.7 秒）
// 所有部件以 x=79.5 严格轴对称：杆 2px 居中，灯 6x6 正压杆上（不偏左右）
// 机器人整体居中于顶栏(0..15)与底部信息条(59..79)之间的 16..58 带：红灯顶 19、脑袋底 55，上下各留 3px 净空
void drawIdle(unsigned long t, const char* msg) {
  canvas->fillScreen(COL_IDLE_BG);
  drawIdleBody(t, msg);
}

// 机器人本体 + 底部信息条（drawIdleForState 需要先叠画顶栏广播名时单独调用）
void drawIdleBody(unsigned long t, const char* msg) {
  canvas->fillRect(79, 25, 2, 5, COL_IDLE_GREY);          // 天线杆（2px 宽，y 25..29，中心 79.5）
  if ((t % 900) < 450) canvas->fillRect(77, 19, 6, 6, COL_LAMP);  // 天线红灯闪烁（y 19..24，不碰顶栏 0..15）
  canvas->drawRect(60, 30, 40, 26, COL_IDLE_GREY);        // 方脑袋（x 60..99，y 30..55）

  bool blink = ((t + 700) % 2400) < 160;
  if (blink) {
    canvas->fillRect(68, 39, 7, 2, COL_EYE);              // 眨眼：两条横线（y 39..40）
    canvas->fillRect(85, 39, 7, 2, COL_EYE);
  } else {
    canvas->fillRect(69, 37, 6, 6, COL_EYE);              // 睁眼：方块瞳孔（y 37..42）
    canvas->fillRect(85, 37, 6, 6, COL_EYE);
  }
  canvas->fillRect(73, 49, 14, 2, COL_IDLE_GREY);         // 嘴（y 49..50）

  canvas->fillRect(0, 59, 160, 21, COL_IDLE_FOOT);        // 底部信息条铺满到底边（裁切部分为纯色）
  canvas->setFont(u8g2_font_wqy14_t_gb2312a);
  printInkCenter(msg, 0, 160, 59, 18, COL_IDLE_TEXT);     // 文字墨迹在可见带(59..76)精确居中
  setPanelPolarity(true);
  canvas->flush();
}
