# 数据界面 DIY 配色实施计划（feature/ui-colors 分支）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 状态页（fpk / exe）可为 4 款数据界面逐布局 DIY 配色（每布局按现有颜色种类 26 个槽位），支持单键恢复 / 重置默认；配色经 1Hz 推送 JSON 的 `colors` 字段下发，固件（bin 2.3.5）逐键应用，重启后保留。

**Architecture:** 完全复用现有 `uiType` 切换管道——新增推送字段 `colors`（只携带当前布局的 `#RRGGBB` 覆盖键值）+ 新 conf 键 `UI_COLORS`（只存非默认覆盖项，复用 `_rewrite_conf` 回写）+ 状态页新增配色编辑区。固件侧 18 个数据页颜色常量改为运行期变量，`applyJson` 每帧先全量恢复默认再按 `(layout, key)` 映射表叠加推送值。像素仿真改官网 `tftSim.ts` 源头（默认色表唯一事实源）后跑 `sync_tft_sim.js` 重新生成 `tft_sim.py`。

**Tech Stack:** Arduino（ESP32-C3，ArduinoJson 7 / Arduino_GFX / U8g2 字体数据）、Python 3（bridge.py 内嵌 HTTP 服务 + Web UI）、TypeScript（Vite 官网仿真，`typescript` 无差转译同步）、原生 JS（状态页内嵌脚本）。

## Global Constraints

- 工作分支：`feature/ui-colors`（已由 main 拉出，实施全程不切分支、不合并）。
- 版本（写死值）：固件 `fnfo20.ino` 的 `FNFO_FW_VERSION "2.3.4"` → `"2.3.5"`；fpk/exe 统一版本 `source_data_app/fpk/fnfo/manifest` 的 `version=2.3.3` → `version=2.4.0`。
- 配色默认表唯一事实源是 `app/src/lib/tftSim.ts` 的 `UI_COLOR_DEFAULTS`；固件 `fnfo20.ino` 的 `UI_COLOR_KEYS` 与之同构，由 `source_data_app/fpk/tools/check_ui_colors.py` 校验防漂移（键集合 + RGB 值完全一致）。
- 键名与默认值（26 槽，逐字采用）：
  - `default`：`bg=#0C0C0C text=#FFFFFF line=#949494`
  - `card`：`bg=#0C0C0C head=#1C54BB foot=#2E2E2E text=#FFFFFF div=#D8D8D8 label=#66686C cpu=#1C9854 mem=#E6781E`
  - `bars`：`bg=#0C0C0C head=#1C54BB foot=#2E2E2E text=#FFFFFF track=#DEDEDE label=#66686C cpu=#1C9854 membar=#0F6CBD value=#303030`
  - `dash`：`bg=#000000 accent=#4F8CFF sub=#9EA0A4 time=#8C8E94 name=#FAFAFA track=#2C2E32`
- 协议：`colors` 只携带当前 `uiType` 布局的键值；值严格 `#RRGGBB`；固件逐键校验、未知键/非法值/缺省一律回默认（每帧先恢复默认再叠加）。
- 兼容性矩阵（必须保持）：新桥+旧固件→`colors` 被忽略不报错；旧桥+新固件→无 `colors` 恒默认；fpk 与 exe 配置互通（同源 bridge.py + 同 conf 格式）。
- 升级/回退路径（必须全部安全）：
  - fpk/exe 2.3.3 → 2.4.0：conf 新增 `UI_COLORS` 行，其余行不变。
  - fpk/exe 2.4.0 → 回退 2.3.3：旧 `cmd/main` 不注入 `UI_COLORS`、旧 bridge.py 不读该键；conf 中多余行被 `source` 后仅为普通 shell 变量，无副作用（值经 shlex 单引号包裹，是合法 shell 字符串）。
  - 固件 2.3.4 → 2.3.5 → 回退 2.3.4：回退后新桥照发 `colors`，旧固件忽略，显示默认色（功能降级、无故障）。
- 待机页观感锁定：待机页顶栏使用新增固定常量 `COL_IDLE_HEAD`（默认蓝，不参与 DIY），保证待机/离线页与 ≤2.3.4 完全一致，不被数据页配色渗透。
- 明确不做：待机页/机器人配色（`const uint16_t COL_IDLE_*`、`COL_EYE`、`COL_LAMP` 保持 `const` 不动；另新增 `COL_IDLE_HEAD` 固定常量专供待机页顶栏，见 Task 1 Step 2)；跨布局共享色联动；配色主题预设/导入导出；官网首页加配色编辑 UI。
- 单布局 ≤16 键、全配置 ≤64 键（bridge 端校验上限）。
- 按仓库惯例，本计划**不含任何 git 暂存/提交步骤**；改动是否入库由用户决定。
- 本机（Windows 开发机）默认无 arduino-cli：Task 1 的编译步骤在本机不可跑时标注为「CI 验证项」，不阻塞后续任务；其余验证均用本机可用工具（python / node / npm）。

---

### Task 1: 固件配色解析（fnfo20.ino）

**Files:**
- Modify: `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino`（颜色定义区 119-150 行；`applyJson` 366-398 行；`parseLine` 的 status 分支 405-419 行；版本宏 84 行；文件头 changelog 20-21 行后）

**Interfaces:**
- Consumes: 推送 JSON 新可选字段 `colors`（`JsonObject`，键=布局键名，值=`#RRGGBB` 字符串）
- Produces: 无新函数对外（固件内部行为）；`{"cmd":"status"}` 响应新增字段 `colors_set`（uint8，当前帧生效的非默认键数量）；渲染行为 = 数据页颜色可被 `colors` 覆盖

- [ ] **Step 1: 颜色常量变量化 + 默认影子值**

把 119-150 行数据页颜色块（`COL_BG` 到 `COL_DASH_WHT`，含 bars/dash 专用，共 18 个；`COL_IDLE_*`、`COL_EYE`、`COL_LAMP` 保持 `const` 不动）由 `const uint16_t` 改为 `uint16_t`（值不变）。`COL565` 宏不动。改后形如：

```cpp
// RGB565 主题色（与网页仿真 tftSim.ts 保持一致：中性灰去蓝味，card/bars 中区纯白，dash 纯黑底）
// 2.3.5：数据页颜色运行期可变——由推送 JSON 的 colors 字段按布局覆盖（见 UI_COLOR_KEYS），
// 缺省/非法/旧桥不发时保持下述默认值
#define COL565(r, g, b) ((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3))
uint16_t COL_BG     = COL565(12, 12, 12);       // 中性近黑底
uint16_t COL_HEADBG = COL565(28, 84, 187);      // 顶栏蓝
/* …其余 16 个同理，默认值逐字保持现状… */
uint16_t COL_DASH_WHT = COL565(250, 250, 250);  // 设备名中性亮白
```

