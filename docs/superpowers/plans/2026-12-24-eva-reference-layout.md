# EVA 唯一参考布局落地实施计划

> 执行约束：本会话内联执行（用户明确禁止子代理；本机 `AGENTS.md` 与当前工作区约束禁止未授权的 `git add`/`commit`/分支或 worktree 操作）。步骤中的验证命令必须真实执行，不执行 Git 写入步骤。

**Goal:** 将 `eva_preview` 唯一参考数据屏作为第 5 个数据界面 `uiType="eva"`（界面 5）落地到正式固件、状态页、模拟器与官网，并支持现有 DIY 配色和持久化。

**Architecture:** 正式绘制唯一事实源为 `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_eva01_reference.h`（由现有参考头文件迁移为生产头文件，绘制坐标不变）；`fnfo20`（支持 7 槽 DIY 配色）与 `robot_card`（固定参考配色）各自持有经校验字节一致的副本并调用 `fnfo_eva_ui::drawEvaData`。状态页与官网仿真在 `app/src/lib/tftSim.ts` 中实现同坐标、同字库绘制，并用测试与机械生成自头文件的 `eva_preview` 场景逐像素比对。

**Tech Stack:** Arduino C++17（ESP32-C3、Arduino_GFX、U8g2、ArduinoJson）、Python 3.12（`bridge.py`、HTTP 状态页、测试）、TypeScript/React/Vite（官网与 `tftSim.ts`）、原生 JS（状态页内嵌脚本）、Node.js + 本机 Chrome headless CDP（视觉与交互核验）。

## Global Constraints

- `uiType` 新值严格为 `"eva"`，布局选择器沿用纯序号风格：依次为 `1/2/3/4/5`（`default/card/bars/dash/eva`）。
- EVA 屏幕文字：`fnOS`、时钟、`CPU`、`内存`、百分比、`IP`（按后续用户要求已去掉 `SYS` 与 `SYNC OK`）；不出现 `EVA`/`01` 字样。屏幕上的 `EVA` 名称只用于界面标识与代码标识。
- EVA 默认 7 色严格取自 `SCREEN_THEMES.classic`：
  - `bg=#1B1028` `panel=#2D1A44` `purple=#9359E2` `lime=#18C96B` `orange=#F59216` `text=#FFFFFF` `dim=#422863`。
- `fnfo20` 版本升为 `2.3.9`；fpk/exe 统一版本升为 `2.4.1`（`manifest` 与 `app/src/config.ts`）；外壳 STL 版本不动。
- 兼容性：旧固件收到 `uiType="eva"` 回退 `card` 并忽略 EVA `colors`；旧桥不发 `colors` 时新固件恒默认色；待机页与现有 1–4 布局像素和配色不变。
- 持久化：`UI_TYPE=eva` 与 `UI_COLORS` 均须跨 FPK 重启和 EXE 重启保留（修复 `update_conf` 丢弃 `UI_COLORS` 的现有缺陷）。
- 不刷写真实硬件；固件须在本机用 Arduino CLI 全量编译通过（`fnfo20` 2.3.9 与 `robot_card`）。

---

### Task 1: 先写失败测试（RED）

**Files:**
- Modify: `source_data_app/fpk/tools/check_ui_colors.py`
- Create: `source_data_app/fpk/tools/test_eva_layout.py`
- Create: `source_data_app/fpk/tools/test_eva_sim.mjs`

**Interfaces:**
- `check_ui_colors.py`：校验 `tftSim.ts`、`fnfo20.ino`、`bridge.py` 三处 `UI_COLOR_DEFAULTS` / `UI_COLOR_KEYS` 一致；`eva` 默认色与 `screen-engine.js` `SCREEN_THEMES.classic` 一致；`UI_TYPES` 与默认表键集合一致；正式头文件与 `robot_card`、`eva_preview` 镜像字节一致；调用 `node source_data_app/fpk/tools/sync_tft_sim.js --check` 校验 `tft_sim.py` 与 `tftSim.ts` 字节级同步。
- 实现期补充契约（已由测试锁定）：参考稿原 `ipFontFor` 残留 `10x20` 字体量宽且阈值 `64` 把 `192.168.1.6`（66px）误降小字，正式版改为显式用 `6x13B` 量宽且阈值 `≤70px`（含 `192.168.1.6` 大字 + `x=78` 橙色指示块，更宽 IP 降 `5x8` 不画指示块）。E 外壳联动只恢复“由 E 自动切换”的布局，不覆盖用户已选或期间手改的 `uiType`。
- `test_eva_layout.py`：无第三方测试框架依赖，`python` 直接运行；覆盖桥端 `eva` 切换、`UI_TYPE`/`UI_COLORS` 持久化、`push_payload`、非法键拒绝、7 个色槽标签、状态页第 5 项 HTML/JS、1.0 独立脚本白名单、`app_helper.sh update_conf` 重启保留。
- `test_eva_sim.mjs`：用 `typescript.transpileModule` 内存加载 `tftSim.ts` + `u8g2Fonts.ts`；运行 `eva_preview/concept/generate_screen_assets.py` 后用 `PixelCanvas` + `runEvaScene` 对比 `renderTftFrame`：
  - 全部 12 段阈值边界（`[0,4,5,12,13,20,21,29,30,37,38,45,46,54,55,62,63,70,71,79,80,87,88,95,96,100]`）与浮点四舍五入输入；
  - 短 IP（`6x13B` + 橙色指示块）与长 IP（降 `5x8`）、`--`、临界宽度；
  - `ts=0` 空时钟、UTC+8 跨日边界、随机正常时间戳；
  - 默认 `classic`、参考 `dark` 7 色全量覆盖、部分覆盖、未知键、非法 hex 覆盖（验证非法值回默认而非残留上一帧）；
  - 参考侧 `missingChars` 为空、常规样本文字框无重叠，并对高负载段颜色做像素探针断言。

