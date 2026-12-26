#!/usr/bin/env node
// EVA 唯一参考布局：正式仿真 tftSim.ts 与生产 C++ 头文件（机械生成 screen-scenes.js）逐像素一致性测试。
// 用法: node source_data_app/fpk/tools/test_eva_sim.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const EVA_DIR = path.join(ROOT, 'eva_preview');

// 1. 从生产头文件同步镜像并机械生成 screen-scenes.js（内含 RISC-V -Werror 语法检查）
execFileSync(process.env.PYTHON || 'python', [path.join(EVA_DIR, 'concept', 'generate_screen_assets.py')], {
  cwd: ROOT,
  stdio: 'inherit',
});

const { PixelCanvas, hexToRgb565, findTextOverlaps, SCREEN_THEMES } = await import(
  pathToFileURL(path.join(EVA_DIR, 'screen-engine.js')).href
);
const { runEvaScene } = await import(
  pathToFileURL(path.join(EVA_DIR, 'screen-scenes.js')).href
);

// 2. 内存转译并加载官网 tftSim.ts（与浏览器端同一份源码，不落地临时文件）
const ts = require(path.join(ROOT, 'app', 'node_modules', 'typescript'));
function loadTs(file, localRequire = require) {
  const src = fs.readFileSync(file, 'utf8');
  const code = ts.transpileModule(src, {
    compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.CommonJS },
  }).outputText;
  const mod = { exports: {} };
  new Function('exports', 'module', 'require', code)(mod.exports, mod, localRequire);
  return mod.exports;
}
const fontsMod = loadTs(path.join(ROOT, 'app', 'src', 'lib', 'u8g2Fonts.ts'));
const sim = loadTs(path.join(ROOT, 'app', 'src', 'lib', 'tftSim.ts'), (spec) =>
  spec === './u8g2Fonts' ? fontsMod : require(spec)
);

const KEYS = ['bg', 'panel', 'purple', 'lime', 'orange', 'text', 'dim'];
const CLASSIC = SCREEN_THEMES.classic;
const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

function expectedClock(tsInput) {
  const tsSec = Math.trunc(Number(tsInput) || 0);
  if (tsSec <= 0) return '';
  let t = (tsSec + 8 * 3600) % 86400;
  if (t < 0) t += 86400;
  return `${String(Math.trunc(t / 3600)).padStart(2, '0')}:${String(Math.trunc((t % 3600) / 60)).padStart(2, '0')}`;
}

function referenceFrame(input, baseTheme = 'classic') {
  const base = { ...(SCREEN_THEMES[baseTheme] || CLASSIC) };
  const overrides = input.__colors;
  for (const k of KEYS) {
    const v = overrides && overrides[k];
    if (typeof v === 'string' && HEX_RE.test(v)) base[k] = v.toUpperCase();
  }
  const pal = {};
  for (const k of KEYS) pal[k] = hexToRgb565(base[k]);

  const cpu = Math.trunc((Number(input.cpu) || 0) + 0.5);
  const mem = Math.trunc((Number(input.mem) || 0) + 0.5);
  const g = new PixelCanvas();
  runEvaScene(g, pal, {
    cpuText: `${cpu}%`,
    memText: `${mem}%`,
    ipText: input.ip ?? '--',
    clockText: expectedClock(input.ts),
    cpu,
    mem,
    nameText: input.name === undefined || input.name === null ? '--' : String(input.name),
  });
  return { pixels: g.buf, overlaps: findTextOverlaps(g._textBoxes), missing: [...g.missingChars], pal, hex: base, texts: g._textBoxes.map(b => b.text), textBoxes: g._textBoxes };
}

function diffCount(a, b) {
  let n = 0;
  let first = -1;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) {
      n++;
      if (first < 0) first = i;
    }
  }
  return { n, first };
}