- [ ] **Step 2: 加配色映射表与解析函数**

在颜色变量定义之后（`InkBox` 结构体定义附近）插入：

```cpp
// ---- 数据界面 DIY 配色（2.3.5）----
// (布局, 键) → 颜色变量 + 默认值。与官网 tftSim.ts 的 UI_COLOR_DEFAULTS 同构，
// 由 source_data_app/fpk/tools/check_ui_colors.py 校验一致。同一变量被多布局共享
// （如 COL_BG），每帧 JSON 只携带当前 uiType 的键，不会互相踩踏。
struct UiColorKey { const char* layout; const char* key; uint16_t* var; uint16_t def; };
static UiColorKey UI_COLOR_KEYS[] = {
  {"default", "bg",   &COL_BG,     COL565(12, 12, 12)},
  {"default", "text", &COL_WHITE,  COL565(255, 255, 255)},
  {"default", "line", &COL_GREY,   COL565(148, 148, 148)},
  {"card", "bg",    &COL_BG,     COL565(12, 12, 12)},
  {"card", "head",  &COL_HEADBG, COL565(28, 84, 187)},
  {"card", "foot",  &COL_FOOTBG, COL565(46, 46, 46)},
  {"card", "text",  &COL_WHITE,  COL565(255, 255, 255)},
  {"card", "div",   &COL_DIV,    COL565(216, 216, 216)},
  {"card", "label", &COL_LABEL,  COL565(102, 104, 108)},
  {"card", "cpu",   &COL_CPU,    COL565(28, 152, 84)},
  {"card", "mem",   &COL_MEM,    COL565(230, 120, 30)},
  {"bars", "bg",     &COL_BG,      COL565(12, 12, 12)},
  {"bars", "head",   &COL_HEADBG,  COL565(28, 84, 187)},
  {"bars", "foot",   &COL_FOOTBG,  COL565(46, 46, 46)},
  {"bars", "text",   &COL_WHITE,   COL565(255, 255, 255)},
  {"bars", "track",  &COL_TRACK,   COL565(222, 222, 222)},
  {"bars", "label",  &COL_LABEL,   COL565(102, 104, 108)},
  {"bars", "cpu",    &COL_CPU,     COL565(28, 152, 84)},
  {"bars", "membar", &COL_MEM_BAR, COL565(15, 108, 189)},
  {"bars", "value",  &COL_DARKTXT, COL565(48, 48, 48)},
  {"dash", "bg",     &COL_DASH_BG,   COL565(0, 0, 0)},
  {"dash", "accent", &COL_DASH_ACC,  COL565(79, 140, 255)},
  {"dash", "sub",    &COL_DASH_SUB,  COL565(158, 160, 164)},
  {"dash", "time",   &COL_DASH_TIM,  COL565(140, 142, 148)},
  {"dash", "name",   &COL_DASH_WHT,  COL565(250, 250, 250)},
  {"dash", "track",  &COL_DASH_BARBG,COL565(44, 46, 50)},
};

// 待机页顶栏固定蓝：不参与 DIY 配色（保持 2.3.4 及以前待机页观感不变，Global Constraints）
const uint16_t COL_IDLE_HEAD = COL565(28, 84, 187);

// 严格解析 "#RRGGBB"（长度 7 + 6 位 hex），失败返回 false
static bool parseHexColor(const char* s, uint16_t* out) {  if (!s || strlen(s) != 7 || s[0] != '#') return false;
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
```

- [ ] **Step 3: 接入 applyJson、status 回报与版本**

`applyJson` 中 `uiType` 合法性校验（378 行）之后插入一行；文件级新增状态变量（放在 `uint8_t lastAnimState` 附近）：

```cpp
uint8_t colorsApplied = 0;                      // 2.3.5：当前帧生效的配色覆盖键数（诊断用）
```

```cpp
  colorsApplied = applyUiColors(doc, uiType.c_str());   // DIY 配色：先恢复默认再叠加本帧 colors
```

`parseLine` 的 status 分支（`st["last_ble_rx_ms"]` 之后）追加：

```cpp
    st["colors_set"] = colorsApplied;          // 2.3.5：生效的非默认配色键数
```

**待机页顶栏解耦**（兼容性要求，Global Constraints）：`drawIdleForState` 第 746 行的 `COL_HEADBG` 改为新增的固定常量 `COL_IDLE_HEAD`——否则用户自定义 `card.head`/`bars.head` 后，离线待机页顶栏会跟着变色（≤2.3.4 恒为默认蓝）。改后该行：

```cpp
    canvas->fillRect(0, 0, 160, 16, COL_IDLE_HEAD);
```

版本宏改为 `#define FNFO_FW_VERSION   "2.3.5"`；文件头 20-21 行 changelog 后追加一行：

```cpp
 * 2.3.5 配色：数据页 18 个颜色运行期可变，推送 JSON 新增可选 colors 字段（仅当前 uiType
 *   布局的 #RRGGBB 覆盖键值，逐键校验、非法回默认；status 命令回报 colors_set）
```

- [ ] **Step 4: 编译验证**

Run: `bash esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh 2.3.5`
Expected: 产出 `dist/bin-v2.3.5/fnfo-esp32c3-v2.3.5.bin` 与 `-merged.bin`（本机无 arduino-cli 时此步骤标记为 CI 验证项，不阻塞；至少执行 `grep -c "UiColorKey" esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino` 期望输出 `2` 做静态自检）。

---

### Task 2: 像素仿真配色支持（tftSim.ts → tft_sim.py）

**Files:**
- Modify: `app/src/lib/tftSim.ts`（颜色常量区 30-52 行附近；`hexTo565` 45 行；`drawDashData` 597 行签名；`renderTftFrame` 663 行；`drawTftFrameToCanvas` 681 行）
- Modify: `source_data_app/fpk/tools/sync_tft_sim.js`（`window.FnfoTftSim` 组装处，约 74-79 行）
- Regenerate: `source_data_app/fpk/fnfo/app/tft_sim.py`（禁止手改）

**Interfaces:**
- Consumes: 无前置依赖
- Produces（后续任务依赖的精确签名）:
  - `export const UI_COLOR_DEFAULTS: Record<string, Record<string, string>>`（4 布局 × 键 → `#RRGGBB`）
  - `export type TftColorsOverride = Record<string, string>`
  - `renderTftFrame(input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): Uint16Array`
  - `drawTftFrameToCanvas(target: HTMLCanvasElement, input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): void`
  - `window.FnfoTftSim.UI_COLOR_DEFAULTS`（状态页 JS 经此读默认表）