**Verify RED:**
- `python source_data_app/fpk/tools/check_ui_colors.py` → 非零退出（缺 `eva`）。
- `python source_data_app/fpk/tools/test_eva_layout.py` → 断言失败（`eva` 不在 `UI_TYPES`）。
- `node source_data_app/fpk/tools/test_eva_sim.mjs` → 失败（`renderTftFrame` 不识别 `eva` 或像素不符）。

---

### Task 2: 生产头文件与两套固件集成（GREEN-1）

**Files:**
- Create: `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/ui_eva01_reference.h`（规范源）
- Create: `esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/ui_eva01_reference.h`（同步镜像）
- Modify: `eva_preview/firmware/ui_eva01_reference.h`（改为由生成脚本同步的镜像）
- Modify: `eva_preview/concept/generate_screen_assets.py`（从规范源同步两份镜像，再生成 `screen-scenes.js` 并做 RISC-V 交叉语法检查）
- Modify: `esp32_screen/esp32c3_mini_0.96tft/firmware/fnfo20/fnfo20.ino`
- Modify: `esp32_screen/esp32c3_mini_0.96tft/firmware/robot_card/robot_card.ino`
- Modify: `esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh`（把 `ui_eva01_reference.h` 一并复制进临时 sketch）

**Firmware contracts:**
- `#include "ui_eva01_reference.h"` 位于 `<U8g2lib.h>` / `<Arduino_GFX_Library.h>` 之后。
- `fnfo20`：`uiType` 白名单加入 `"eva"`，`draw()` 分派 `else if (uiType == "eva") drawEvaData();`；7 个独立变量 `COL_EVA_BG/PANEL/PURPLE/LIME/ORANGE/TEXT/DIM` 加入 `UI_COLOR_KEYS`（`layout="eva"`），与 `tftSim.ts` 的 `PALETTE_APPLIERS.eva` 一一对应。
- `drawEvaData()` 组装 `EvaPal` 与 `EvaData`：`cpuS/memS` 保持现有四舍五入百分比字符串，`d.cpu/d.mem` 为同一四舍五入整数，`clockText` 复用 dash 的 UTC+8 逻辑（`tsSec<=0` 时为空串）。
- `robot_card`：白名单和 `draw()` 同样支持 `"eva"`，用固定参考 `EvaPal` 调用同一头文件；不新增 BLE 或 DIY 协议。
- 两份 `.ino` 与头文件均用本机 Arduino CLI 编译通过（`fnfo20` 经 `build.sh 2.3.9` 产出到 `dist/bin-v2.3.9`；`robot_card` 用同一 FQBN 直接 `arduino-cli compile` 验证）。

---

### Task 3: 像素仿真、桥端与状态页（GREEN-2）

**Files:**
- Modify: `app/src/lib/tftSim.ts`
- Modify: `source_data_app/fpk/tools/sync_tft_sim.js`（生成说明更新为五种界面）
- Regenerate: `source_data_app/fpk/fnfo/app/tft_sim.py`（运行同步脚本生成，不手改）
- Modify: `source_data_app/fpk/fnfo/app/bridge.py`
- Modify: `source_data_app/fpk/fnfo/app/scripts/app_helper.sh`
- Modify: `source_data_app/bridge/fnos_bridge.py`
- Modify: `source_data_app/bridge/fnos_sim.py`

**Contracts:**
- `tftSim.ts`：
  - 7 个独立 `COL_EVA_*` 变量、`UI_COLOR_DEFAULTS.eva`（顺序 `bg, panel, purple, lime, orange, text, dim`）与 `PALETTE_APPLIERS.eva`。
  - `applyPalette` 对非法覆盖值回退该键默认值，消除跨帧残留。
  - `drawEvaData(c, st)` 严格按参考头文件坐标调用现有 `printInkLeft/Right/Center` 与 `TftCanvas`；`renderTftFrame` 接受 `u === 'eva'`。
