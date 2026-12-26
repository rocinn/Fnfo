#!/usr/bin/env node
// D1 / D2 小电视主题布局：正式仿真 tftSim.ts 与生产 C++ 头文件（机械生成的 screen-d1/d2-scenes.js）逐像素一致性测试。
// 用法: node source_data_app/fpk/tools/test_d_sim.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const D_DIR = path.join(ROOT, 'd_tv_preview');

// 1. 重新生成镜像、字库与场景 JS（内含共享字形自校验 + RISC-V -Werror 交叉语法检查）
execFileSync(process.env.PYTHON || 'python', [path.join(D_DIR, 'concept', 'generate_screen_assets.py')], {
  cwd: ROOT,
  stdio: 'inherit',
});

const {
  renderD1Pixels, renderD2Pixels, hexToRgb565,
  D1_DEFAULTS, D2_DEFAULTS, fmtRate: refFmtRate, formatClock: refFormatClock,
} = await import(pathToFileURL(path.join(D_DIR, 'screen-engine.js')).href);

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

const D1_KEYS = ['bg', 'panel', 'cyan', 'label', 'text', 'dim'];
const D2_KEYS = ['bg', 'panel', 'pink', 'cyan', 'label', 'text', 'track'];
const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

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

let checkedD1 = 0;
let checkedD2 = 0;

function compareD1(label, input, opts = {}) {
  const clock = expectedClock(input.ts);
  const nameVal = input.name === undefined ? 'fnos' : input.name;
  const ref = renderD1Pixels({
    colors: input.__colors,
    state: {
      ip: input.ip, name: nameVal, cpu: input.cpu, mem: input.mem, cputemp: input.cputemp,
      rx: input.rx, tx: input.tx, clock,
    },
  });
  const got = sim.renderTftFrame(
    {
      name: nameVal, cputemp: 45, uptime: 3600, rx: 1234, tx: 5678, online: true,
      ...input, clock: undefined, uiType: 'd1', ts: input.ts,
    },
    opts.accentOverride,
    input.__colors
  );
  const d = diffCount(ref.pixels, got);
  if (d.n !== 0) {
    throw new Error(`${label}: D1 像素差异 ${d.n} 个，首个 (${d.first % 160},${Math.floor(d.first / 160)}) ref=0x${ref.pixels[d.first].toString(16)} got=0x${got[d.first].toString(16)}\n输入=${JSON.stringify(input)}`);
  }
  assert(ref.missingChars.length === 0, `${label}: D1 参考渲染缺字 ${ref.missingChars.join('')}`);
  if (opts.checkOverlaps !== false) {
    assert(ref.overlaps.length === 0, `${label}: D1 文字重叠 ${JSON.stringify(ref.overlaps)}`);
  }
  // 文案契约：不出现 D1/D2 型号字样，文本列表严格匹配调用顺序
  for (const t of ref.texts) {
    assert(!t.includes('D1') && !t.includes('D2') && !t.includes('EVA'), `${label}: 屏幕出现型号字样 ${t}`);
  }
  const cpu = expectedPct(input.cpu);
  const mem = expectedPct(input.mem);
  const nameBox = ref.textBoxes.find((b) => b.left === 10 && b.top < 18);
  const nameShown = nameBox ? nameBox.text : null;
  const wantTexts = [
    ...(nameShown ? [nameShown] : []), ...(clock ? [clock] : []), input.ip, 'CPU', `${cpu}%`, 'MEM', `${mem}%`,
    expectedTempText(input.cputemp), refFmtRate(input.rx), refFmtRate(input.tx),
  ];
  assert(
    JSON.stringify(ref.texts) === JSON.stringify(wantTexts),
    `${label}: D1 文本列表不符 got=${JSON.stringify(ref.texts)} want=${JSON.stringify(wantTexts)}`
  );
  checkedD1++;
  return { got, ref, cpu, mem, clock };
}