- [ ] **Step 1: tftSim.ts 改码**

(a) 18 个 `const COL_*` 改 `let COL_*`（名字与默认值不动）；(b) `hexTo565` 拆出严格版本：

```ts
function hexTo565orNull(hex: string): number | null {
  if (!/^#[0-9A-Fa-f]{6}$/.test(hex)) return null
  const v = parseInt(hex.slice(1), 16)
  return col565((v >> 16) & 0xff, (v >> 8) & 0xff, v & 0xff)
}
function hexTo565(hex: string): number {
  return hexTo565orNull(hex) ?? COL_DASH_ACC
}
```

(c) 颜色常量区之后加入默认表与调色板应用逻辑（键名/默认值逐字取自 Global Constraints）：

```ts
/** 每布局配色默认表（唯一事实源；与固件 fnfo20.ino 的 UI_COLOR_KEYS 同构，
 * 由 source_data_app/fpk/tools/check_ui_colors.py 校验防漂移） */
export const UI_COLOR_DEFAULTS: Record<string, Record<string, string>> = {
  default: { bg: '#0C0C0C', text: '#FFFFFF', line: '#949494' },
  card: { bg: '#0C0C0C', head: '#1C54BB', foot: '#2E2E2E', text: '#FFFFFF', div: '#D8D8D8', label: '#66686C', cpu: '#1C9854', mem: '#E6781E' },
  bars: { bg: '#0C0C0C', head: '#1C54BB', foot: '#2E2E2E', text: '#FFFFFF', track: '#DEDEDE', label: '#66686C', cpu: '#1C9854', membar: '#0F6CBD', value: '#303030' },
  dash: { bg: '#000000', accent: '#4F8CFF', sub: '#9EA0A4', time: '#8C8E94', name: '#FAFAFA', track: '#2C2E32' },
}

export type TftColorsOverride = Record<string, string>

// 布局键名 → 模块颜色变量赋值器（与固件 UI_COLOR_KEYS 同构）
const PALETTE_APPLIERS: Record<string, Record<string, (v: number) => void>> = {
  default: { bg: v => { COL_BG = v }, text: v => { COL_WHITE = v }, line: v => { COL_GREY = v } },
  card: {
    bg: v => { COL_BG = v }, head: v => { COL_HEADBG = v }, foot: v => { COL_FOOTBG = v },
    text: v => { COL_WHITE = v }, div: v => { COL_DIV = v }, label: v => { COL_LABEL = v },
    cpu: v => { COL_CPU = v }, mem: v => { COL_MEM = v },
  },
  bars: {
    bg: v => { COL_BG = v }, head: v => { COL_HEADBG = v }, foot: v => { COL_FOOTBG = v },
    text: v => { COL_WHITE = v }, track: v => { COL_TRACK = v }, label: v => { COL_LABEL = v },
    cpu: v => { COL_CPU = v }, membar: v => { COL_MEM_BAR = v }, value: v => { COL_DARKTXT = v },
  },
  dash: {
    bg: v => { COL_DASH_BG = v }, accent: v => { COL_DASH_ACC = v }, sub: v => { COL_DASH_SUB = v },
    time: v => { COL_DASH_TIM = v }, name: v => { COL_DASH_WHT = v }, track: v => { COL_DASH_BARBG = v },
  },
}

// 每帧把当前布局的全部槽位写成 默认 ← colorsOverride（dash 的 accent 还接受旧 accentOverride），
// 未覆盖槽位天然回默认——与固件「先恢复默认再叠加」语义一致
function applyPalette(uiType: string, accentOverride?: string, colorsOverride?: TftColorsOverride): void {
  const defs = UI_COLOR_DEFAULTS[uiType]
  const appliers = PALETTE_APPLIERS[uiType]
  for (const key of Object.keys(appliers)) {
    let hex = defs[key]
    const override = colorsOverride?.[key]
    if (override !== undefined) hex = override
    else if (uiType === 'dash' && key === 'accent' && accentOverride) hex = accentOverride
    const v = hexTo565orNull(hex)
    if (v !== null) appliers[key](v)
  }
}
```

(d) `drawDashData` 去掉第三参（内部改用模块变量 `COL_DASH_ACC`，与固件对齐）：签名改为 `function drawDashData(c: TftCanvas, st: SimState): void`，函数体里 `accColor` 引用全部替换为 `COL_DASH_ACC`（共 4 处：CPU 百分比、CPU 条、内存百分比、内存条）；(e) 两个入口函数改签名并在分发前应用调色板：

```ts
export function renderTftFrame(input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): Uint16Array {
  preloadTftFonts()
  const st = buildState(input)
  const c = new TftCanvas()
  const u = input.uiType
  const uiType = u === 'default' || u === 'bars' || u === 'dash' ? u : 'card'
  applyPalette(uiType, accentOverride, colorsOverride)
  if (uiType === 'default') drawClassicData(c, st)
  else if (uiType === 'bars') drawBarsData(c, st)
  else if (uiType === 'dash') drawDashData(c, st)
  else drawCardData(c, st)
  return c.buf
}

export function drawTftFrameToCanvas(target: HTMLCanvasElement, input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): void {
  /* …原实现仅一处变化：const buf = renderTftFrame(input, accentOverride, colorsOverride)… */
}
```

- [ ] **Step 2: sync 脚本暴露默认表**

`sync_tft_sim.js` 的 `window.FnfoTftSim = {` 块追加一行：

```js
window.FnfoTftSim = {
  preloadTftFonts: preloadTftFonts,
  renderTftFrame: renderTftFrame,
  drawTftFrameToCanvas: drawTftFrameToCanvas,
  fmtRate: fmtRate,
  UI_COLOR_DEFAULTS: UI_COLOR_DEFAULTS
};
```

- [ ] **Step 3: 类型检查 + 重新同步 + 官网构建**

Run: `cd app && npx tsc --noEmit -p tsconfig.app.json`
Expected: 无错误（`MiniScreen.tsx` / `CaseViewer.tsx` 以旧两参调用仍合法，新参数可选）。

Run: `node source_data_app/fpk/tools/sync_tft_sim.js`
Expected: 无输出即成功；`git diff --stat source_data_app/fpk/fnfo/app/tft_sim.py` 显示该文件被重写，`grep -c "UI_COLOR_DEFAULTS" source_data_app/fpk/fnfo/app/tft_sim.py` 期望 ≥2。

Run: `cd app && npm run build`
Expected: 构建成功（官网产物不受签名扩展影响）。

---

### Task 3: bridge 后端（存储 / API / 推送）

