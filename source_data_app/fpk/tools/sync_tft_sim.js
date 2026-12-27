#!/usr/bin/env node
// -*- coding: utf-8 -*-
/*
 * 从官网源码 app/src/lib/tftSim.ts + u8g2Fonts.ts 生成状态页内嵌仿真模块
 * source_data_app/fpk/fnfo/app/tft_sim.py（fpk 与 Windows exe 共用）。
 *
 * 字库与绘制逻辑保持与真机固件 fnfo20.ino 逐像素一致；修改官网仿真后执行：
 *   node source_data_app/fpk/tools/sync_tft_sim.js
 * 只校验不写文件（CI/一致性测试用）：加 --check。
 * （需先在 app/ 下执行 npm ci，以使用其中的 TypeScript 编译器做无差转译。）
 */

"use strict";

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..", "..");
const SIM_TS = path.join(ROOT, "app", "src", "lib", "tftSim.ts");
const FONTS_TS = path.join(ROOT, "app", "src", "lib", "u8g2Fonts.ts");
const OUT_PY = path.join(ROOT, "source_data_app", "fpk", "fnfo", "app", "tft_sim.py");

let ts;
try {
    ts = require(path.join(ROOT, "app", "node_modules", "typescript"));
} catch (e) {
    console.error("未找到 app/node_modules/typescript，请先在 app/ 目录执行 npm ci");
    process.exit(1);
}

let simSrc = fs.readFileSync(SIM_TS, "utf8");
simSrc = simSrc.replace(/^import .*$/gm, "").replace(/^export /gm, "");
const simJs = ts.transpileModule(simSrc, {
    compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.None },
}).outputText.trim();

if (/^(import|export)\b/m.test(simJs) || simJs.includes('"""')) {
    console.error("转译产物包含未剥离的模块语法或三引号，请检查");
    process.exit(1);
}

const fontsSrc = fs.readFileSync(FONTS_TS, "utf8");
const entries = [...fontsSrc.matchAll(/^\s*(\w+):\s*"([^"]+)"/gm)]
    .map((m) => `    "${m[1]}": "${m[2]}",`);
if (!entries.length) {
    console.error("未能从 u8g2Fonts.ts 提取字库");
    process.exit(1);
}

const py = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""状态页 160×80 TFT 像素级仿真资源（由 tools/sync_tft_sim.js 自动生成，请勿手改）。

与官网 app/src/lib/tftSim.ts、u8g2Fonts.ts 及固件 fnfo20.ino 同源：
浏览器端 canvas 直接解码同款 U8g2 原始字库点阵，按真机坐标绘制 default / card /
bars / dash / eva / d1 / d2 / tiga 八种界面，用于状态页布局缩略图与选中后的仿真屏幕预览。
"""

import json

U8G2_FONT_B64 = {
${entries.join("\n")}
}

_SIM_SCREEN_TEMPLATE = r"""/* Fnfo 160x80 TFT pixel simulator (synced from app/src/lib/tftSim.ts) */
(function () {
"use strict";
var U8G2_FONT_B64 = __U8G2_FONT_B64__;
${simJs}
window.FnfoTftSim = {
  preloadTftFonts: preloadTftFonts,
  renderTftFrame: renderTftFrame,
  drawTftFrameToCanvas: drawTftFrameToCanvas,
  fmtRate: fmtRate,
  UI_COLOR_DEFAULTS: UI_COLOR_DEFAULTS
};
})();
"""

_CACHE = ""


def sim_screen_js():
    """返回可直接作为 /tft_sim.js 响应的完整脚本（字库 JSON 只注入一次并缓存）。"""
    global _CACHE
    if not _CACHE:
        fonts_json = json.dumps(U8G2_FONT_B64, separators=(",", ":"))
        _CACHE = _SIM_SCREEN_TEMPLATE.replace("__U8G2_FONT_B64__", fonts_json, 1)
    return _CACHE
`;

if (process.argv.includes("--check")) {
    const existing = fs.existsSync(OUT_PY) ? fs.readFileSync(OUT_PY, "utf8") : "";
    if (existing !== py) {
        console.error("tft_sim.py 与 tftSim.ts 不同步：请运行 node source_data_app/fpk/tools/sync_tft_sim.js");
        process.exit(1);
    }
    console.log(`tft_sim.py 与 tftSim.ts 字节级同步（${entries.length} 个字库）`);
} else {
    fs.writeFileSync(OUT_PY, py, "utf8");
    console.log(`已生成 ${path.relative(ROOT, OUT_PY)}（${Buffer.byteLength(py, "utf8")} 字节，${entries.length} 个字库）`);
}