function compareD2(label, input, opts = {}) {
  const clock = expectedClock(input.ts);
  const nameVal = input.name === undefined ? 'fnos' : input.name;
  const ref = renderD2Pixels({
    colors: input.__colors,
    state: {
      ip: input.ip, name: nameVal, cpu: input.cpu, mem: input.mem, cputemp: input.cputemp, clock,
    },
  });
  const got = sim.renderTftFrame(
    {
      name: nameVal, cputemp: 45, uptime: 3600, rx: 1234, tx: 5678, online: true,
      ...input, uiType: 'd2', ts: input.ts,
    },
    opts.accentOverride,
    input.__colors
  );
  const d = diffCount(ref.pixels, got);
  if (d.n !== 0) {
    throw new Error(`${label}: D2 像素差异 ${d.n} 个，首个 (${d.first % 160},${Math.floor(d.first / 160)}) ref=0x${ref.pixels[d.first].toString(16)} got=0x${got[d.first].toString(16)}\n输入=${JSON.stringify(input)}`);
  }
  assert(ref.missingChars.length === 0, `${label}: D2 参考渲染缺字 ${ref.missingChars.join('')}`);
  if (opts.checkOverlaps !== false) {
    assert(ref.overlaps.length === 0, `${label}: D2 文字重叠 ${JSON.stringify(ref.overlaps)}`);
  }
  for (const t of ref.texts) {
    assert(!t.includes('D1') && !t.includes('D2') && !t.includes('EVA'), `${label}: D2 屏幕出现型号字样 ${t}`);
  }
  const cpu = expectedPct(input.cpu);
  const mem = expectedPct(input.mem);
  const nameBox = ref.textBoxes.find((b) => b.left === 60 && b.top < 18);
  const nameShown = nameBox ? nameBox.text : null;
  const wantTexts = [
    'CPU', 'MEM', expectedTempText(input.cputemp), ...(nameShown ? [nameShown] : []),
    ...(clock ? [clock] : []), `${cpu}%`, `${mem}%`, input.ip,
  ];
  assert(
    JSON.stringify(ref.texts) === JSON.stringify(wantTexts),
    `${label}: D2 文本列表不符 got=${JSON.stringify(ref.texts)} want=${JSON.stringify(wantTexts)}`
  );
  checkedD2++;
  return { got, ref, cpu, mem, clock };
}

const BASE = { ip: '192.168.1.6', cpu: 23, mem: 41, cputemp: 45, rx: Math.round(3.2 * 1024 * 1024), tx: 480 * 1024, ts: 52560 };
const IPS = ['192.168.1.6', '192.168.100.200', '255.255.255.255', '--', '10.0.0.1', '172.16.1.2', '192.168.1.66', '1.2.3.4'];
const CLOCK_TS = [0, -1, 52560, 1789830666, 1799819999, 1799820001];
const RATES = [0, 512, 1023, 1024, 1280, 2560, 10752, 1024000, 1044480, 1048576, 3355443, 5242880, 104857600];