**Files:**
- Modify: `source_data_app/fpk/fnfo/app/bridge.py`（`UI_TYPES` 73 行后；`_PC_CONF_KEYS` 78-79 行；THEME 加载区 129-131 行后；`do_POST` 1389-1392 行附近；`snapshot` 1228 行附近；`push_loop` 组包 2122-2129 行；`set_ui_type` 1541 行后）
- Modify: `source_data_app/fpk/fnfo/cmd/main`（`start_process` 环境注入白名单，70-72 行）——**P0：不改此项 NAS 端重启后配色丢失**
- Test: `source_data_app/fpk/tools/test_ui_colors.py`（新建，纯 `python` 可跑，无 pytest 依赖）

**Interfaces:**
- Consumes: 无前置依赖（与 Task 1/2 解耦，可并行）
- Produces（Task 4 Web UI 依赖）:
  - `POST /api/ui_colors`：body `{"ui_type": "card", "colors": {...}}` 全量替换该布局（空对象=重置），或 `{"reset_all": true}`；响应 `{"ok": bool, "error": str, "ui_colors": {...}}`
  - `/api/status` 快照新增字段 `"ui_colors": {layout: {key: "#RRGGBB"}}`（仅覆盖项）
  - 推送 JSON 在有覆盖时携带 `"colors": {key: "#RRGGBB"}`（当前布局）

- [ ] **Step 1: 写失败测试**

创建 `source_data_app/fpk/tools/test_ui_colors.py`：

```python
#!/usr/bin/env python3
"""UI_COLORS 归一化 / 保存 / 推送负载冒烟测试：python source_data_app/fpk/tools/test_ui_colors.py"""
import json, os, sys, tempfile

os.environ["BRIDGE_CONF"] = os.path.join(tempfile.gettempdir(), "fnfo-test-ui-colors.conf")
os.environ["UI_TYPE"] = "card"
os.environ["UI_COLORS"] = json.dumps({
    "card": {"head": "#FF8800"},
    "dash": {"bad": "#123456", "accent": "#22D3EE"},   # bad 键应被清洗
    "nope": {"bg": "#000000"},                          # 未知布局应被清洗
})

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fpk", "fnfo", "app"))
import bridge  # noqa: E402

# 启动加载：非法键/未知布局被清洗，合法项保留
assert bridge.UI_COLORS_CFG == {"card": {"head": "#FF8800"}, "dash": {"accent": "#22D3EE"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"head": "#FF8800", "cpu": "#00AA44"}})
assert ok, err
assert bridge.UI_COLORS_CFG == {"card": {"head": "#FF8800", "cpu": "#00AA44"}}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {}})          # 重置该布局
assert ok and bridge.UI_COLORS_CFG == {}, bridge.UI_COLORS_CFG

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"cpu": "#1C9854"}})  # 等于默认 → 不落库
assert ok and bridge.UI_COLORS_CFG == {}

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"cpu": "#GGGGGG"}})  # 非法 hex → 拒绝
assert not ok and "颜色" in err

ok, err = bridge.set_ui_colors({"ui_type": "card", "colors": {"unknown": "#123456"}})  # 未知键 → 拒绝
assert not ok

ok, err = bridge.set_ui_colors({"reset_all": True})
assert ok and bridge.UI_COLORS_CFG == {}

bridge.set_ui_colors({"ui_type": "dash", "colors": {"accent": "#22D3EE"}})
d = bridge.push_payload(100, 200)
assert d["colors"] == {"accent": "#22D3EE"}, d
os.environ["UI_TYPE"] = "card"  # 当前布局无覆盖
bridge.UI_TYPE = "card"
d = bridge.push_payload(100, 200)
assert "colors" not in d, d

with open(os.environ["BRIDGE_CONF"], encoding="utf-8") as f:
    conf = f.read()
assert "UI_COLORS=" in conf, conf
print("UI_COLORS 冒烟测试全部通过")
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python source_data_app/fpk/tools/test_ui_colors.py`
Expected: FAIL（`AttributeError: module 'bridge' has no attribute 'UI_COLORS_CFG'`）

- [ ] **Step 3: 实现 bridge 后端**

(a) `UI_TYPES`（73 行）之后加默认表与校验器：

```python
# ---- 数据界面 DIY 配色（2.4.0）：默认表与固件 UI_COLOR_KEYS / tftSim.ts UI_COLOR_DEFAULTS 同构 ----
UI_COLOR_DEFAULTS = {
    "default": {"bg": "#0C0C0C", "text": "#FFFFFF", "line": "#949494"},
    "card": {"bg": "#0C0C0C", "head": "#1C54BB", "foot": "#2E2E2E", "text": "#FFFFFF",
             "div": "#D8D8D8", "label": "#66686C", "cpu": "#1C9854", "mem": "#E6781E"},
    "bars": {"bg": "#0C0C0C", "head": "#1C54BB", "foot": "#2E2E2E", "text": "#FFFFFF",
             "track": "#DEDEDE", "label": "#66686C", "cpu": "#1C9854", "membar": "#0F6CBD",
             "value": "#303030"},
    "dash": {"bg": "#000000", "accent": "#4F8CFF", "sub": "#9EA0A4", "time": "#8C8E94",
             "name": "#FAFAFA", "track": "#2C2E32"},
}
UI_COLORS_LIMIT = 64
_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")

def _normalize_ui_colors(data):
    """清洗配色覆盖集：仅保留 (已知布局, 已知键, #RRGGBB, 非默认) 的项；超上限抛 ValueError。"""
    if not isinstance(data, dict):
        return {}
    out, total = {}, 0
    for layout, colors in data.items():
        if layout not in UI_TYPES or not isinstance(colors, dict):
            continue
        cleaned = {}
        for key, val in colors.items():
            if key not in UI_COLOR_DEFAULTS[layout] or not isinstance(val, str) \
                    or not _HEX_COLOR.fullmatch(val):
                continue
            if val.upper() == UI_COLOR_DEFAULTS[layout][key]:
                continue                      # 与默认相同 = 重置，不落库
            cleaned[key] = val.upper()
        if cleaned:
            out[layout] = cleaned
            total += len(cleaned)
    if total > UI_COLORS_LIMIT:
        raise ValueError(f"配色项超过上限 {UI_COLORS_LIMIT}")
    return out

def _load_ui_colors():
    raw = os.environ.get("UI_COLORS", "").strip()
    if not raw:
        return {}
    try:
        return _normalize_ui_colors(json.loads(raw))
    except (ValueError, TypeError):
        return {}                           # 坏 JSON/超上限：静默回空配置

UI_COLORS_CFG = _load_ui_colors()
```

(b) `_PC_CONF_KEYS`（78-79 行）元组加 `"UI_COLORS"`。