let checked = 0;
function compare(label, input, opts = {}) {
  const ref = referenceFrame(input, opts.baseTheme || 'classic');
  const got = sim.renderTftFrame(
    { cputemp: 45, uptime: 3600, rx: 1234, tx: 5678, online: true, name: '--', ...input, uiType: 'eva' },
    opts.accentOverride,
    input.__colors
  );
  const d = diffCount(ref.pixels, got);
  if (d.n !== 0) {
    const x = d.first % 160, y = Math.floor(d.first / 160);
    throw new Error(`${label}: 像素差异 ${d.n} 个，首个 (${x},${y}) ref=0x${ref.pixels[d.first].toString(16)} got=0x${got[d.first].toString(16)}\n输入=${JSON.stringify(input)}`);
  }
  if (ref.missing.length) throw new Error(`${label}: 参考渲染缺字 ${ref.missing.join('')}`);
  if (opts.checkOverlaps !== false && ref.overlaps.length) {
    throw new Error(`${label}: 文字重叠 ${JSON.stringify(ref.overlaps)}`);
  }
  checked++;
  return { got, ref };
}

// A. 全部 18 段分段阈值与四舍五入边界
const THRESHOLD_VALS = [0, 2, 3, 8, 9, 13, 14, 19, 20, 25, 26, 30, 31, 36, 37, 41, 42, 47, 48, 52, 53, 58, 59, 63, 64, 69, 70, 74, 75, 80, 81, 86, 87, 91, 92, 97, 98, 100];
const IPS = ['192.168.1.6', '192.168.100.200', '--', '10.0.0.1', '255.255.255.255', '172.16.1.2'];
const CLOCK_TS = [0, 1789830666, 1799819999, 1799820001]; // ts=0 空时钟 + UTC+8 常规/跨日边界

// 0. 文案精简契约：去掉 SYS 与 SYNC OK（顶栏只留设备名 + 时钟，底栏只留 IP + 指示块）
for (const ip of ['192.168.1.6', '255.255.255.255']) {
  const input = { cpu: 23, mem: 41, ip, ts: CLOCK_TS[1], name: 'fnOS' };
  const { got, ref } = compare(`去掉 SYS / SYNC OK 契约 ip=${ip}`, input);
  const wantTexts = ['fnOS', expectedClock(input.ts), 'CPU', '23%', '内存', '41%', ip];
  if (JSON.stringify(ref.texts) !== JSON.stringify(wantTexts)) {
    throw new Error(`绘制文本列表不符：got=${JSON.stringify(ref.texts)} want=${JSON.stringify(wantTexts)}`);
  }
  const checkSolid = (x0, y0, x1, y1, color, label) => {
    for (let y = y0; y < y1; y++) {
      for (let x = x0; x < x1; x++) {
        if (got[y * 160 + x] !== color) {
          throw new Error(`${label} 区域出现非底色像素 (${x},${y})=0x${got[y * 160 + x].toString(16)}，期望纯底色 0x${color.toString(16)}`);
        }
      }
    }
  };
  checkSolid(46, 2, 106, 13, ref.pal.purple, '顶栏中段（原 SYS 区域）');
  checkSolid(0, 57, 5, 80, ref.pal.panel, '底栏左边缘底色');
  checkSolid(0, 76, 160, 80, ref.pal.panel, '底栏下缘留白（IP 下方纯底色）');
  checkSolid(145, 57, 160, 76, ref.pal.panel, '底栏右段无黄色指示块');
  for (let x = 0; x < 160; x++) {
    if (got[56 * 160 + x] !== ref.pal.purple) throw new Error(`底部分割线位置不符（应为 y=56）: (${x},56)`);
  }
}

// 0b. 实时设备名契约：显示推送 name 而非写死 fnOS；超长截断且与时钟留 ≥8px；name 变化改变像素
{
  const baseIn = { cpu: 23, mem: 41, ip: '192.168.1.6', ts: CLOCK_TS[1] };
  const fixed = compare('设备名写死 fnOS 基准', { ...baseIn, name: 'fnOS' });
  for (const name of ['my-nas', 'fnos', 'home-server-01', 'this-is-a-very-long-nas-hostname.example', '--', null]) {
    const { got, ref } = compare(`设备名实时显示 name=${JSON.stringify(name)}`, { ...baseIn, name });
    const nameBox = ref.textBoxes.find((b) => b.left === 6 && b.top < 15);
    const clockBox = ref.textBoxes.find((b) => b.right === 154 && b.top < 15);
    if (!nameBox || !clockBox) throw new Error(`顶栏缺少设备名或时钟文本框: ${JSON.stringify(ref.textBoxes)}`);
    if (nameBox.right + 8 >= clockBox.left) throw new Error(`设备名与时钟间隙不足 8px: name.right=${nameBox.right} clock.left=${clockBox.left}`);
    if (typeof name === 'string' && !name.startsWith('this-is')) {
      if (ref.texts[0] !== name) throw new Error(`设备名未按推送显示: got=${ref.texts[0]} want=${name}`);
    }
    if (name !== 'fnOS' && diffCount(got, fixed.got).n === 0) {
      throw new Error(`name=${name} 与写死 fnOS 画面无差异（疑似未生效）`);
    }
  }
}

