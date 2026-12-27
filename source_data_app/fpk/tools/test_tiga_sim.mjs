#!/usr/bin/env node
// F 光之色带主题布局（uiType=tiga 界面 8）：正式仿真 tftSim.ts 与生产 C++ 头文件（机械生成的 screen-tiga-scenes.js）逐像素一致性测试。
// 用法: node source_data_app/fpk/tools/test_tiga_sim.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const TIGA_DIR = path.join(ROOT, 'tiga_preview');

// 1. 重新生成镜像、字库与场景 JS（内含共享字形自校验 + RISC-V -Werror 交叉语法检查）
execFileSync(process.env.PYTHON || 'python', [path.join(TIGA_DIR, 'concept', 'generate_screen_assets.py')], {
  cwd: ROOT,
  stdio: 'inherit',
});

const {
  renderTigaPixels, hexToRgb565,
  TIGA_DEFAULTS, fmtRate: refFmtRate, formatClock: refFormatClock,
} = await import(pathToFileURL(path.join(TIGA_DIR, 'screen-engine.js')).href);

// 2. 内存转译并加载官网 tftSim.ts + u8g2Fonts.ts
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

const TIGA_KEYS = ['bg', 'panel', 'red', 'purple', 'text', 'track'];

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

function expectedClock(tsInput) {
  const tsSec = Math.trunc(Number(tsInput) || 0);
  if (tsSec <= 0) return '';
  let t = (tsSec + 8 * 3600) % 86400;
  if (t < 0) t += 86400;
  return `${String(Math.trunc(t / 3600)).padStart(2, '0')}:${String(Math.trunc((t % 3600) / 60)).padStart(2, '0')}`;
}

function expectedPct(v) {
  return Math.trunc((Number(v) || 0) + 0.5);
}