// ---------- D1 测试 ----------
// 1. 百分比四舍五入与进度宽度边界（含 0/100 附近、负值与超 100 输入）
const PCT_VALS = [0, 0.49, 0.5, 1, 4, 5, 12, 13, 24, 25, 49, 50, 50.5, 51, 74, 75, 86, 87, 88, 99, 99.4, 99.5, 100, -10, 115];
PCT_VALS.forEach((v, i) => {
  compareD1(`D1 进度边界 #${i} cpu=${v}`, {
    ...BASE,
    cpu: v,
    mem: PCT_VALS[(i * 5) % PCT_VALS.length],
    ip: IPS[i % IPS.length],
    cputemp: i % 5 === 4 ? null : 30 + (i % 70),
    rx: RATES[i % RATES.length],
    tx: RATES[(i * 3 + 2) % RATES.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
  });
});
assert(refFormatClock(52560) === expectedClock(52560) && refFormatClock(0) === '', 'formatClock 自检失败');

// 2. IP 字号档位与方点标记契约
{
  const { got, ref } = compareD1('D1 六处装饰去除契约', BASE);
  const bg565 = hexToRgb565(D1_DEFAULTS.bg);
  const pink565 = hexToRgb565('#FB7299');
  // 原左右粉色方点 (16,30) / (143,30) 位置必须为纯背景；整帧不得出现粉色点缀像素
  assert(got[30 * 160 + 16] === bg565 && got[30 * 160 + 143] === bg565, 'D1 IP 两侧粉色方点未去干净');
  let pinkCount = 0;
  for (const v of got) if (v === pink565) pinkCount++;
  assert(pinkCount === 0, `D1 默认配色画面仍残留 ${pinkCount} 个粉色像素（应为 0）`);
  // 剩余文字对齐契约：设备名（默认 fnos）左缘 x=10，时钟右缘 x=150，温度左缘 x=10
  const boxOf = (t) => ref.textBoxes.find((b) => b.text === t);
  assert(boxOf('fnos').left === 10, 'D1 设备名未左对齐到 x=10');
  assert(boxOf(expectedClock(BASE.ts)).right === 150, 'D1 时钟右缘未对齐 x=150');
  assert(boxOf('45°C').left === 10, 'D1 温度未左对齐到 x=10');
  assert(!('pink' in sim.UI_COLOR_DEFAULTS.d1), 'D1 pink 空色槽应已移除');
}
for (const ip of IPS) {
  compareD1(`D1 全 IP 档位 ${ip}`, { ...BASE, ip });
}
{
  // 非标准超长串触发 6x13B / 5x8 降档分支，仍不得缺字、重叠或折行污染
  compareD1('D1 长字符串降 6x13B', { ...BASE, ip: '12345678901234567890' });
  compareD1('D1 超长字符串降 5x8', { ...BASE, ip: '123456789012345678901234567890' });
}

// 3. 网速与温度压力组合（含 5 字符 1000K、空温度 --）
for (let i = 0; i < RATES.length; i++) {
  for (const cputemp of [null, 0, 9.6, 100, 45.5]) {
    compareD1(`D1 温度网速组合 r=${RATES[i]} t=${cputemp}`, {
      ...BASE, rx: RATES[i], tx: RATES[(RATES.length - 1 - i) % RATES.length], cputemp,
      cpu: (i * 7) % 101, mem: (i * 13) % 101, ip: IPS[i % IPS.length], ts: CLOCK_TS[i % CLOCK_TS.length],
    });
  }
}

// 4. D1 装饰像素探针：内嵌框、分隔线、刻度切口、面板四角
{
  const { got } = compareD1('D1 装饰探针基准', { ...BASE, cpu: 50, mem: 50 });
  const c565 = (hex) => hexToRgb565(hex);
  assert(got[1 * 160 + 50] === c565(D1_DEFAULTS.cyan), 'D1 内框顶线缺失');
  assert(got[78 * 160 + 50] === c565(D1_DEFAULTS.cyan), 'D1 内框底线缺失');
  assert(got[40 * 160 + 1] === c565(D1_DEFAULTS.cyan), 'D1 内框左线缺失');
  assert(got[40 * 160 + 158] === c565(D1_DEFAULTS.cyan), 'D1 内框右线缺失');
  assert(got[17 * 160 + 10] === c565(D1_DEFAULTS.cyan) && got[17 * 160 + 40] === c565(D1_DEFAULTS.dim), 'D1 顶部分隔线双色段错误');
  assert(got[47 * 160 + 56] === c565(D1_DEFAULTS.bg), 'D1 25% 刻度切口应为背景色');
  assert(got[47 * 160 + 75] === c565(D1_DEFAULTS.cyan) && got[47 * 160 + 79] === c565(D1_DEFAULTS.dim), 'D1 50% 进度填充边界错误');
  assert(got[66 * 160 + 5] === c565(D1_DEFAULTS.panel) && got[76 * 160 + 155] === c565(D1_DEFAULTS.panel), 'D1 底部信息条底色错误');
  assert(got[77 * 160 + 80] === c565(D1_DEFAULTS.bg), 'D1 底条与内框间应留背景间隙');
}

// ---------- D2 测试 ----------
// 1. 25 段细颗粒电平柱（2.3.13 起）：全部整数百分比 0..100 + 小数四舍五入/越界边界，逐段验证两柱 25 行与间距
const SEG25 = [
  ...Array.from({ length: 101 }, (_, i) => i),
  -10, 0.49, 0.5, 3.49, 3.5, 4.49, 4.5, 95.49, 95.5, 99.49, 99.5, 115,
];
function d2Segs25(v) {
  const p = Math.min(100, Math.max(0, expectedPct(v)));
  return Math.min(25, Math.max(0, Math.trunc((p * 25 + 99) / 100)));
}
SEG25.forEach((v, i) => {
  const mv = SEG25[(i * 7 + 3) % SEG25.length];
  const { got, ref } = compareD2(`D2 细颗粒电平阈值 #${i} cpu=${v}`, {
    ...BASE,
    cpu: v,
    mem: mv,
    ip: IPS[i % IPS.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
  });
  const pink565 = ref.pal.pink;
  const cyan565 = ref.pal.cyan;
  const track565 = ref.pal.track;
  const bg565 = hexToRgb565(D2_DEFAULTS.bg);
  const segsC = d2Segs25(v);
  const segsM = d2Segs25(mv);
  // 第 s 段 y=16+s*2（段高 1px），段间 1px 暗缝 y+1 保持底色 bg；柱内 x=9..21 / 31..43 边缘与中心一致
  for (let s = 0; s < 25; s++) {
    const y = 16 + s * 2;
    const fromBottom = 24 - s;
    assert(got[y * 160 + 15] === (fromBottom < segsC ? pink565 : track565), `D2 cpu=${v} 第 ${s} 行电平颜色错误`);
    assert(got[y * 160 + 37] === (fromBottom < segsM ? cyan565 : track565), `D2 mem=${mv} 第 ${s} 行电平颜色错误`);
    assert(got[y * 160 + 9] === (fromBottom < segsC ? pink565 : track565) && got[y * 160 + 21] === (fromBottom < segsC ? pink565 : track565), `D2 第 ${s} 行 CPU 柱宽边界错误`);
    if (s < 24) {
      assert(got[(y + 1) * 160 + 15] === bg565 && got[(y + 1) * 160 + 37] === bg565, `D2 第 ${s} 行颗粒间距暗缝颜色错误`);
    }
  }
  // 柱顶标签契约：6x10（墨迹 17×7），CPU/MEM 净距 ≥3px，底缘低于电平柱顶 y=16 至少 3px 净空
  const cpuLabel = ref.textBoxes.find((b) => b.text === 'CPU');
  const memLabel = ref.textBoxes.find((b) => b.text === 'MEM');
  assert(cpuLabel && memLabel, 'D2 缺少 CPU/MEM 标签文本框');
  assert(cpuLabel.right - cpuLabel.left + 1 === 17 && cpuLabel.bottom - cpuLabel.top + 1 === 7, `D2 CPU 标签应为 6x10（17×7），实际 ${cpuLabel.right - cpuLabel.left + 1}×${cpuLabel.bottom - cpuLabel.top + 1}`);
  assert(memLabel.right - memLabel.left + 1 === 17 && memLabel.bottom - memLabel.top + 1 === 7, 'D2 MEM 标签应为 6x10（17×7）');
  assert(memLabel.left - cpuLabel.right - 1 >= 3, `D2 CPU 与 MEM 标签净距不足: ${memLabel.left - cpuLabel.right - 1}`);
  assert(cpuLabel.bottom <= 13 && memLabel.bottom <= 13, `D2 标签底部与电平柱顶间距不足: bottom=${cpuLabel.bottom},${memLabel.bottom}`);
});
// 个位数显示契约：0% 全暗、1% 起亮首格，1–4%→1 格、5–8%→2 格、9–12%→3 格、100%→25 格
assert(d2Segs25(0) === 0 && d2Segs25(1) === 1 && d2Segs25(4) === 1 && d2Segs25(5) === 2 && d2Segs25(8) === 2 && d2Segs25(9) === 3 && d2Segs25(100) === 25, 'D2 个位数细颗粒点亮契约不符');

// 2. D2 IP 字号契约：6x13B 墨迹宽 ≤90 保留大字（含 192.168.1.6 / 192.168.100.200 / 255.255.255.255）
for (const [ip, wantLarge] of [
  ['1.1.1.1', true],
  ['192.168.1.6', true],
  ['192.168.100.200', true],
  ['255.255.255.255', true],
  ['192.168.100.2000', false],
  ['12345678901234567890123', false],
]) {
  const { ref } = compareD2(`D2 IP 字号 ${ip}`, { ...BASE, ip });
  const boxInfo = ref.textBoxes.find((b) => b.text === ip);
  assert(boxInfo, `D2 IP 文本框未找到: ${ip}`);
  const h = boxInfo.bottom - boxInfo.top + 1;
  if (wantLarge) assert(h >= 9, `D2 IP ${ip} 应为 6x13B 大字（墨迹高 ${h}）`);
  else assert(h <= 7, `D2 IP ${ip} 应降 5x8 小字（墨迹高 ${h}）`);
}

// 3. D2 信号格已去除、温度小方块已去除、IP 卡页签保留探针
{
  const { got, ref } = compareD2('D2 装饰探针', BASE);
  const bg565 = hexToRgb565(D2_DEFAULTS.bg);
  const pink565 = hexToRgb565(D2_DEFAULTS.pink);
  const track565 = hexToRgb565(D2_DEFAULTS.track);
  const panel565 = hexToRgb565(D2_DEFAULTS.panel);
  // 原信号格所在矩形 x=96..115, y=4..14（默认短设备名 fnos 右缘 ≤86、时钟左缘 ≥127 之间）必须全部为纯背景
  for (let y = 4; y <= 14; y++) {
    for (let x = 96; x <= 115; x++) {
      assert(got[y * 160 + x] === bg565, `D2 顶栏信号格未去干净 (${x},${y})`);
    }
  }
  // 45°C 居中于左区（墨迹左缘 x=14），原温度小方块位置 (12,71) 必须为纯背景
  assert(got[71 * 160 + 12] === bg565 && got[72 * 160 + 12] === bg565, 'D2 温度小方块未去干净');
  const tbox = ref.textBoxes.find((b) => b.text === '45°C');
  assert(tbox.left === 14 && tbox.right === 36, `D2 温度应居中于左区 x=14..36，实际 ${tbox.left}..${tbox.right}`);
  assert(got[70 * 160 + 59] === pink565 && got[70 * 160 + 155] === panel565, 'D2 IP 卡左页签或底色错误（页签应保留）');
  assert(got[10 * 160 + 53] === track565, 'D2 左右分区竖分隔线缺失');
}

// 实时设备名契约（界面 6 / 7）：顶栏显示推送 name 而非写死 fnOS，超长截断不撞时钟，像素随 name 改变
{
  const baseIn = { ...BASE, ts: 52560 };
  for (const [fn, leftX, clockRight] of [
    [(inp, o) => compareD1('D1 设备名', inp, o), 10, 150],
    [(inp, o) => compareD2('D2 设备名', inp, o), 60, 156],
  ]) {
    const refFnos = fn({ ...baseIn, name: 'fnOS' }, {});
    for (const name of ['my-nas', 'fnos', 'pc-01', 'a-very-long-hostname-for-nas-device.example', null]) {
      const { got, ref } = fn({ ...baseIn, name }, {});
      if (ref.texts.includes('fnOS')) throw new Error(`name=${name} 时屏幕仍出现写死的 fnOS`);
      const nameBox = ref.textBoxes.find((b) => b.left === leftX && b.top < 18);
      const clockBox = ref.textBoxes.find((b) => b.right === clockRight && b.top < 18);
      assert(nameBox && clockBox, '顶栏缺少设备名或时钟文本框');
      assert(nameBox.right + 8 < clockBox.left, `设备名与时钟间隙不足: ${nameBox.right} vs ${clockBox.left}`);
      if (typeof name === 'string') { assert(name.startsWith(nameBox.text) && nameBox.text.length >= Math.min(name.length, 8), `设备名显示不符: ${nameBox.text} 应非空截断自 ${name}`); if (!name.startsWith('a-very')) assert(nameBox.text === name, `设备名应完整显示: ${nameBox.text} != ${name}`); }
      assert(diffCount(got, refFnos.got).n > 0, `name=${name} 画面未随设备名改变`);
    }
  }
}

// ---------- 配色覆盖、非法回默认、防跨帧残留与 accentOverride 隔离 ----------
function testPalettes(uiType, keys, defaults) {
  const custom = {};
  keys.forEach((k, i) => { custom[k] = ['#112233', '#445566', '#AABBCC', '#22CC88', '#EE5577', '#F8F8F0', '#334455'][i]; });
  const cases = [
    { label: '默认配色', colors: undefined },
    { label: '7 槽全自定义', colors: custom },
    { label: '部分覆盖', colors: { [keys[2]]: '#FF00AA', [keys[0]]: '#010203' } },
    { label: '未知键忽略', colors: { accent: '#00FFFF', purple: '#00FF00', [keys[1]]: '#ABCDEF' } },
    { label: '非法 hex 回默认', colors: { [keys[2]]: '#GGGGGG', [keys[3]]: 'red', [keys[0]]: '#12345', [keys[4]]: '#FFAA33' } },
  ];
  for (const ui of [uiType]) {
    for (const pc of cases) {
      for (let k = 0; k < 8; k++) {
        const input = {
          ...BASE,
          cpu: [0, 23, 88, 100][k % 4],
          mem: [100, 41, 12, 56][k % 4],
          ip: IPS[k % IPS.length],
          ts: CLOCK_TS[k % CLOCK_TS.length],
          __colors: pc.colors,
        };
        if (ui === 'd1') compareD1(`${uiType} ${pc.label}`, input, { accentOverride: '#FF00FF' });
        else compareD2(`${uiType} ${pc.label}`, input, { accentOverride: '#FF00FF' });
      }
    }
    // 先打自定义色再发非法色：必须与纯默认逐像素一致（不残留上一帧）
    const frameCustom = ui === 'd1'
      ? sim.renderTftFrame({ ...BASE, uiType: ui }, undefined, { [keys[2]]: '#123456' })
      : sim.renderTftFrame({ ...BASE, uiType: ui }, undefined, { [keys[2]]: '#123456' });
    const frameAfterBad = ui === 'd1'
      ? sim.renderTftFrame({ ...BASE, uiType: ui }, undefined, { [keys[2]]: 'not-hex' })
      : sim.renderTftFrame({ ...BASE, uiType: ui }, undefined, { [keys[2]]: 'not-hex' });
    const frameDefault = sim.renderTftFrame({ ...BASE, uiType: ui });
    assert(diffCount(frameCustom, frameDefault).n > 0, `${uiType} 自定义 ${keys[2]} 应改变画面`);
    assert(diffCount(frameAfterBad, frameDefault).n === 0, `${uiType} 非法 ${keys[2]} 未回默认（跨帧残留）`);
  }
  assert(Object.keys(sim.UI_COLOR_DEFAULTS[uiType]).join(',') === keys.join(','), `${uiType} 默认键顺序不符`);
  for (const k of keys) {
    assert(sim.UI_COLOR_DEFAULTS[uiType][k].toUpperCase() === defaults[k].toUpperCase(), `${uiType}.${k} 默认色与 screen-engine 不一致`);
  }
}
testPalettes('d1', D1_KEYS, D1_DEFAULTS);
testPalettes('d2', D2_KEYS, D2_DEFAULTS);

// 随机压力帧（确定性 LCG）：600 帧混合极端输入
let seed = 0x20251225;
function rand() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
for (let i = 0; i < 300; i++) {
  const inp = {
    ...BASE,
    cpu: rand() * 100,
    mem: rand() * 100,
    cputemp: i % 7 === 0 ? null : 20 + rand() * 80,
    rx: Math.floor(rand() * 5000000),
    tx: Math.floor(rand() * 5000000),
    ip: IPS[i % IPS.length],
    ts: CLOCK_TS[i % CLOCK_TS.length],
  };
  compareD1(`D1 随机 #${i}`, inp);
  compareD2(`D2 随机 #${i}`, inp);
}

// 旧 uiType 未知值仍回退 card；d1/d2 切换不影响其它布局默认配色
assert(sim.renderTftFrame({ ...BASE, uiType: 'd9' }).length === 160 * 80, '未知 uiType 回退异常');

console.log(
  `D1/D2 像素级一致性测试全部通过：D1 ${checkedD1} 帧 + D2 ${checkedD2} 帧与生产头文件机械生成场景逐像素 0 差异，` +
  '25 段细颗粒逐行探针与个位数点亮契约、标签 6x10 尺寸间距、IP 字号档位、温度/网速边界、时钟边界、文案契约、无重叠/无缺字、DIY 配色与非法回退/accent 隔离均通过'
);