- `bridge.py`：
  - `UI_TYPES = ("default", "card", "bars", "dash", "eva")`；`UI_COLOR_DEFAULTS` 增加 `eva` 7 键（总计 36 键，低于上限 64）。
  - HTML 增加 `data-value="eva"` 的 `aria-label="布局 5"` 缩略图按钮，名称 `5`；`UI_LAYOUT_NAMES` 增加 `eva: "5"`；`UI_COLOR_LABELS.eva` 7 个中文标签。
  - EXE 默认窗口宽改为 `960`，使 5 张 160px 缩略图（5×160 + 4×12 + 边距）默认单行无箭头完整显示；窄窗口继续用既有横向滚动/悬浮箭头。
  - 模块 docstring 与相关注释更新为五布局及 EVA 需固件 2.3.9+（旧固件回退 `card`）。
- `app_helper.sh`：`update_conf` 读取并保留 `UI_COLORS`（`%q` 安全写入），确保 `cmd/main` 重启不丢配色。
- `fnos_bridge.py` / `fnos_sim.py`：`UI_TYPES` 加 `eva`，帮助文案更新为五种布局及 `eva` 需 2.3.9+。

---

### Task 4: 官网集成与版本文档

**Files:**
- Modify: `app/src/lib/screenLayout.ts`（`UiType` 加 `'eva'`，注释更新为 1–5）
- Modify: `app/src/components/MiniScreen.tsx`（第 5 个按钮 `5` / `EVA 参考布局`，`grid-cols-5`）
- Modify: `app/src/sections/Hero.tsx`（5 款布局）
- Modify: `app/src/sections/Protocol.tsx`（`uiType` 增加 `/ eva`）
- Modify: `app/src/components/CaseViewer.tsx`（注释更新为 1/2/3/4/5；选中 E 外壳时自动切到 `eva` 屏，离开 E 且当前仍为 `eva` 时恢复之前非 E 布局）
- Modify: `app/src/sections/Showcase.tsx`（E 卡片说明补充配套参考屏）
- Modify: `app/src/config.ts`（`APP_VERSION='2.4.1'`、`FW_VERSION='2.3.9'`）
- Modify: `source_data_app/fpk/fnfo/manifest`（`version=2.4.1`）
- Modify: `eva_preview/index.html`、`eva_preview/README.md`、`README.md`、`esp32_screen/esp32c3_mini_0.96tft/README.md`、`source_data_app/fpk/fnfo/README.md`（布局数、协议、版本、集成状态与兼容性说明；注明尚未刷写真机）

---

### Task 5: 全量验证、构建与视觉核验

1. 单元与一致性测试：
   - `python source_data_app/fpk/tools/check_ui_colors.py`
   - `python source_data_app/fpk/tools/test_ui_colors.py`
   - `python source_data_app/fpk/tools/test_eva_layout.py`
   - `node source_data_app/fpk/tools/test_eva_sim.mjs`
   - 固件像素 C++ 侧验证：编译主机端或 RISC-V 全量固件成功；`generate_screen_assets.py` 自带 `riscv32-esp-elf-g++ -Wall -Wextra -Werror` 通过。
2. 前端质量：
   - `cd app && npm run lint && npm run build`
3. 本机打包产物：
   - `bash esp32_screen/esp32c3_mini_0.96tft/tools/firmware/build.sh 2.3.9` → `dist/bin-v2.3.9/`（含 SHA256 且 `sha256sum -c` 通过）。
   - `bash source_data_app/fpk/fnfo/build.sh` → `source_data_app/fpk/fnfo/fnfo-v2.4.1.fpk`（tar 完整、权限修正、无 `__pycache__`）。
   - 用户 Python 3.12 运行 `python source_data_app/exe/build.py --version 2.4.1` → `dist/exe-v2.4.1/`（产物 >1MB，SHA256 匹配）。
4. 真实页面视觉与交互（临时启动服务并在脚本 `finally` 中全部关闭，不遗留后台进程）：
   - 用 Python 在独立线程启动 `bridge.py` 的真实 `ThreadingHTTPServer`（临时 `BRIDGE_CONF`、关闭串口/BLE 推送线程），Chrome headless CDP 打开状态页：
     - 5 个布局按钮序号 `1..5`；点击第 5 个后 API/conf 为 `eva`，7 行配色渲染、画布像素非空且紫顶栏存在；
     - 改 `eva.purple` 后画布对应像素变化；重置后恢复；刷新页面配置仍保留；
     - 窗口宽 960 时 5 图单行无溢出箭头；窗口宽 780 时横向滚动可用且页面本身无横向滚动；
     - 保存截图到 `working_files/` 并目视检查。
   - 用 Vite 预览 `app/dist`（或临时 `npm run dev`），Chrome headless 打开官网：首屏有 5 个布局按钮，点击 `5` 后画布为 EVA 像素帧、JSON 流含 `"uiType":"eva"`；Showcase 选 E 外壳后布局切为 `eva`，选回其他外壳恢复原布局；控制台无异常错误；截图目视检查。
   - 最终 `git status --short` 检查只包含预期源码/文档/测试改动，无 Git 暂存或提交操作。