(c) `set_ui_type`（1541 行）之后加：

```python
def set_ui_colors(body):
    """状态页 DIY 配色：全量替换某布局覆盖集（空 = 重置该布局），或 reset_all 全清。
    归一化后回写 conf（只存非默认项），下一帧推送即携带当前布局的 colors。"""
    global UI_COLORS_CFG
    if not isinstance(body, dict):
        return False, "请求体必须为 JSON 对象"
    try:
        if body.get("reset_all") is True:
            cfg = {}
        else:
            layout = (body.get("ui_type") or "").strip().lower()
            if layout not in UI_TYPES:
                return False, "未知布局"
            colors = body.get("colors")
            if not isinstance(colors, dict):
                return False, "colors 必须为对象"
            merged = dict(UI_COLORS_CFG)
            merged.pop(layout, None)         # 全量替换语义
            if colors:
                merged[layout] = colors
            cfg = _normalize_ui_colors(merged)
    except ValueError as exc:
        return False, str(exc)
    UI_COLORS_CFG = cfg
    _rewrite_conf("UI_COLORS", json.dumps(UI_COLORS_CFG, separators=(",", ":")))
    log(f"数据界面配色已更新: {UI_COLORS_CFG}")
    return True, ""
```

注意：`_rewrite_conf` 在 1511 行定义、`log` 更早，模块级 `UI_COLORS_CFG` 加载（步骤 a）必须放在 `import re` 之后即可（不依赖 log）；`_normalize_ui_colors` 抛 ValueError 只在 set 路径需要区分，加载路径静默。

(d) `do_POST` 的 `/api/ui_type` 分支后加：

```python
            elif path == "/api/ui_colors":
                body = self.read_json()
                ok, err = set_ui_colors(body)
                self.send_json(200 if ok else 400,
                               {"ok": ok, "error": err, "ui_colors": UI_COLORS_CFG})
```

(e) `snapshot()` 的 `"ui_type": UI_TYPE,` 后加 `"ui_colors": UI_COLORS_CFG,`。

(f) `push_loop` 组包（2122-2129 行）抽成可测函数并携带 colors：

```python
def push_payload(rx, tx):
    d = dict(
        ip=lan_ip(), port=5666,
        cpu=cpu_usage(), mem=mem_pct(),
        cputemp=cpu_temp(), uptime=uptime_s(),
        rx=rx, tx=tx, ts=int(time.time()), online=True,
        uiType=UI_TYPE,
        name=DEVICE_NAME,
    )
    colors = UI_COLORS_CFG.get(UI_TYPE)      # 只携带当前布局的覆盖色
    if colors:
        d["colors"] = colors
    return d
```

`push_loop` 内 `d = dict(...)` 原 8 行替换为 `d = push_payload(rx, tx)`。

(g) `cmd/main` 环境注入白名单追加 `UI_COLORS`（**P0，缺了此项 NAS 端重启后配色丢失**）：`start_process` 的 nohup 环境列表（70-72 行）改为：

```bash
    SERIAL_DEV="${SERIAL_DEV}" UI_TYPE="${UI_TYPE}" THEME="${THEME}" \
        SERIAL_PUSH="${SERIAL_PUSH:-1}" BLE_PUSH="${BLE_PUSH:-0}" \
        BLE_ADAPTER="${BLE_ADAPTER}" BLE_DEVICE_ADDR="${BLE_DEVICE_ADDR}" \
        UI_COLORS="${UI_COLORS:-}" \
        DBUS_SYSTEM_BUS_ADDRESS="${DBUS_SYSTEM_BUS_ADDRESS:-unix:path=/var/run/dbus/system_bus_socket}" \
        BRIDGE_CONF="${CONF_FILE}" BRIDGE_VERSION="${APPVER:-unknown}" \
        nohup "${py}" -u "${TRIM_APPDEST}/bridge.py" >> "${RUN_LOG}" 2>&1 &
```

conf 经 `. "${CONF_FILE}"` source 后 `UI_COLORS` 已是 shell 变量，此处注入环境供 bridge.py 启动读取；`:-` 缺省为空串走空配置。回退安全：2.3.3 的旧 main 不含此行、旧 bridge.py 不读该键（Global Constraints 回退路径）。

- [ ] **Step 4: 跑测试确认通过**

Run: `python source_data_app/fpk/tools/test_ui_colors.py`
Expected: `UI_COLORS 冒烟测试全部通过`

- [ ] **Step 5: HTTP 冒烟**

Run（PowerShell/bash 二选一，先起服务）：
```bash
BRIDGE_CONF=/tmp/fnfo-http-test.conf STATUS_PORT=18964 python -c "
import sys; sys.path.insert(0, 'source_data_app/fpk/fnfo/app')
import bridge; bridge.start_status_server(); bridge.push_loop()"
```
另开终端：
```bash
curl -s -X POST http://127.0.0.1:18964/api/ui_colors -H 'Content-Type: application/json' \
  -d '{"ui_type":"dash","colors":{"accent":"#22D3EE"}}'
curl -s http://127.0.0.1:18964/api/status
```
Expected: POST 返回 `{"ok": true, ..., "ui_colors": {"dash": {"accent": "#22D3EE"}}}`；status 快照含同名 `ui_colors` 字段（串口未接时推送失败日志属正常，不影响 API 验证）。

**重启保留（对应 P0 修复的回归验证）**：杀掉进程按 Task 3 Step 5 同样命令重启，再 `curl -s http://127.0.0.1:18964/api/status` —— `ui_colors` 必须仍是 `{"dash": {"accent": "#22D3EE"}}`（conf 回写 + `cmd/main` 注入白名单两端都生效；exe 侧验证 `fnfo-pc.conf` 含 `UI_COLORS=` 行且重启 exe 后保留）。

---

### Task 4: 状态页配色编辑区（bridge.py 内嵌 Web UI）

**Files:**
- Modify: `source_data_app/fpk/fnfo/app/bridge.py`（CSS 区 453-484 行附近；「数据界面」卡片 HTML 604-638 行；JS 区 `renderSimCanvases` 922-927 行、`selectUiType` 938-951 行、`refresh` 轮询 846-850 行附近、仿真初始化 1039-1044 行附近）

**Interfaces:**
- Consumes: Task 2 的 `window.FnfoTftSim.UI_COLOR_DEFAULTS` 与 `drawTftFrameToCanvas` 第三参；Task 3 的 `POST /api/ui_colors` 与快照 `ui_colors`
- Produces: 无（终端用户功能）

- [ ] **Step 1: HTML——卡片内选择器下方插入**

`</div>`（ui-picker 结束，638 行）与卡片结束 `</div>`（639 行）之间插入：