THRESHOLD_VALS.forEach((v, i) => {
  compare(`分段阈值 #${i} cpu=${v}`, {
    cpu: v,
    mem: THRESHOLD_VALS[(i * 7) % THRESHOLD_VALS.length],
    ip: IPS[i % IPS.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
  });
});

// B. 浮点输入 / 极值 × IP 宽度 × 时钟；同时验证外壳 accentOverride 不污染 eva 调色板
const NUM_PAIRS = [
  [0, 100], [100, 0], [23.4, 41.4], [23.6, 41.5], [79.4, 87.4], [79.6, 87.6], [99.9, 88.4], [41, 23],
];
let idx = 0;
for (const [cpu, mem] of NUM_PAIRS) {
  for (const ip of IPS) {
    for (const ts of CLOCK_TS) {
      compare(`组合 #${idx}`, { cpu, mem, ip, ts }, { accentOverride: '#FF00FF' });
      idx++;
    }
  }
}

// C. 调色板：classic / dark / 全量自定义 / 部分覆盖 / 未知键与非法 hex（含跨帧残留回归）
const DARK_HEX = SCREEN_THEMES.dark;
const CUSTOM_ALL = {
  bg: '#101820', panel: '#223344', purple: '#AA55FF', lime: '#33FF99',
  orange: '#FFAA33', text: '#F8F0E0', dim: '#334455',
};
const PALETTE_CASES = [
  { label: '默认 classic', colors: undefined },
  { label: '参考 dark 全量', colors: { ...DARK_HEX } },
  { label: '7 槽全自定义', colors: CUSTOM_ALL },
  { label: '部分覆盖 purple+dim', colors: { purple: '#C070FF', dim: '#25173A' } },
  { label: '未知键忽略', colors: { accent: '#00FFFF', cpu: '#00FF00', purple: '#8050D0' } },
  { label: '非法值回默认（首帧即非法）', colors: { purple: '#GGGGGG', lime: 'red', text: '#12345', orange: '#FFAA33' } },
];
for (const pc of PALETTE_CASES) {
  for (let k = 0; k < 10; k++) {
    compare(pc.label, {
      cpu: [0, 23, 80, 96][k % 4],
      mem: [100, 41, 88, 10][k % 4],
      ip: IPS[k % IPS.length],
      ts: CLOCK_TS[k % CLOCK_TS.length],
      __colors: pc.colors,
    });
  }
}
// 先打一帧自定义 purple，再发一帧非法 purple：必须与默认 purple 完全一致（不得残留上一帧）
compare('前帧自定义 purple', { cpu: 23, mem: 41, ip: IPS[0], ts: CLOCK_TS[1], __colors: { purple: '#112233' } });
compare('后帧非法 purple 回默认', { cpu: 23, mem: 41, ip: IPS[0], ts: CLOCK_TS[1], __colors: { purple: 'not-a-color' } });
compare('空覆盖回默认', { cpu: 23, mem: 41, ip: IPS[0], ts: CLOCK_TS[1] });

// D0. IP 字号契约：统一优先 9x15B（墨迹高 11px）宽 ≤138（覆盖全部 IPv4），超宽非标准串降 6x13B（≤146）/ 5x8；
// 无右侧指示块，IP 墨迹下移至 y=64..74
const panelRef = hexToRgb565(CLASSIC.panel);
const orangeRef = hexToRgb565(CLASSIC.orange);
for (const [ip, wantH, wantTop] of [
  ['1.1.1.1', 11, 64],
  ['10.0.0.1', 11, 64],
  ['192.168.1.6', 11, 64],
  ['192.168.5.179', 11, 64],
  ['192.168.100.200', 11, 64],
  ['255.255.255.255', 11, 64],
  ['192.168.100.200.1', 10, 64],                  // 9x15B 超宽 → 降 6x13B（高 10，top=64）
  ['12345678901234567890123456', 6, 66],          // 再超宽 → 降 5x8（纯数字墨迹高 6，top=66）
]) {
  const { got, ref } = compare(`IP 字号契约 ${ip}`, { cpu: 23, mem: 41, ip, ts: CLOCK_TS[1] });
  const ipBox = ref.textBoxes.find((b) => b.text === ip);
  if (!ipBox || ipBox.left !== 6 || ipBox.top !== wantTop || ipBox.top < 57 || ipBox.bottom > 79 || ipBox.right > 145) {
    throw new Error(`IP ${ip} 文本框位置或边界不符预期: ${JSON.stringify(ipBox)}`);
  }
  const inkH = ipBox.bottom - ipBox.top + 1;
  if (inkH !== wantH) {
    throw new Error(`IP ${ip} 墨迹高度应为 ${wantH}px，实际 ${inkH}`);
  }
  if (got[65 * 160 + 151] !== panelRef) {
    throw new Error(`IP ${ip} 右端原指示块位置应无黄色点: got=0x${got[65 * 160 + 151].toString(16)}`);
  }
}

// D. 18 段分段条热区像素探针（颗粒 3×7 位于 y=44..50、步距 4px；第 16/17/18 段中心 x 分别为 66/70/74）
function probe(cpu, mem) {
  const { got, ref } = compare(`探针 cpu=${cpu} mem=${mem}`, { cpu, mem, ip: '192.168.1.6', ts: CLOCK_TS[1] });
  const px = (x, y) => got[y * 160 + x];
  return {
    cpuSeg16: px(66, 47),
    cpuSeg17: px(70, 47),
    cpuSeg18: px(74, 47),
    memSeg17: px(149, 47),
    memSeg18: px(153, 47),
    pal: ref.pal,
  };
}
const dimRef = hexToRgb565(CLASSIC.dim);
const limeRef = hexToRgb565(CLASSIC.lime);
{
  const s89 = probe(89, 89);
  if (s89.cpuSeg16 !== limeRef) throw new Error('cpu=89（16 段）第 16 段应为普通翠绿');
  if (s89.cpuSeg17 !== dimRef || s89.cpuSeg18 !== dimRef) throw new Error('cpu=89（16 段）第 17/18 段均应为暗槽');
  const s91 = probe(91, 91);
  if (s91.cpuSeg17 !== dimRef || s91.cpuSeg18 !== dimRef) throw new Error('cpu=91（16 段）第 17/18 段仍应为暗槽');
  const s92 = probe(92, 92);
  if (s92.cpuSeg17 !== orangeRef || s92.memSeg17 !== limeRef) throw new Error('cpu/mem=92（17 段）第 17 段应点亮热区提醒色');
  if (s92.cpuSeg18 !== dimRef) throw new Error('cpu=92 时第 18 段仍应为暗槽');
  const s97 = probe(97, 97);
  if (s97.cpuSeg18 !== dimRef) throw new Error('cpu=97（17 段）第 18 段仍应为暗槽');
  const s98 = probe(98, 98);
  if (s98.cpuSeg18 !== orangeRef || s98.memSeg18 !== limeRef) {
    throw new Error(`cpu/mem=98（18 段）第 18 段热区色错误: cpuSeg18=0x${s98.cpuSeg18.toString(16)} memSeg18=0x${s98.memSeg18.toString(16)}`);
  }
}

// E. UI_COLOR_DEFAULTS 中 eva 的键与顺序固定为参考 EvaPal 顺序
const evaKeys = Object.keys(sim.UI_COLOR_DEFAULTS.eva || {});
if (evaKeys.join(',') !== KEYS.join(',')) {
  throw new Error(`UI_COLOR_DEFAULTS.eva 键顺序不符: ${evaKeys.join(',')} != ${KEYS.join(',')}`);
}
for (const k of KEYS) {
  if (sim.UI_COLOR_DEFAULTS.eva[k].toUpperCase() !== CLASSIC[k].toUpperCase()) {
    throw new Error(`UI_COLOR_DEFAULTS.eva.${k} 与参考 classic 不一致`);
  }
}

console.log(`EVA 像素级一致性测试全部通过：${checked} 帧逐像素 0 差异，18 段分段阈值/热区/IP 字号档位/时钟边界/DIY 配色与非法回退均通过`);