function expectedTempText(cputemp) {
  if (cputemp === null || cputemp === undefined) return '--';
  return `${Math.trunc(Number(cputemp) + 0.5)}°C`;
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

let checkedTiga = 0;

function compareTiga(label, input, opts = {}) {
  const clock = expectedClock(input.ts);
  const nameVal = input.name === undefined ? 'fnos' : input.name;
  const ref = renderTigaPixels({
    colors: input.__colors,
    state: {
      ip: input.ip, name: nameVal, cpu: input.cpu, mem: input.mem, cputemp: input.cputemp,
      rx: input.rx, tx: input.tx, clock,
    },
  });
  const got = sim.renderTftFrame(
    {
      cputemp: 45, uptime: 3600, rx: 1234, tx: 5678, online: true,
      ...input, name: nameVal, clock: undefined, uiType: 'tiga', ts: input.ts,
    },
    opts.accentOverride,
    input.__colors
  );
  const d = diffCount(ref.pixels, got);
  if (d.n !== 0) {
    throw new Error(`${label}: tiga 像素差异 ${d.n} 个，首个 (${d.first % 160},${Math.floor(d.first / 160)}) ref=0x${ref.pixels[d.first].toString(16)} got=0x${got[d.first].toString(16)}\n输入=${JSON.stringify(input)}`);
  }
  if (opts.checkMissing !== false) {
    assert(ref.missingChars.length === 0, `${label}: tiga 参考渲染缺字 ${ref.missingChars.join('')}`);
  }
  if (opts.checkOverlaps !== false) {
    assert(ref.overlaps.length === 0, `${label}: tiga 文字重叠 ${JSON.stringify(ref.overlaps)}`);
  }
  for (const t of ref.texts) {
    assert(!t.includes('Tiga') && !t.includes('tiga') && !t.includes('EVA') && !t.includes('D1') && !t.includes('D2'), `${label}: 屏幕出现型号/角色字样 ${t}`);
  }
  const cpu = expectedPct(input.cpu);
  const mem = expectedPct(input.mem);
  const nameBox = ref.textBoxes.find((b) => b.left === 8 && b.top < 13);
  const nameShown = nameBox ? nameBox.text : null;
  const wantTexts = [
    ...(nameShown ? [nameShown] : []), ...(clock ? [clock] : []),
    'CPU', `${cpu}%`, 'MEM', `${mem}%`, input.ip,
    expectedTempText(input.cputemp), refFmtRate(input.rx), refFmtRate(input.tx),
  ];
  assert(
    JSON.stringify(ref.texts) === JSON.stringify(wantTexts),
    `${label}: tiga 文本列表不符 got=${JSON.stringify(ref.texts)} want=${JSON.stringify(wantTexts)}`
  );
  checkedTiga++;
  return { got, ref, cpu, mem, clock };
}

const BASE = { ip: '192.168.1.6', cpu: 23, mem: 41, cputemp: 45, rx: Math.round(3.2 * 1024 * 1024), tx: 480 * 1024, ts: 52560 };
const IPS = ['192.168.1.6', '192.168.100.200', '255.255.255.255', '--', '10.0.0.1', '172.16.1.2', '192.168.1.66', '1.2.3.4'];
const CLOCK_TS = [0, -1, 52560, 1789830666, 1799819999, 1799820001];
const RATES = [0, 512, 1023, 1024, 1280, 2560, 10752, 1024000, 1044480, 1048576, 3355443, 5242880, 104857600];

// ---------- 1. 拉直光带光阶阈值与逐段/连续性/平直边界探针（0..100 全部整数百分比 + 四舍五入/越界边界） ----------
function tigaRings(v) {
  const p = Math.min(100, Math.max(0, expectedPct(v)));
  return p > 0 ? Math.min(10, Math.max(1, Math.trunc((p * 10 + 50) / 100))) : 0;
}
const PCT_VALS = [
  ...Array.from({ length: 101 }, (_, i) => i),
  -10, 0.49, 0.5, 4.49, 4.5, 14.49, 14.5, 49.49, 49.5, 94.49, 94.5, 99.5, 115,
];
PCT_VALS.forEach((v, i) => {
  const mv = PCT_VALS[(i * 7 + 3) % PCT_VALS.length];
  const r = compareTiga(`tiga 光阶阈值 #${i} cpu=${v}`, {
    ...BASE, cpu: v, mem: mv,
    ip: IPS[i % IPS.length], cputemp: i % 9 === 8 ? null : 30 + (i % 70),
    rx: RATES[i % RATES.length], tx: RATES[(i * 3 + 2) % RATES.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
  });
  const got = r.got, pal = r.ref.pal;
  const segsC = tigaRings(v);
  const segsM = tigaRings(mv);
  // 逐段验证 19 个 4×3 块与原 V 完全相同的 x=78+4j、r=|j| 中心向外点亮；仅 y 拉平为 barY（CPU 21..23 / MEM 38..40）
  for (let j = -9; j <= 9; j++) {
    const rr = j < 0 ? -j : j;
    const x = 78 + j * 4;
    const yc = 21, ym = 38;
    const wantC = rr < segsC ? pal.red : pal.track;
    const wantM = rr < segsM ? pal.purple : pal.track;
    for (let dy = 0; dy < 3; dy++) {
      for (let dx = 0; dx < 4; dx++) {
        assert(got[(yc + dy) * 160 + x + dx] === wantC, `tiga cpu=${v} 段 j=${j} (${x + dx},${yc + dy}) 颜色错误`);
        assert(got[(ym + dy) * 160 + x + dx] === wantM, `tiga mem=${mv} 段 j=${j} (${x + dx},${ym + dy}) 颜色错误`);
      }
    }
  }
  // 严格水平直条：光带范围 x=42..117 内，光条上方一行与下方一行必须为纯背景（无 V 斜面残留、无蓝点）
  for (let x = 42; x <= 117; x++) {
    assert(got[20 * 160 + x] === pal.bg && got[24 * 160 + x] === pal.bg, `tiga CPU 直条水平外边界 (${x}) 应为纯背景`);
    assert(got[37 * 160 + x] === pal.bg && got[41 * 160 + x] === pal.bg, `tiga MEM 直条水平外边界 (${x}) 应为纯背景`);
  }
  // 从中心向两侧扩大的幅度：任意 segs 下点亮块关于中心对称、且首尾之间逐像素连续无暗洞
  const litLeft = 78 - 4 * (segsC - 1), litRight = 78 + 4 * (segsC - 1) + 3;
  for (let x = litLeft; x <= litRight; x++) {
    assert(got[22 * 160 + x] === pal.red, `tiga 中心向两侧点亮区间不连续 cpu=${v} x=${x}`);
  }
  assert((litLeft + litRight) / 2 === 79.5, '点亮区间中心必须恒为屏幕中心 79.5');
});
// 光阶契约（与初版 V 完全相同）：0% 全暗、非零至少 1 环、1..4% 1 环、5..14% 1 环、15..24% 2 环、50% 5 环、95% 起 10 环全亮
assert(tigaRings(0) === 0 && tigaRings(1) === 1 && tigaRings(4) === 1 && tigaRings(14) === 1 && tigaRings(15) === 2 && tigaRings(50) === 5 && tigaRings(94) === 9 && tigaRings(95) === 10 && tigaRings(100) === 10, 'tiga 10 环光阶阈值契约不符');
assert(refFormatClock(52560) === expectedClock(52560) && refFormatClock(0) === '', 'formatClock 自检失败');

// ---------- 2. 无蓝点几何探针、最宽百分比与标签净距、分隔线与边距 ----------
{
  const { got, ref, pal } = (() => {
    const r = compareTiga('tiga 无蓝点与几何探针', { ...BASE, cpu: 100, mem: 0 });
    return { got: r.got, ref: r.ref, pal: r.ref.pal };
  })();
  const bg = pal.bg, red = pal.red, track = pal.track;
  const panel = hexToRgb565(TIGA_DEFAULTS.panel);
  const oldBlue565 = hexToRgb565('#25BFF2');
  let oldBlueCount = 0;
  for (let k = 0; k < got.length; k++) if (got[k] === oldBlue565) oldBlueCount++;
  assert(oldBlueCount === 0, `tiga 默认画面不应再出现原计时蓝点色 #25BFF2（检出 ${oldBlueCount} 像素）`);
  // 原蓝点所在区域（y=14..19, x=40..110）必须纯背景
  for (let y = 14; y <= 19; y++) {
    for (let x = 40; x <= 110; x++) {
      assert(got[y * 160 + x] === bg, `tiga 原蓝点区域 (${x},${y}) 应为纯背景`);
    }
  }
  // cpu=100% 整条 x=42..117 纯红；mem=0% 整条 x=42..117 纯暗轨道（含中心 x=79..80，无中心蓝点）
  for (let dy = 0; dy < 3; dy++) {
    for (let x = 42; x <= 117; x++) {
      assert(got[(21 + dy) * 160 + x] === red, `cpu=100% 直条 (${x},${21 + dy}) 应纯红连续`);
      assert(got[(38 + dy) * 160 + x] === track, `mem=0% 直条 (${x},${38 + dy}) 应全暗轨道`);
    }
    assert(got[(21 + dy) * 160 + 41] === bg && got[(21 + dy) * 160 + 118] === bg, 'CPU 直条左右两端外应为背景');
  }
  // 标签、光条与百分比墨迹框精确契约
  const labelC = ref.textBoxes.find((b) => b.text === 'CPU');
  const pctC = ref.textBoxes.find((b) => b.text === '100%');
  assert(labelC && labelC.left === 8 && labelC.right === 27 && labelC.top === 18 && labelC.bottom === 26, `CPU 标签墨迹框不符: ${JSON.stringify(labelC)}`);
  assert(pctC && pctC.right === 152 && pctC.left === 126, `100% 墨迹框不符（左缘 126、右缘 152）: ${JSON.stringify(pctC)}`);
  const labelM = ref.textBoxes.find((b) => b.text === 'MEM');
  const ipBox = ref.textBoxes.find((b) => b.text === BASE.ip);
  assert(labelM && labelM.top === 35 && labelM.bottom === 43, `MEM 标签墨迹框不符: ${JSON.stringify(labelM)}`);
  assert(ipBox && ipBox.top - labelM.bottom >= 4, `MEM 标签底与 IP 顶净距应 ≥4px: ip.top=${ipBox && ipBox.top} mem.bottom=${labelM.bottom}`);
  // 统一分割线：x=8..151 全部为 track 色（左端无单独红色短段），两端外为背景
  for (let x = 8; x <= 151; x++) {
    assert(got[13 * 160 + x] === track, `tiga y=13 分割线 (${x},13) 应统一为 track 色`);
  }
  assert(got[13 * 160 + 7] === bg && got[13 * 160 + 152] === bg, '分割线两端外应保持背景');
  // 左右边距留白干净
  for (let y = 0; y < 64; y++) {
    assert(got[y * 160 + 0] === bg && got[y * 160 + 3] === bg, `左侧留白边 (${0},${y}) 应纯背景`);
    assert(got[y * 160 + 156] === bg && got[y * 160 + 159] === bg, `右侧留白边 (${159},${y}) 应纯背景`);
  }
  assert(got[64 * 160 + 0] === panel && got[79 * 160 + 159] === panel && got[63 * 160 + 0] === bg, '底部信息条范围应为 y=64..79');
}

// ---------- 3. IP 字号档位与对齐契约 ----------
for (const [ip, wantHMin] of [
  ['1.1.1.1', 12], ['192.168.1.6', 12], ['192.168.100.200', 12], ['255.255.255.255', 12],
  ['12345678901234567890', 8], ['1234567890123456789012345678901234567890', 1],
]) {
  const { ref } = compareTiga(`tiga IP 字号 ${ip}`, { ...BASE, ip });
  const b = ref.textBoxes.find((bx) => bx.text === ip);
  assert(b, `IP 文本框未找到: ${ip}`);
  const h = b.bottom - b.top + 1;
  if (wantHMin >= 12) assert(h === 13 && b.left >= 4 && b.right <= 155, `tiga IP ${ip} 应为 10x20 大字（实际高 ${h}，x=${b.left}..${b.right}）`);
  else if (wantHMin === 8) assert(h <= 10, `tiga IP ${ip} 应降 6x13B（高 ${h}）`);
  else assert(h <= 7, `tiga IP ${ip} 应降 5x8（高 ${h}）`);
}

// ---------- 4. 实时设备名契约（界面 8 顶栏显示推送 name 而非写死 fnOS） ----------
{
  const baseIn = { ...BASE, ts: 52560 };
  const refFnos = compareTiga('tiga 设备名基准 fnOS', { ...baseIn, name: 'fnOS' });
  for (const name of ['my-nas', 'fnos', 'pc-01', 'a-very-long-hostname-for-nas-device.example', '中文NAS主机名测试甲乙丙丁戊己庚辛', '', null]) {
    // name 使用与 dash/eva/d1/d2 一致的 7x13B 字库（仅含 ASCII）；中文字符在真机与仿真中同规则跳过、像素仍 0 差异。
    const hasNonAscii = typeof name === 'string' && /[^\x20-\x7E]/.test(name);
    const { got, ref } = compareTiga('tiga 设备名', { ...baseIn, name }, { checkOverlaps: true, checkMissing: !hasNonAscii });
    if (name !== '' && ref.texts.includes('fnOS')) throw new Error(`name=${name} 时屏幕仍出现写死的 fnOS`);
    const nameBox = ref.textBoxes.find((b) => b.left === 8 && b.top < 13);
    const clockBox = ref.textBoxes.find((b) => b.right === 152 && b.top < 13);
    assert(clockBox && clockBox.left === 123, '时钟右缘应对齐 x=152');
    if (name !== '') {
      assert(nameBox && nameBox.left === 8, '顶栏缺少左对齐 x=8 的设备名文本框');
      assert(nameBox.right + 8 < clockBox.left, `设备名与时钟间隙不足 8px: ${nameBox.right} vs ${clockBox.left}`);
      if (typeof name === 'string') assert(name.startsWith(nameBox.text) && nameBox.text.length >= 1, `设备名显示不符: ${nameBox.text}`);
    } else {
      assert(!nameBox, '空字符串设备名不应产生文本框');
    }
    assert(diffCount(got, refFnos.got).n > 0 || name === 'fnOS', `name=${name} 画面未随设备名改变`);
  }
}

// ---------- 5. 温度与网速压力组合 ----------
for (let i = 0; i < RATES.length; i++) {
  for (const cputemp of [null, 0, 9.6, 100, 45.5, -5.5]) {
    const { ref } = compareTiga(`tiga 温度网速组合 r=${RATES[i]} t=${cputemp}`, {
      ...BASE, rx: RATES[i], tx: RATES[(RATES.length - 1 - i) % RATES.length], cputemp,
      cpu: (i * 7) % 101, mem: (i * 13) % 101, ip: IPS[i % IPS.length], ts: CLOCK_TS[i % CLOCK_TS.length],
    });
    const txBox = ref.textBoxes[ref.textBoxes.length - 1];
    const rxBox = ref.textBoxes[ref.textBoxes.length - 2];
    assert(txBox.right === 152, `网速右端墨迹应恰对齐 x=152，实际 ${txBox.right}`);
    const tempBox = ref.textBoxes.find((b) => b.left === 8 && b.top > 60);
    // rxBox 左缘左侧 8px 起为下箭头（宽 5px，占 rx.left-8 .. rx.left-4）
    assert(tempBox && tempBox.right + 4 < rxBox.left - 8, `温度与右侧下载箭头净距不足: temp.right=${tempBox && tempBox.right} rx.left=${rxBox.left}`);
  }
}

// ---------- 6. DIY 配色覆盖、未知/非法键回默认、跨帧无残留与 accentOverride 隔离 ----------
{
  const keys = TIGA_KEYS;
  const custom = { bg: '#112233', panel: '#445566', red: '#22CC88', purple: '#EE5577', text: '#B8C8D8', track: '#010203' };
  const cases = [
    { label: '默认配色', colors: undefined },
    { label: '6 槽全自定义', colors: custom },
    { label: '部分覆盖', colors: { red: '#FF00AA', bg: '#010203' } },
    { label: '未知键忽略', colors: { accent: '#00FFFF', pink: '#00FF00', cyan: '#123123', purple: '#ABCDEF' } },
    { label: '已移除 blue 键忽略', colors: { blue: '#25BFF2' } },
    { label: '非法 hex 回默认', colors: { red: '#GGGGGG', purple: 'red', bg: '#12345', track: 'blue' } },
  ];
  for (const pc of cases) {
    for (let k = 0; k < 8; k++) {
      compareTiga(`tiga ${pc.label}`, {
        ...BASE, cpu: [0, 23, 88, 100][k % 4], mem: [100, 41, 12, 56][k % 4],
        ip: IPS[k % IPS.length], ts: CLOCK_TS[k % CLOCK_TS.length], __colors: pc.colors,
      }, { accentOverride: '#FF00FF' });
    }
  }
  const frameCustom = sim.renderTftFrame({ ...BASE, uiType: 'tiga' }, undefined, { red: '#123456', purple: '#654321' });
  const frameAfterBad = sim.renderTftFrame({ ...BASE, uiType: 'tiga' }, undefined, { red: 'not-hex', purple: null });
  const frameDefault = sim.renderTftFrame({ ...BASE, uiType: 'tiga' });
  assert(diffCount(frameCustom, frameDefault).n > 0, 'tiga 自定义 red/purple 应改变画面');
  assert(diffCount(frameAfterBad, frameDefault).n === 0, 'tiga 非法配色未回默认（跨帧残留）');
  const frameWithRemovedBlue = sim.renderTftFrame({ ...BASE, uiType: 'tiga' }, undefined, { blue: '#25BFF2' });
  assert(diffCount(frameWithRemovedBlue, frameDefault).n === 0, 'tiga 已移除的 blue 键不应改变任何像素');
  assert(Object.keys(sim.UI_COLOR_DEFAULTS.tiga).join(',') === TIGA_KEYS.join(','), 'tiga 默认键顺序不符');
  for (const k of TIGA_KEYS) {
    assert(sim.UI_COLOR_DEFAULTS.tiga[k].toUpperCase() === TIGA_DEFAULTS[k].toUpperCase(), `tiga.${k} 默认色与 screen-engine 不一致`);
  }
  // 跨布局隔离：tiga 全量自定义色不影响其它布局帧像素
  const d1Before = sim.renderTftFrame({ ...BASE, uiType: 'd1' });
  const evaBefore = sim.renderTftFrame({ ...BASE, uiType: 'eva' });
  sim.renderTftFrame({ ...BASE, uiType: 'tiga' }, '#FF00FF', custom);
  const d1After = sim.renderTftFrame({ ...BASE, uiType: 'd1' });
  const evaAfter = sim.renderTftFrame({ ...BASE, uiType: 'eva' });
  assert(diffCount(d1Before, d1After).n === 0 && diffCount(evaBefore, evaAfter).n === 0, 'tiga 配色污染了 d1/eva 默认配色');
}

// ---------- 7. 确定性随机压力帧（500 帧混合极端输入与随机配色覆盖） ----------
let seed = 0x20251227;
function rand() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
function randHex() {
  const v = Math.floor(rand() * 0x1000000);
  return '#' + v.toString(16).padStart(6, '0');
}
for (let i = 0; i < 500; i++) {
  const useColors = i % 3 === 0;
  const colors = useColors
    ? { [TIGA_KEYS[i % TIGA_KEYS.length]]: randHex(), [TIGA_KEYS[(i + 3) % TIGA_KEYS.length]]: i % 2 ? randHex() : 'bad' }
    : undefined;
  compareTiga(`tiga 随机 #${i}`, {
    ...BASE,
    cpu: rand() * 100,
    mem: rand() * 100,
    cputemp: i % 7 === 0 ? null : 20 + rand() * 80,
    rx: Math.floor(rand() * 5000000),
    tx: Math.floor(rand() * 5000000),
    ip: IPS[i % IPS.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
    name: i % 5 === 0 ? 'nas-' + (i % 100) : undefined,
    __colors: colors,
  }, { accentOverride: i % 2 ? '#FF00FF' : undefined });
}

// 未知 uiType 仍回退 card；旧固件行为不受 tiga 影响
assert(sim.renderTftFrame({ ...BASE, uiType: 'tiga-old-unknown' }).length === 160 * 80, '未知 uiType 回退异常');

console.log(
  `F tiga 像素级一致性测试全部通过：${checkedTiga} 帧与生产头文件 ui_tiga.h 机械生成场景逐像素 0 差异，` +
  '19 段 4×3 原 V 拉平直条逐块/连续无空洞/水平边界探针与中心向两侧 10 环光阶契约、无蓝点与原蓝点色零像素探针、IP 字号档位、温度/网速边界、时钟与设备名截断、' +
  '文案契约（无型号/角色字样）、无重叠/无缺字、6 槽 DIY 配色与已移除 blue 键忽略/非法回退/accent 隔离/跨布局隔离均通过'
);