```html
      <div class="ui-colors" id="ui_colors">
        <div class="ui-colors-head">
          <span class="ui-colors-title" id="ui_colors_title">配色</span>
          <button type="button" class="btn" id="ui_colors_reset_all" type="button">全部重置</button>
          <button type="button" class="btn" id="ui_colors_reset_layout" type="button">重置本布局</button>
        </div>
        <div class="ui-color-rows" id="ui_color_rows"></div>
      </div>
```

- [ ] **Step 2: CSS——`.ui-opt` 样式块（461-484 行）之后追加**

```css
  /* ---------------- 数据界面配色（DIY） ---------------- */
  .ui-colors { margin-top: 12px; border-top: 1px solid var(--line, #2a2f36); padding-top: 10px; }
  .ui-colors-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
  .ui-colors-title { font-size: 13px; color: var(--text-2); margin-right: auto; }
  .ui-color-rows { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 6px 14px; }
  .ui-color-row { display: flex; align-items: center; gap: 8px; min-height: 30px; position: relative; }
  .ui-color-swatch { width: 22px; height: 22px; border-radius: 6px; border: 1px solid var(--line, #2a2f36); cursor: pointer; padding: 0; flex: 0 0 auto; }
  .ui-color-name { font-size: 12px; color: var(--text-2); white-space: nowrap; }
  .ui-color-hex { font-size: 11px; color: var(--text-3); }
  .ui-color-revert { margin-left: auto; font-size: 11px; padding: 2px 8px; }
  .ui-color-picker { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
```

- [ ] **Step 3: JS——编辑器逻辑（「数据界面」JS 段 906 行起之后追加）**

```js
/* ---------------- 数据界面配色（DIY）：与 /api/ui_colors 对账 ---------------- */
var UI_COLOR_LABELS = {
  default: { bg: "背景", text: "文字", line: "分隔线" },
  card: { bg: "背景", head: "顶栏", foot: "页脚", text: "文字", div: "中缝分隔线", label: "标签", cpu: "CPU", mem: "内存" },
  bars: { bg: "背景", head: "顶栏", foot: "页脚", text: "文字", track: "进度条轨道", label: "标签", cpu: "CPU 进度条", membar: "内存进度条", value: "温度/网速" },
  dash: { bg: "背景", accent: "点缀", sub: "标签/网速", time: "时钟", name: "设备名/IP", track: "进度条轨道" }
};
var uiColors = {};                // 服务器快照（覆盖集）
var uiColorsEdit = {};            // 编辑中本地态 {layout:{key:hex}}（优先于快照显示）
var uiColorsPending = false;      // 保存进行中：轮询不得用快照覆盖编辑态
var uiColorsSaveTimer = null;

function simColorsFor(uiType) {
  var edit = uiColorsEdit[uiType] || uiColors[uiType];
  return (edit && Object.keys(edit).length) ? edit : undefined;
}
function renderColorRows() {
  if (!window.FnfoTftSim || !window.FnfoTftSim.UI_COLOR_DEFAULTS) return;
  var layout = currentUiType;
  var defs = window.FnfoTftSim.UI_COLOR_DEFAULTS[layout];
  var eff = Object.assign({}, defs, uiColors[layout] || {}, uiColorsEdit[layout] || {});
  var wrap = document.getElementById("ui_color_rows");
  wrap.textContent = "";
  Object.keys(defs).forEach(function (key) {
    var custom = eff[key].toUpperCase() !== defs[key].toUpperCase();
    var row = document.createElement("div");
    row.className = "ui-color-row";
    row.dataset.key = key;
    row.dataset.layout = layout;
    var swatch = document.createElement("button");
    swatch.type = "button";
    swatch.className = "ui-color-swatch";
    swatch.style.background = eff[key];
    swatch.setAttribute("aria-label", "更换" + (UI_COLOR_LABELS[layout][key] || key));
    var picker = document.createElement("input");
    picker.type = "color";
    picker.className = "ui-color-picker";
    picker.value = eff[key].toUpperCase();
    swatch.addEventListener("click", function () { picker.click(); });
    picker.addEventListener("input", function () { onUiColorInput(row, picker.value); });
    row.appendChild(swatch); row.appendChild(picker);
    var name = document.createElement("span");
    name.className = "ui-color-name";
    name.textContent = UI_COLOR_LABELS[layout][key] || key;
    row.appendChild(name);
    var hex = document.createElement("code");
    hex.className = "ui-color-hex";
    hex.textContent = eff[key].toUpperCase();
    row.appendChild(hex);
    if (custom) {
      var revert = document.createElement("button");
      revert.type = "button";
      revert.className = "btn ui-color-revert";
      revert.textContent = "恢复";
      revert.addEventListener("click", function () { onUiColorRevert(layout, key); });
      row.appendChild(revert);
    }
    wrap.appendChild(row);
  });
  document.getElementById("ui_colors_title").textContent = "配色 · " + UI_LAYOUT_NAMES[layout];
}
function onUiColorInput(row, value) {
  var layout = row.dataset.layout, key = row.dataset.key;
  if (!uiColorsEdit[layout]) uiColorsEdit[layout] = {};
  uiColorsEdit[layout][key] = value.toUpperCase();
  row.querySelector(".ui-color-swatch").style.background = value;
  row.querySelector(".ui-color-hex").textContent = value.toUpperCase();
  if (!row.querySelector(".ui-color-revert")) renderColorRows();   // 补「恢复」按钮
  clearTimeout(uiColorsSaveTimer);
  uiColorsSaveTimer = setTimeout(function () { saveUiColors(layout); }, 300);
  renderSimCanvases();
}
function onUiColorRevert(layout, key) {
  if (uiColorsEdit[layout]) delete uiColorsEdit[layout][key];
  else if (uiColors[layout]) { delete uiColors[layout][key]; saveUiColors(layout); }
  renderColorRows(); renderSimCanvases();
}
function saveUiColors(layout) {
  uiColorsPending = true;
  fetch("/api/ui_colors", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ui_type: layout, colors: uiColorsEdit[layout] || {} })
  }).then(function (r) { return r.json(); }).then(function (resp) {
    uiColorsPending = false;
    if (!resp.ok) { toast("配色保存失败：" + (resp.error || ""), true); return; }
    uiColors = resp.ui_colors || {};
    delete uiColorsEdit[layout];
    renderColorRows(); renderSimCanvases();
  }).catch(function () {
    uiColorsPending = false;
    toast("配色保存失败：无法连接", true);
  });
}
function requestUiColorsReset(all) {
  uiColorsPending = true;
  fetch("/api/ui_colors", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(all ? { reset_all: true } : { ui_type: currentUiType, colors: {} })
  }).then(function (r) { return r.json(); }).then(function (resp) {
    uiColorsPending = false;
    if (!resp.ok) { toast("重置失败：" + (resp.error || ""), true); return; }
    uiColors = resp.ui_colors || {};
    uiColorsEdit = {};
    renderColorRows(); renderSimCanvases();
    toast(all ? "全部配色已重置为默认" : "该布局配色已重置为默认");
  }).catch(function () { uiColorsPending = false; toast("重置失败：无法连接", true); });
}
document.getElementById("ui_colors_reset_layout").addEventListener("click", function () { requestUiColorsReset(false); });
document.getElementById("ui_colors_reset_all").addEventListener("click", function () { requestUiColorsReset(true); });
```

(d) 修改既有 4 处：`renderSimCanvases`（922-927 行）绘制调用改为 `window.FnfoTftSim.drawTftFrameToCanvas(opt.querySelector("canvas"), simInputFor(opt.dataset.value), undefined, simColorsFor(opt.dataset.value));`；`selectUiType` 末尾加 `renderColorRows();`；`refresh` 的轮询对账（846-850 行）改为：

```js
    lastServerUiType = s.ui_type;
    if (!uiColorsPending && JSON.stringify(s.ui_colors || {}) !== JSON.stringify(uiColors)) {
      uiColors = s.ui_colors || {};
      renderColorRows();
    }
    if (s.metrics) latestMetrics = s.metrics;
    if (!uiPendingValue && s.ui_type !== currentUiType) selectUiType(s.ui_type, true);
    else renderSimCanvases();
```

仿真初始化处（`initTftSim` 内 `preloadTftFonts()` 后）加 `renderColorRows();`。

- [ ] **Step 4: 页面冒烟验证**

Run（服务起法同 Task 3 Step 5）：浏览器打开 `http://127.0.0.1:18964/`，在「数据界面」卡片：切换 4 款布局确认色板行数 = 3/8/9/6；改一个色 → 缩略图即时变化、300ms 后 conf 出现 `UI_COLORS=`；点「恢复」→ 行恢复默认；「重置本布局」→ 该布局覆盖清空；刷新页面后配色保留。宽 780px 窗口（exe 默认）无横向滚动条。

> 实施增补（2026-12-21）：原生 `<input type=color>` 弹窗形态由浏览器控制、无法指定默认模式，配色弹窗改为**页面内自定义取色器**（SV 色板 + 色相条 + 底部 HEX 输入，打开即聚焦全选，回车/完成/点击外部/Esc 关闭），交互语义（拖动实时预览 + 300ms 防抖保存）不变。
> 实施增补 2（2026-12-21 晚，修复真机反馈「选色无效果」三个 bug）：① 弹窗打开时的初始化渲染不再触发自动保存，保存回调重建行后按 `(layout,key)` 现查 DOM 而非缓存行引用；② 保存提交 = 服务端快照 ∪ 编辑态合并（整布局替换语义下不再丢同布局已存键）；③ 首次快照到达前禁止编辑。回归：真机 COM4 选色 → 屏幕变色全链路通过。
> 实施增补 3（2026-12-21 晚，固件 2.3.6）：布局选择只标 1/2/3/4（选择器/配色标题不再出现布局中文名）；card 槽位调整：移除 `bg`，`text` 拆为只管顶栏/页脚文字的「顶栏页脚文字」与独立「中间」槽位（`mid`，固件 `COL_CARD_TXT`/`COL_CARD_MID` 两个独立变量），标签重命名：div=竖直中缝 / label=CPU内存文字 / cpu=CPU值 / mem=内存值。默认表仍 26 槽位（check_ui_colors.py 通过）。

---

### Task 5: 模拟器参数 / 一致性校验 / 版本与文档

**Files:**
- Modify: `source_data_app/bridge/fnos_sim.py`（参数区 40-41 行、组包 78-83 行）
- Create: `source_data_app/fpk/tools/check_ui_colors.py`
- Modify: `source_data_app/fpk/fnfo/manifest`（`version=2.3.3` → `2.4.0`）
- Modify: `README.md`（数据协议段，80 行附近）、`esp32_screen/esp32c3_mini_0.96tft/README.md`（§3 字段表 109 行附近、§4 命令、211 行特性列表）、`source_data_app/fpk/fnfo/README.md`

**Interfaces:**
- Consumes: Task 1 的固件表、Task 2 的 TS 默认表
- Produces: `python source_data_app/bridge/fnos_sim.py <串口> <uiType> '<colors-json>'` 第三位置参数；`python source_data_app/fpk/tools/check_ui_colors.py` 退出码 0/1

- [ ] **Step 1: fnos_sim.py 支持配色注入**

用法文案（40-41 行）改为：

```python
        print("用法: python fnos_sim.py <串口> [uiType] [colorsJSON]   例如 COM5 或 /dev/ttyACM0")
        print("uiType: default / card / bars / dash，或 cycle 每 8 秒轮播四种界面")
        print('colorsJSON: 可选，该布局的配色覆盖，如 \'{"head":"#FF8800"}\'（固件 2.3.5+ 生效）')
```

组包前解析（`ui_type = ...` 之后）：

```python
    colors_arg = sys.argv[3] if len(sys.argv) > 3 else ""
    if colors_arg:
        try:
            colors = json.loads(colors_arg)
            if not isinstance(colors, dict):
                raise ValueError
        except ValueError:
            print("colorsJSON 解析失败：必须是 JSON 对象，如 '{\"head\":\"#FF8800\"}'")
            sys.exit(2)
    else:
        colors = None
```

组包（78-83 行）`line = json.dumps(dict(` 块改为：

```python
            line = json.dumps(dict(
                ip="192.168.5.135", port=5666,
                cpu=st["cpu"], mem=st["mem"], cputemp=st["temp"],
                uptime=st["up"], rx=int(st["rx"]), tx=int(st["tx"]),
                ts=int(time.time()), online=True, uiType=ui_type,
                name="fnos", colors=colors,
            ), separators=(",", ":"))
```

（`colors=None` 时 `json.dumps` 输出 `null`，固件 `as<JsonObjectConst>` 对 null 得到空对象 → 等价默认，兼容无碍。）

- [ ] **Step 2: 一致性校验脚本**

创建 `source_data_app/fpk/tools/check_ui_colors.py`：

```python
#!/usr/bin/env python3
"""校验固件 fnfo20.ino 的 UI_COLOR_KEYS 与官网 tftSim.ts 的 UI_COLOR_DEFAULTS 完全一致。
用法: python source_data_app/fpk/tools/check_ui_colors.py  （退出码 0=一致，1=漂移）"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TS = ROOT / "app" / "src" / "lib" / "tftSim.ts"
INO = ROOT / "esp32_screen" / "esp32c3_mini_0.96tft" / "firmware" / "fnfo20" / "fnfo20.ino"

def ts_defaults():
    src = TS.read_text(encoding="utf-8")
    m = re.search(r"export const UI_COLOR_DEFAULTS[^=]*=\s*\{(.*?)\n\}", src, re.S)
    if not m:
        raise SystemExit("tftSim.ts 未找到 UI_COLOR_DEFAULTS")
    out = {}
    for layout, block in re.findall(r"(\w+):\s*\{([^}]*)\}", m.group(1)):
        out[layout] = {k: "#" + v.upper() for k, v in re.findall(r"(\w+):\s*'#([0-9A-Fa-f]{6})'", block)}
    return out

def ino_keys():
    src = INO.read_text(encoding="utf-8")
    m = re.search(r"UI_COLOR_KEYS\[\]\s*=\s*\{(.*?)\};", src, re.S)
    if not m:
        raise SystemExit("fnfo20.ino 未找到 UI_COLOR_KEYS")
    out = {}
    for layout, key, r, g, b in re.findall(
            r'\{"(\w+)",\s*"(\w+)",\s*&\w+,\s*COL565\((\d+),\s*(\d+),\s*(\d+)\)\}', m.group(1)):
        out.setdefault(layout, {})[key] = "#%02X%02X%02X" % (int(r), int(g), int(b))
    return out

ts, ino = ts_defaults(), ino_keys()
if ts == ino:
    n = sum(len(v) for v in ts.values())
    print(f"配色默认表一致（{len(ts)} 布局 / {n} 槽位）")
    sys.exit(0)
for layout in sorted(set(ts) | set(ino)):
    for key in sorted(set(ts.get(layout, {})) | set(ino.get(layout, {}))):
        a, b = ts.get(layout, {}).get(key), ino.get(layout, {}).get(key)
        if a != b:
            print(f"漂移: {layout}.{key}: tftSim={a} ino={b}")
sys.exit(1)
```

Run: `python source_data_app/fpk/tools/check_ui_colors.py`
Expected: `配色默认表一致（4 布局 / 26 槽位）`

- [ ] **Step 3: 版本与三处 README**

`source_data_app/fpk/fnfo/manifest`：`version=2.3.3` → `version=2.4.0`。

根 `README.md` 数据协议段首句字段列表加入 `colors`，并在该段末追加：

```markdown
`colors` 为可选 DIY 配色字段（2.4.0 桥 / 2.3.5 固件起）：只携带当前 `uiType` 布局的
`#RRGGBB` 覆盖键值，固件逐键校验、缺省或非法回默认；旧固件忽略该字段，旧桥不发则恒默认。
```

`esp32_screen/esp32c3_mini_0.96tft/README.md` §3 字段表（109 行样式）追加一行：

```markdown
| colors | 数据界面配色覆盖（可选） | 当前 uiType 布局的 `#RRGGBB` 键值对象（键见各布局），2.3.5 起支持；缺省/非法回默认，status 命令以 `colors_set` 回报生效键数 |
```

211 行特性列表追加：

```markdown
- **界面 DIY 配色（colors）**：2.3.5 起数据页颜色可被推送 JSON 的 `colors` 字段按布局覆盖，
  状态页色板取色、单键恢复、整布局/全部重置，重启桥与屏幕后保留
```

`source_data_app/fpk/fnfo/README.md` 功能说明处追加一句：

```markdown
状态页「数据界面」卡片支持每布局 DIY 配色（色板取色、单键恢复、重置默认），
经推送 JSON 的 `colors` 字段下发，需固件 2.3.5+。
```

---

### Task 6: 端到端验收（真机，用户执行）

**Files:** 无代码改动（验收任务）

- [ ] **Step 1:** 烧录 `dist/bin-v2.3.5/fnfo-esp32c3-v2.3.5-merged.bin`（烧录工具/地址见固件 README §烧录）。
- [ ] **Step 2:** fnOS 应用中心更新 fpk 2.4.0（或 Windows 换 exe 2.4.0），状态页「数据界面」→ 逐布局改色，确认屏幕 **1 秒内**生效。
- [ ] **Step 3:** `POST /api/screenshot` 回读 PNG 与状态页缩略图逐布局比对，颜色一致。
- [ ] **Step 4:** 重置回归：单键「恢复」→ 仅该键回默认；「重置本布局」→ 该布局回默认；「全部重置」→ 四布局全默认；改色后重启 bridge 服务与屏幕，配色保留（conf 回写生效）。
- [ ] **Step 5:** 兼容矩阵四组合各过一遍：新桥+新固件（全功能）；新桥+2.3.4 固件（配色不生效但显示正常无报错）；旧桥+新固件（恒默认）；`python source_data_app/bridge/fnos_sim.py <串口> card '{"head":"#FF8800"}'` 验证模拟数据源染色路径。

## Self-Review 记录

- **Spec 覆盖**：需求四条（每界面 DIY、按现有颜色种类、可更换、重置默认）+ bin 固件支持 → Task 1-6 全覆盖；「先按照当前界面已有的颜色种类来」→ Global Constraints 26 槽表 + 每布局槽位行数验证（Task 4 Step 4）。
- **占位符扫描**：无 TBD/TODO；所有代码步骤给出完整代码或精确到行的改法；文档步骤给出逐字文案。
- **类型一致性**：`colorsOverride`（TS 第三参）↔ `simColorsFor`（JS 第三参）↔ `d["colors"]`（Python dict）↔ 固件 `JsonObjectConst` 逐键 `#RRGGBB`，命名一致；`UI_COLOR_DEFAULTS` 在 TS / JS(window.FnfoTftSim) / Python 校验脚本三处同名同构。
- **兼容性专项 review（2026-12-21 第二轮）**：逐行核对 `fnfo20.ino` 颜色引用（18 个待变量化颜色的全部引用点 = 4 个数据页绘制函数 + 待机页顶栏 1 处）、`cmd/main` 环境注入白名单、`_PC_CONF_KEYS`、conf 回写/读取两端、BLE 1400B 缓冲、固件 JSON 解析防御（null/非对象/非字符串/非法 hex 全路径回退）。发现 2 缺口并修复：① P0 `cmd/main` 白名单缺 `UI_COLORS`（NAS 端重启丢失，已加 Task 3 Step 3g + 重启保留验证）；② P1 待机页顶栏 `COL_HEADBG` 被 DIY 渗透（已加固定常量 `COL_IDLE_HEAD` 解耦，Task 1 Step 2/3）。升级/回退路径四条全部确认安全并写入 Global Constraints。
