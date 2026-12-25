import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { BLUEPRINT_DATA } from './blueprint-data.js';
import { MESH_REPORT } from './mesh-report.js';
import { renderEvaPixels, PixelCanvas, rgb565ToRgb888, hexToRgb565 } from './screen-engine.js';
import { textL, textR } from './screen-scenes.js';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- 配色预设（聚焦参考图配色：黑壳 + 紫罗兰 + 翠绿 + 浅灰 + 暖橙） ----------
const SCHEMES = {
  classic: {
    case: '#222226', body: '#9659E3', trim: '#18C96B', core: '#D2D5D8', signal: '#F59216', screenTheme: 'classic',
    note: '参考图配色关系：炭黑外壳包边、明亮紫罗兰主板、四块翠绿角块、左右浅灰侧条、对角一点暖橙，普通 4 槽 AMS 即可直出。',
  },
  whiteShell: {
    case: '#ECE9E2', body: '#9659E3', trim: '#18C96B', core: '#D2D5D8', signal: '#F59216', screenTheme: 'whiteShell',
    note: '直接沿用 A 原版云朵白底座与上盖（外壳两件都不用重打），只换一块四色平板前面板即可。',
  },
  dark: {
    case: '#1A1722', body: '#7B42C8', trim: '#22E07A', core: '#B8BEC8', signal: '#FFA020', screenTheme: 'dark',
    note: '低明度深紫罗兰配更亮的翠绿与暖橙，侧条压成冷灰；几何完全相同，只靠颜色气质变化。',
  },
};

const F = { F_5X8: 0, F_6X10: 1, F_6X13: 2, F_6X13B: 3, F_7X13B: 4, F_10X20: 6, F_WQY12: 7 };

const state = {
  variant: 'eva',
  scheme: 'classic',
  colors: { ...pickColors(SCHEMES.classic) },
  colorMode: 'ams',
  simLive: true,
  explodeTarget: 0,
  explodeCurrent: 0,
  autoRotate: false,
  dims: true,
  xray: false,
  view: 'iso',
  blueDims: true,
  blueZones: true,
  blueWire: false,
  feature: 'green',
  section: 'side',
  printTab: 'ams',
};

function pickColors(s) {
  return { case: s.case, body: s.body, trim: s.trim, core: s.core, signal: s.signal };
}

const sim = { cpu: 23, mem: 41, ip: '192.168.1.6', clock: fmtClock() };

function fmtClock(d = new Date()) {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

let toastTimer = 0;
function showToast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.classList.add('is-visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-visible'), 2400);
}

// ---------- 屏幕渲染（唯一配色参考布局；A 对照显示原厂 dash；3D/图纸贴图带黑色屏幕内框） ----------
const tmp160 = document.createElement('canvas');
tmp160.width = 160; tmp160.height = 80;
const stockPx = new PixelCanvas();
const screenTexCanvas = document.createElement('canvas');
screenTexCanvas.width = 640;
screenTexCanvas.height = 354;
const screenTexCtx = screenTexCanvas.getContext('2d');

let lastScreenSig = '';
let lastAudit = null;
let screenDataUrl = '';
let refSig = '';

function putPixelsTo160(buf) {
  const ctx = tmp160.getContext('2d');
  const img = ctx.createImageData(160, 80);
  for (let i = 0; i < buf.length; i++) {
    const [r, g, b] = rgb565ToRgb888(buf[i]);
    img.data[i * 4] = r; img.data[i * 4 + 1] = g; img.data[i * 4 + 2] = b; img.data[i * 4 + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}

function blit160(canvas, dw, dh) {
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(tmp160, 0, 0, dw, dh);
}

function drawStockDash() {
  const g = stockPx;
  const bg = hexToRgb565('#0D0D10');
  const white = hexToRgb565('#FAFAFA');
  const grey = hexToRgb565('#9EA0A4');
  const blue = hexToRgb565('#4F8CFF');
  const track = hexToRgb565('#2C2E32');
  g.reset();
  g.fillRect(0, 0, 160, 80, bg);
  textL(g, 'fnos', 4, 0, 14, white, F.F_WQY12);
  textR(g, sim.clock, 155, 0, 14, grey, F.F_6X13);
  textL(g, 'CPU', 4, 17, 14, grey, F.F_WQY12);
  textR(g, `${sim.cpu}%`, 155, 17, 14, blue, F.F_7X13B);
  g.fillRect(4, 32, 152, 6, track);
  g.fillRect(4, 32, Math.round(152 * sim.cpu / 100), 6, blue);
  textL(g, '内存', 4, 41, 14, grey, F.F_WQY12);
  textR(g, `${sim.mem}%`, 155, 41, 14, blue, F.F_7X13B);
  g.fillRect(4, 56, 152, 6, track);
  g.fillRect(4, 56, Math.round(152 * sim.mem / 100), 6, blue);
  textL(g, '3.2M', 4, 64, 12, grey, F.F_6X13B);
  textR(g, sim.ip, 155, 64, 12, white, F.F_6X13B);
  return g.buf;
}

function screenThemeKey() {
  return (SCHEMES[state.scheme] && SCHEMES[state.scheme].screenTheme) || 'classic';
}

function renderScreen(force = false) {
  sim.clock = fmtClock();
  const nextRefSig = [screenThemeKey(), sim.cpu, sim.mem, sim.clock].join('|');
  if (nextRefSig !== refSig) {
    refSig = nextRefSig;
    const refR = renderEvaPixels({ theme: screenThemeKey(), state: { cpu: sim.cpu, mem: sim.mem, ip: sim.ip, clock: sim.clock, name: 'fnos' } });
    putPixelsTo160(refR.pixels);
    blit160($('#refScreen'), 640, 320);
  }

  const sig = [state.variant, screenThemeKey(), sim.cpu, sim.mem, sim.clock].join('|');
  if (!force && sig === lastScreenSig) return false;
  lastScreenSig = sig;

  let mainBuf;
  if (state.variant === 'a') {
    mainBuf = drawStockDash();
  } else {
    const r = renderEvaPixels({ theme: screenThemeKey(), state: { cpu: sim.cpu, mem: sim.mem, ip: sim.ip, clock: sim.clock, name: 'fnos' } });
    lastAudit = r;
    mainBuf = r.pixels;
  }
  putPixelsTo160(mainBuf);
  blit160($('#miniScreen'), 480, 240);

  // 黑色屏幕内框：四边各约 1.3mm 黑边，对应参考图黑色屏幕框与真实 LCD 黑边
  screenTexCtx.fillStyle = '#16161B';
  screenTexCtx.fillRect(0, 0, 640, 354);
  screenTexCtx.imageSmoothingEnabled = false;
  screenTexCtx.drawImage(tmp160, 32, 33, 576, 288);
  screenDataUrl = screenTexCanvas.toDataURL('image/png');
  if (three.texture) three.texture.needsUpdate = true;

  const glow = three.screenLight;
  if (glow) {
    if (state.variant === 'a') { glow.color.set('#4F8CFF'); glow.intensity = 1.0; }
    else { glow.color.set('#18C96B'); glow.intensity = 1.0; }
  }
  return true;
}

function updateBlueprintScreenOnly() {
  const img = $('#bpScreenImage');
  if (img && screenDataUrl) img.setAttribute('href', screenDataUrl);
}

// ---------- 首页小正视图 ----------
function renderHeroMini() {
  const b = BLUEPRINT_DATA.front;
  const isA = state.variant === 'a';
  $('#heroMiniFront').innerHTML = `
    <svg viewBox="0 0 230 178" role="img" aria-label="当前前面板缩略正视图">
      <rect x="44" y="16" width="142" height="149" rx="14" fill="${isA ? '#26262A' : '#2E2440'}" stroke="rgba(246,242,252,0.25)" stroke-width="1.5"/>
      ${!isA ? `<g transform="matrix(-3.55,0,0,-3.55,186,165)">
        <path d="${b.body}" fill="${state.colors.body}" fill-rule="evenodd"/>
        <path d="${b.trim}" fill="${state.colors.trim}" fill-rule="evenodd"/>
        <path d="${b.core}" fill="${state.colors.core}" fill-rule="evenodd"/>
        <path d="${b.signal}" fill="${state.colors.signal}" fill-rule="evenodd"/>
      </g>` : ''}
      <rect x="69.74" y="61.87" width="90.53" height="50.05" fill="#16161B"/>
      ${screenDataUrl ? `<image href="${screenDataUrl}" x="69.74" y="61.87" width="90.53" height="50.05" preserveAspectRatio="none"/>` : ''}
      <text x="115" y="175" text-anchor="middle" font-family="Cascadia Mono, Consolas, monospace" font-size="9" fill="#B9ACD6">${isA ? 'A BASELINE · 40 × 42' : 'E COLOR BLOCK · FLUSH 0.4mm'}</text>
    </svg>`;
}

// ---------- 工程蓝图与特征 ----------
const FEATURES_E = [
  { key: 'green', label: '翠绿角块（4 块）' },
  { key: 'grey', label: '浅灰侧条（2 条）' },
  { key: 'orange', label: '对角暖橙点缀（2 枚）' },
  { key: 'purple', label: '紫罗兰主面与齐平沟槽' },
  { key: 'screw', label: '四角沉孔与 A 继承边界' },
];

const FEATURES_A = [
  { key: 'flat', label: 'A 平板外廓与倒角' },
  { key: 'screen', label: 'A 原屏幕阶梯窗' },
  { key: 'screw', label: 'A 四角合壳沉孔' },
];

function chamferArr(x0, y0, w, h, c) {
  return [
    [x0 + c, y0], [x0 + w - c, y0], [x0 + w, y0 + c], [x0 + w, y0 + h - c],
    [x0 + w - c, y0 + h], [x0 + c, y0 + h], [x0, y0 + h - c], [x0, y0 + c],
  ];
}

const P_GREEN_FRAMES = [
  chamferArr(1.7, 8.2, 4.6, 6.4, 1.0), chamferArr(1.7, 28.2, 4.6, 6.4, 1.0),
  chamferArr(33.7, 8.2, 4.6, 6.4, 1.0), chamferArr(33.7, 28.2, 4.6, 6.4, 1.0),
];
const P_GREY_FRAMES = [chamferArr(1.7, 15.8, 4.6, 11.2, 0.8), chamferArr(33.7, 15.8, 4.6, 11.2, 0.8)];
const P_ORANGE_1 = [[23.4, 34.4], [32.2, 34.4], [27.7, 30.0]];
const P_ORANGE_2 = [[16.6, 9.6], [7.8, 9.6], [12.3, 14.0]];

function featureInfo(key) {
  const minWall = MESH_REPORT.pocketMinWallMm || 1.4;
  if (state.variant === 'a') {
    if (key === 'screen') return {
      tag: 'A 原结构 · 严格不动', title: '屏幕阶梯窗与固定结构',
      desc: '穿透开口、右侧背部 1.7mm 阶梯下沉、背部 4 个屏幕固定圆坑与 18.9×5×1.8mm 元件坑完全复制 A。屏幕仍从背面用 4 颗 M2×3 自攻锁紧。',
      specs: [['正视贯通开口', '25.5 × 14.1 mm'], ['右侧背阶梯', '深 1.7 mm（底面 z=1.5）'], ['屏幕固定圆坑', '4 × ⌀1.8 × 深 1.0（背面盲孔）'], ['背部元件坑', '18.9 × 5.0 × 深 1.8（非贯通）']],
    };
    if (key === 'screw') return {
      tag: 'A 原结构 · 合壳基准', title: '四角合壳沉孔',
      desc: '四角锁孔中心与 B/C/D1/D2 统一：⌀2.3mm 通孔配正面 ⌀3.5×深 1.2mm 沉孔，使用 M2×8 自攻螺丝锁付上盖与底座。E 也完全沿用这一规格。',
      specs: [['孔心位置', '距左右边 3.0，距上下边 4.15'], ['通孔', '4 × ⌀2.3 mm'], ['沉孔', '4 × ⌀3.5 × 深 1.2 mm'], ['合壳螺丝', 'M2×8 自攻']],
    };
    return {
      tag: '对照基准', title: 'A 的 40×42 R4 平板',
      desc: 'A 是纯平圆角平板，外廓 40×42、厚 3.2mm、正面倒角 0.6mm。E 保持完全相同的平板外廓与安装界面，只把正面划分为参考图配色的四色齐平色区。',
      specs: [['核心外廓', '40.0 × 42.0 mm'], ['背板厚度', '3.2 mm'], ['外角圆角 / 倒角', 'R4 / 0.6 mm'], ['A 正面最大浮雕', '0 mm（纯平面）']],
    };
  }

  const map = {
    green: {
      tag: '第一撞色 · AMS trim 槽', title: '四角四块翠绿块（trim.stl）',
      desc: '对应参考图四角的翠绿大色块：左右两列、上下各一块，竖长切角造型，位于视窗两侧外带，不碰视窗也不碰螺丝沉孔。每块翠绿都是 0.4mm 厚齐平嵌件，顶面与紫罗兰面板完全同高，四周被 0.4mm 细沟槽勾勒。',
      specs: [['数量与排布', '4 块（左上 / 左下 / 右上 / 右下对称）'], ['单块嵌件尺寸', '3.8 × 5.6 mm（外框 4.6 × 6.4）'], ['顶面高度', 'z=-0.4（与紫面齐平，厚 0.4mm）'], ['默认耗材色 / AMS 分件', `${state.colors.trim} / trim.stl`]],
    },
    grey: {
      tag: '节奏平衡色 · AMS core 槽', title: '左右两条浅灰侧条（core.stl）',
      desc: '参考图里两条浅灰块夹在左侧上下绿块与右侧上下绿块之间，用中性浅灰把高饱和的紫和绿隔开、让正面不刺眼。放在视窗左右外侧的正中位置，与上下翠绿块之间各留 1.2mm 连续紫桥。',
      specs: [['数量与排布', '2 条（左右镜像，y 中心 21.4）'], ['单条嵌件尺寸', '3.8 × 10.4 mm（外框 4.6 × 11.2）'], ['距屏幕视窗净距', '嵌件距窗 1.35 mm（外框紫桥 0.95 mm）'], ['默认耗材色 / AMS 分件', `${state.colors.core} / core.stl`]],
    },
    orange: {
      tag: '对角点睛 · AMS signal 槽', title: '对角两枚暖橙小三角（signal.stl）',
      desc: '正视图左上、右下对角排布：长底边（斜边）在外侧水平且与上下排翠绿块外顶边平齐，顶角朝内指向屏幕顶边/底边并留出间距，两枚关于视窗中心 (20, 22) 严格点对称。平面嵌件与紫面齐平，无任何立体尖刺。',
      specs: [['数量与位置', '2 枚（正视左上 + 右下，关于 (20,22) 对称）'], ['单块外框尺寸', '长底边 8.8 × 高 4.4 mm（等腰直角三角形）'], ['顶面高度', 'z=-0.4（与其余色面齐平）'], ['默认耗材色 / AMS 分件', `${state.colors.signal} / signal.stl`]],
    },
    purple: {
      tag: '主色与齐平工艺 · body.stl', title: '紫罗兰主面与 0.4mm 齐平沟槽',
      desc: '整面板主色是参考图的紫罗兰色，色层厚 0.4mm（对应打印高度 Z=3.2→3.6mm 最后两层），所有色块顶面都齐平在 z=-0.4。每块色嵌件与外框之间形成 0.4mm 宽、0.4mm 深的细沟槽，沟槽底精确落在 A 原正面 z=0：不向 A 的 3.2mm 板内挖一丝一毫，因此背坑前壁厚分毫未减。相邻色块外框之间保有 ≥1.2mm 紫桥，紫色面板实测为单一连通整体。',
      specs: [['紫面 / 嵌件顶面高度', '统一 z=-0.4（含背板局部总厚 3.6mm）'], ['分色沟槽', '宽 0.4 mm × 深 0.4 mm（底在 z=0）'], ['相邻色区紫桥宽度', '≥ 1.2 mm（body 实测 1 个连通体）'], ['单色后补色', '顺 0.4mm 沟槽框线笔涂后擦平']],
    },
    screw: {
      tag: '装配零容忍区', title: '四角合壳沉孔与 A 继承边界',
      desc: `四角孔心、⌀2.3 通孔与 ⌀3.5×深 1.2 沉孔与 A 完全一致，所有色层与色块外框都避开半径 2.5mm 禁布圆，沉孔外留 0.75mm 宽纯平压环（表面精确在 z=0）。正面没有任何初号机字样、没有 01 图案、没有新增孔洞；屏幕仍是 A 原 25.5×14.1mm 贯通窗，黑色屏幕内框由屏幕黑边与贴图呈现。`,
      specs: [['孔心位置', '距左右 3.0 / 距上下 4.15 mm'], ['通孔 / 沉孔', '⌀2.3 / ⌀3.5×深 1.2 mm'], ['禁布区表面高度', 'z=0（连 0.4mm 色层也不侵入）'], ['背坑前最小壁厚', `${minWall.toFixed(2)} mm（与 A 原板 1.40 持平）`]],
    },
  };
  return map[key] || map.green;
}

function blueprintColors() {
  if (state.blueWire) return { body: 'none', trim: 'none', core: 'none', signal: 'none', groove: '#F5F3FA', stroke: '#2B1B45', paper: '#F5F3FA' };
  const isA = state.variant === 'a';
  return {
    body: isA ? '#26262A' : state.colors.body,
    trim: isA ? '#26262A' : state.colors.trim,
    core: isA ? '#26262A' : state.colors.core,
    signal: isA ? '#26262A' : state.colors.signal,
    groove: '#2E2342',
    stroke: '#241736',
    paper: '#F1EEF8',
  };
}

function renderFeatureButtons() {
  const list = state.variant === 'a' ? FEATURES_A : FEATURES_E;
  if (!list.some((f) => f.key === state.feature)) state.feature = list[0].key;
  $('#featureButtons').innerHTML = list.map((f, i) => {
    const on = f.key === state.feature;
    return `<button type="button" data-feature="${f.key}" class="${on ? 'is-active' : ''}" aria-pressed="${on}"><span>${String(i + 1).padStart(2, '0')}</span>${f.label}</button>`;
  }).join('');
}

function updateFeatureInspector() {
  const d = featureInfo(state.feature);
  $('#featureTag').textContent = d.tag;
  $('#featureTitle').textContent = d.title;
  $('#featureDesc').textContent = d.desc;
  $('#featureSpecs').innerHTML = d.specs.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  $$('#featureButtons button').forEach((b) => {
    const on = b.dataset.feature === state.feature;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $$('#blueprintSvg .bp-hit').forEach((g) => g.classList.toggle('is-selected', g.dataset.feature === state.feature));
}

function selectFeature(key) {
  state.feature = key;
  updateFeatureInspector();
}

function renderBlueprint() {
  const c = blueprintColors();
  const isA = state.variant === 'a';
  const b = BLUEPRINT_DATA.front;
  const sx = (x) => 540 - 11 * x;
  const sy = (y) => 518 - 11 * y;
  const polyLocal = (pts) => pts.map(([x, y]) => `${x},${y}`).join(' ');
  const M = 'matrix(-11,0,0,-11,540,518)';
  const pathLocal = (d, fill, stroke = c.stroke, sw = 1.2) =>
    d ? `<path d="${d}" transform="${M}" fill="${fill}" fill-rule="evenodd" stroke="${stroke}" stroke-width="${sw}" vector-effect="non-scaling-stroke"/>` : '';
  // 嵌件先描 0.4mm 深色沟槽环再填实色（paint-order 使内侧一半描边被填充盖住，外侧恰好露出 4.4px = 0.4mm 沟槽）
  const inlayPath = (d, fill) =>
    d ? `<path d="${d}" transform="${M}" fill="${fill}" fill-rule="evenodd" stroke="${c.groove}" stroke-width="8.8" paint-order="stroke fill" vector-effect="non-scaling-stroke"/>` : '';
  const line = (x1, y1, x2, y2, stroke = '#5E5472') =>
    `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="1.2"/>`;

  const hit = (key, label, inner) =>
    `<g class="bp-hit" data-feature="${key}" tabindex="0" role="button" aria-label="${label}" style="pointer-events:all">${inner}</g>`;
  const hlPolyLocal = (pts) => `<polygon points="${polyLocal(pts)}" class="hl" fill="transparent" stroke="transparent" vector-effect="non-scaling-stroke"/>`;

  let hitZones = '';
  if (isA) {
    hitZones = [
      hit('flat', 'A 平板外廓说明', `<rect x="100" y="56" width="440" height="462" rx="44" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('screen', 'A 屏幕阶梯窗说明', `<rect x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('screw', 'A 四角沉孔说明', [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${3.3 * 11}" class="hl" fill="transparent" stroke="transparent"/>`).join('')),
    ].join('');
  } else {
    // 大面积紫底热区放在最底层，具体小块热区放在后面以优先命中
    hitZones = [
      hit('purple', '紫罗兰主面与齐平沟槽说明', `<rect x="100" y="56" width="440" height="462" rx="44" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('grey', '浅灰侧条说明', `<g transform="${M}">${P_GREY_FRAMES.map(hlPolyLocal).join('')}</g>`),
      hit('green', '翠绿角块说明', `<g transform="${M}">${P_GREEN_FRAMES.map(hlPolyLocal).join('')}</g>`),
      hit('orange', '暖橙对角点缀说明', `<g transform="${M}">${hlPolyLocal(P_ORANGE_1)}${hlPolyLocal(P_ORANGE_2)}</g>`),
      hit('screw', '四角沉孔禁布环说明', `<g transform="${M}">${[[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.2" class="hl" fill="transparent" stroke="transparent" vector-effect="non-scaling-stroke"/>`).join('')}</g>`),
    ].join('');
  }

  const dims = state.blueDims ? `
    <g font-family="Cascadia Mono, Consolas, monospace" font-size="12" font-weight="700" fill="#4B3672">
      ${line(100, 518, 100, 568)}${line(540, 518, 540, 568)}
      <line x1="100" y1="556" x2="540" y2="556" stroke="#5B3FA8" stroke-width="1.4" marker-start="url(#bpArr)" marker-end="url(#bpArr)"/>
      <rect x="258" y="545" width="124" height="22" rx="3" fill="${c.paper}"/>
      <text x="320" y="560" text-anchor="middle">40.0 mm</text>

      ${line(540, 56, 584, 56)}${line(540, 518, 584, 518)}
      <line x1="574" y1="56" x2="574" y2="518" stroke="#5B3FA8" stroke-width="1.4" marker-start="url(#bpArr)" marker-end="url(#bpArr)"/>
      <g transform="translate(590,287) rotate(-90)"><rect x="-46" y="-11" width="92" height="22" rx="3" fill="${c.paper}"/><text x="0" y="4" text-anchor="middle">42.0 mm</text></g>

      <text x="320" y="48" text-anchor="middle" font-size="10.5" fill="#5B3FA8">${isA ? 'R4 圆角 · 正面倒角 0.6' : '与 A 完全相同 40×42 R4 外廓 · 零立体造型'}</text>
      <rect x="230" y="360" width="180" height="19" rx="3" fill="rgba(241,238,248,0.94)"/>
      <text x="320" y="373.5" text-anchor="middle" font-size="10.5" fill="#4B3672">视窗 25.5 × 14.1（A 原窗）</text>
    </g>` : '';

  const zones = state.blueZones ? `
    <g pointer-events="none">
      ${[[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `
        ${isA ? '' : `<circle cx="${sx(x)}" cy="${sy(y)}" r="${2.5 * 11}" fill="none" stroke="#D97706" stroke-width="1.1" stroke-dasharray="4 3"/>`}
        ${isA ? `<circle cx="${sx(x)}" cy="${sy(y)}" r="${1.75 * 11}" fill="none" stroke="#334155" stroke-width="1.2"/>` : ''}
      `).join('')}
      <rect x="${sx(31.45)}" y="${sy(34.2)}" width="${18.9 * 11}" height="${5 * 11}" fill="url(#bpHatch)" stroke="#D97706" stroke-width="1.2" stroke-dasharray="5 3"/>
      <g font-family="Microsoft YaHei, sans-serif" font-size="10" font-weight="700">
        <rect x="285" y="${sy(34.2) + 6}" width="110" height="18" rx="3" fill="rgba(255,249,235,0.94)" stroke="#E5A445"/>
        <text x="290" y="${sy(34.2) + 18.5}" font-size="9.5" fill="#9A5B0B">背坑 18.9×5 投影</text>
        ${[[9.25, 12.5], [34.45, 12.4], [9.65, 31.7], [34.65, 31.5]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${0.9 * 11}" fill="none" stroke="#0E7490" stroke-width="1.2" stroke-dasharray="2 2"/>`).join('')}
      </g>
    </g>` : '';

  const screwVisible = isA ? '' : [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) =>
    `<circle cx="${sx(x)}" cy="${sy(y)}" r="${1.75 * 11}" fill="#7852B8" stroke="${c.stroke}" stroke-width="1.1"/><circle cx="${sx(x)}" cy="${sy(y)}" r="${1.15 * 11}" fill="#1B1526"/>`,
  ).join('');

  const bodyArt = isA
    ? `<rect x="100" y="56" width="440" height="462" rx="44" fill="#26262A" stroke="#1F1930" stroke-width="2"/>`
    : state.blueWire
      ? `
      <rect x="100" y="56" width="440" height="462" rx="44" fill="${c.paper}" stroke="#241736" stroke-width="2"/>
      ${pathLocal(b.body, 'none', c.stroke, 1.2)}
      ${pathLocal(b.trim, 'none', c.stroke, 1.2)}
      ${pathLocal(b.core, 'none', c.stroke, 1.2)}
      ${pathLocal(b.signal, 'none', c.stroke, 1.2)}`
      : `
      <rect x="100" y="56" width="440" height="462" rx="44" fill="${c.body}" stroke="#241736" stroke-width="2"/>
      ${inlayPath(b.trim, c.trim)}
      ${inlayPath(b.core, c.core)}
      ${inlayPath(b.signal, c.signal)}
      ${screwVisible}`;

  $('#blueprintMount').innerHTML = `
    <svg id="blueprintSvg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 590" role="img" aria-label="当前方案正视工程图">
      <defs>
        <marker id="bpArr" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,1 L8,4 L0,7 Z" fill="#5B3FA8"/></marker>
        <pattern id="bpHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="rgba(242,138,30,0.10)"/><line x1="0" y1="0" x2="0" y2="8" stroke="#E59A2F" stroke-width="1.5" opacity="0.45"/></pattern>
        <style>
          .bp-hit { cursor: pointer; }
          .bp-hit:hover .hl { fill: rgba(142, 82, 222, 0.10); stroke: #7C3AED; stroke-width: 2.5; }
          .bp-hit.is-selected .hl { fill: rgba(255, 255, 255, 0.06); stroke: #E8472E; stroke-width: 3.0; }
          .bp-hit:focus-visible { outline: none; }
          .bp-hit:focus-visible .hl { fill: rgba(24, 201, 107, 0.18); stroke: #0E8A4C; stroke-width: 3.5; }
        </style>
      </defs>
      <rect x="14" y="10" width="592" height="568" rx="6" fill="${c.paper}" stroke="#CFC6E2"/>
      <text x="28" y="31" font-family="Cascadia Mono, Consolas, monospace" font-size="11" font-weight="700" fill="#5E4C82">${isA ? 'FNFO-A-FP · BASELINE' : 'FNFO-E-FP · COLOR BLOCK SLICE'}</text>
      <text x="592" y="31" text-anchor="end" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#6B5C86">物理正视 · 非镜像</text>

      ${bodyArt}
      <rect x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" fill="#16161B" stroke="#1E1630" stroke-width="2"/>
      ${screenDataUrl ? `<image id="bpScreenImage" href="${screenDataUrl}" x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" preserveAspectRatio="none"/>` : ''}

      ${zones}
      ${dims}
      ${hitZones}
    </svg>`;

  $('#drawingCode').textContent = isA ? 'FNFO-A-FP · BASELINE' : 'FNFO-E-FP · REV 1.4.1';
  $('#blueLegend').innerHTML = isA
    ? '<span><i class="lg-body" style="background:#26262A"></i>A 平板本体</span><span><i class="lg-zone"></i>合壳沉孔 / 背坑投影</span>'
    : `<span><i style="background:${c.body}"></i>紫罗兰主面与压环</span><span><i style="background:${c.trim}"></i>翠绿角块 ×4</span><span><i style="background:${c.core}"></i>浅灰侧条 ×2</span><span><i style="background:${c.signal}"></i>暖橙对角 ×2</span><span><i style="background:${c.groove}"></i>0.4mm 分色沟槽</span>`;
  $('#drawingNote').textContent = isA
    ? 'A 对照组：40×42 R4 平板、正面倒角 0.6mm、无正面浮雕；虚线投影显示隐藏的四角沉孔、背坑与屏幕固定圆坑位置。'
    : '物理正视图：色块边界取自 z=-0.2mm（0.4mm 色层正中）的真实 STL 截交线，外围深色细环宽 4.4 图元 = 0.4mm 分色沟槽（底在 z=0 原正面）。紫罗兰主面与所有色块顶面齐平在 z=-0.4；沉孔外 r=2.5 禁布压环也是纯平紫面。正面不画五官、不立角、不刻 01。';

  renderFeatureButtons();
  updateFeatureInspector();
}

function renderSection() {
  const isSide = state.section === 'side';
  $$('[data-section]').forEach((btn) => {
    const on = btn.dataset.section === state.section;
    btn.classList.toggle('is-active', on);
    btn.setAttribute('aria-pressed', String(on));
  });

  const sec = BLUEPRINT_DATA.sections[state.section];
  const sx = 8.4, sz = 14, X0 = 36, Y0 = 52;
  const X = (y) => X0 + y * sx;
  const Y = (z) => Y0 + z * sz;
  const M = `matrix(${sx},0,0,${sz},${X0},${Y0})`;
  const partPath = (d, fill, stroke) =>
    d ? `<path d="${d}" transform="${M}" fill="${fill}" fill-rule="evenodd" stroke="${stroke}" stroke-width="0.9" vector-effect="non-scaling-stroke"/>` : '';

  const hLine = (z, color, dash, label, dy = 3.5) => `<g>
    <line x1="30" y1="${Y(z)}" x2="412" y2="${Y(z)}" stroke="${color}" stroke-width="1" ${dash ? `stroke-dasharray="${dash}"` : ''} opacity="0.75"/>
    <text x="418" y="${Y(z) + dy}" font-size="11" font-family="Microsoft YaHei, Consolas, sans-serif" fill="${color}" font-weight="700">${label}</text>
  </g>`;

  $('#sectionMount').innerHTML = `
    <svg viewBox="0 0 600 196" role="img" aria-label="${isSide ? '侧带纵剖面' : '对角纵剖面'} STL 截切图">
      <defs>
        <pattern id="secHatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#D97706" stroke-width="1.2" opacity="0.6"/></pattern>
      </defs>
      <rect x="4" y="4" width="592" height="188" rx="5" fill="#F4F1FA"/>
      <path d="${sec.all}" transform="${M}" fill="${state.colors.body}" fill-rule="evenodd" stroke="#2E1850" stroke-width="1.3" vector-effect="non-scaling-stroke"/>
      ${partPath(sec.trim, state.colors.trim, '#0E6B3A')}
      ${partPath(sec.core, state.colors.core, '#4B5563')}
      ${partPath(sec.signal, state.colors.signal, '#8A4B08')}
      ${isSide ? '' : `<rect x="${X(29.2)}" y="${Y(1.4)}" width="${5 * sx}" height="${1.8 * sz}" fill="url(#secHatch)" stroke="#B45309" stroke-width="1" stroke-dasharray="3 2"/>`}
      ${isSide ? '' : `<line x1="${X(14.95)}" y1="112" x2="${X(29.05)}" y2="112" stroke="#5B3FA8" stroke-width="1.2"/><text x="${(X(14.95) + X(29.05)) / 2}" y="124" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" font-weight="700" fill="#4B3672">视窗 14.1mm 贯通</text>`}
      <text x="${X(6.5)}" y="124" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#6B5C86">底侧 y=0</text>
      <text x="${X(35.5)}" y="124" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#6B5C86">顶侧 y=42</text>
      ${hLine(0, '#334155', '', 'z=0 A原正面')}
      ${hLine(-0.4, '#7C3AED', '4 3', 'z=-0.4 色面', -4)}
      ${hLine(3.2, '#334155', '', 'z=3.2 贴床')}
      <text x="24" y="145" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#4B3672">${isSide ? `X=${sec.value.toFixed(1)} 侧带剖：绿—灰—绿嵌件顶面与紫面齐平` : `X=${sec.value.toFixed(1)} 对角剖：橙嵌件、视窗贯通与背坑（虚框 z=1.4）`}</text>
      <text x="24" y="163" font-family="Microsoft YaHei, sans-serif" font-size="11" font-weight="700" fill="#5B3FA8">背面 z=3.2 贴床 · 色面 Z=3.6mm 同高免 Z 暂停</text>
      <text x="24" y="181" font-family="Consolas, monospace" font-size="9.5" fill="#6B5C86">y 8.4 px/mm · z 14 px/mm（厚度放大 1.67×）</text>
    </svg>`;

  $('#sectionCaption').innerHTML = isSide
    ? '侧剖可见翠绿与浅灰嵌件顶面与紫罗兰表面<strong>完全齐平在 z=-0.4</strong>；相邻嵌件之间凹槽底精确落在 z=0（A 原正面），0.4mm 沟槽深而不伤背板。'
    : '过橙标与视窗的剖面：橙色小三角嵌件同样是 <strong>0.4mm 齐平嵌件</strong>；背部元件坑底仍在 z=1.4，坑前连续壁厚保持 <strong>1.40mm</strong> 与 A 完全一致。';
}

// ---------- Three.js 三维场景 ----------
const three = {
  ready: false, renderer: null, scene: null, camera: null, controls: null,
  baseGroup: null, coverGroup: null, shimGroup: null,
  aShimMesh: null, shimAllMesh: null, partMeshes: {},
  caseMat: null, bodyMat: null, trimMat: null, coreMat: null, signalMat: null, aMat: null,
  texture: null, screenLight: null, cameraTween: null, explodeCurrent: 0,
};

function parseBinarySTL(buffer) {
  const dv = new DataView(buffer);
  const count = dv.getUint32(80, true);
  const positions = new Float32Array(count * 9);
  const normals = new Float32Array(count * 9);
  let offset = 84;
  for (let i = 0; i < count; i++) {
    const vo0 = offset + 12, vo1 = offset + 24, vo2 = offset + 36;
    const ax = dv.getFloat32(vo0, true), ay = dv.getFloat32(vo0 + 4, true), az = dv.getFloat32(vo0 + 8, true);
    const bx = dv.getFloat32(vo1, true), by = dv.getFloat32(vo1 + 4, true), bz = dv.getFloat32(vo1 + 8, true);
    const cx = dv.getFloat32(vo2, true), cy = dv.getFloat32(vo2 + 4, true), cz = dv.getFloat32(vo2 + 8, true);
    const ux = bx - ax, uy = by - ay, uz = bz - az;
    const vx = cx - ax, vy = cy - ay, vz = cz - az;
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const len = Math.hypot(nx, ny, nz) || 1;
    nx /= len; ny /= len; nz /= len;
    for (let v = 0; v < 3; v++) {
      const vi = i * 9 + v * 3;
      const vo = offset + 12 + v * 12;
      positions[vi] = dv.getFloat32(vo, true);
      positions[vi + 1] = dv.getFloat32(vo + 4, true);
      positions[vi + 2] = dv.getFloat32(vo + 8, true);
      normals[vi] = nx; normals[vi + 1] = ny; normals[vi + 2] = nz;
    }
    offset += 50;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  geo.computeBoundingSphere();
  return geo;
}

function makeScreenGeometry() {
  const x0 = 7.25, x1 = 32.75, y0 = 14.95, y1 = 29.05, z = 0.4;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    x1, y1, z, x1, y0, z, x0, y0, z, x0, y1, z,
  ], 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1], 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 1, 1], 2));
  geo.setIndex([0, 1, 2, 0, 2, 3]);
  return geo;
}

function makeStudioEnvironment(renderer) {
  const c = document.createElement('canvas');
  c.width = 1024; c.height = 512;
  const ctx = c.getContext('2d');
  const grad = ctx.createLinearGradient(0, 0, 0, 512);
  grad.addColorStop(0, '#EAE4F8');
  grad.addColorStop(0.42, '#6D5A8C');
  grad.addColorStop(0.7, '#2B223B');
  grad.addColorStop(1, '#171222');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1024, 512);
  ctx.fillStyle = '#FAF7FF';
  ctx.fillRect(80, 80, 220, 95);
  ctx.fillRect(560, 60, 300, 110);
  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromEquirectangular(tex).texture;
  tex.dispose();
  pmrem.dispose();
  return env;
}

function applyMaterials() {
  if (!three.ready) return;
  const isA = state.variant === 'a';
  const mode = isA ? 'mono' : state.colorMode;

  const cCase = isA ? '#ECE9E2' : state.colors.case;
  const cBody = isA ? '#26262A' : state.colors.body;

  three.caseMat.color.set(cCase);
  three.caseMat.transparent = state.xray;
  three.caseMat.opacity = state.xray ? 0.2 : 1;
  three.caseMat.depthWrite = !state.xray;
  three.caseMat.needsUpdate = true;

  three.bodyMat.color.set(cBody);
  three.trimMat.color.set(state.colors.trim);
  three.coreMat.color.set(state.colors.core);
  three.signalMat.color.set(state.colors.signal);
  for (const m of [three.bodyMat, three.trimMat, three.coreMat, three.signalMat]) {
    m.metalness = 0.04;
    m.roughness = 0.48;
    m.envMapIntensity = 0.25;
  }

  three.aShimMesh.visible = isA;
  three.shimAllMesh.visible = !isA && mode === 'mono';
  for (const m of Object.values(three.partMeshes)) m.visible = !isA && mode !== 'mono';

  const totalPartTris = ['body', 'trim', 'core', 'signal'].reduce((acc, k) => acc + (MESH_REPORT.meshes[k]?.triangles || 0), 0);
  $('#meshStats').textContent = isA
    ? 'A 对照 · 三件 STL 装配'
    : mode === 'mono'
      ? `一体 STL display_shim.stl · ${(MESH_REPORT.meshes.all?.triangles || 0).toLocaleString()} 面`
      : `四色齐平嵌件网格 · 共 ${totalPartTris.toLocaleString()} 面`;
}

function viewTargetPosition(name) {
  const base = {
    iso: new THREE.Vector3(-56, 118, 52),
    front: new THREE.Vector3(0, 124, 0.02),
    side: new THREE.Vector3(-124, 4, 2),
    back: new THREE.Vector3(0, -124, 0.02),
    top: new THREE.Vector3(0, -5, 130),
  }[name] || new THREE.Vector3(-56, 118, 52);
  const target = new THREE.Vector3(0, name === 'iso' ? 5 : 0, name === 'iso' ? -1 : 0);
  const aspect = three.camera ? three.camera.aspect : 1.4;
  const aspectFactor = Math.max(1, Math.pow(1.28 / Math.max(0.35, aspect), 0.85));
  const explodeFactor = 1 + state.explodeTarget * 0.008;
  base.sub(target).multiplyScalar(aspectFactor * explodeFactor).add(target);
  return { pos: base, target };
}

function setCameraView(name, instant = false) {
  state.view = name;
  $$('[data-view]').forEach((b) => {
    const on = b.dataset.view === name;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  if (!three.camera || !three.controls) return;
  three.camera.up.set(0, 0, 1);
  const { pos, target } = viewTargetPosition(name);
  if (instant || reducedMotion) {
    three.camera.position.copy(pos);
    three.controls.target.copy(target);
    three.controls.update();
    three.cameraTween = null;
  } else {
    three.cameraTween = {
      fromPos: three.camera.position.clone(), toPos: pos,
      fromTarget: three.controls.target.clone(), toTarget: target,
      start: performance.now(), duration: 260,
    };
  }
}

function initThree(geos) {
  const host = $('#canvasHost');
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'default' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.98;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.setClearColor(0x000000, 0);
  renderer.domElement.className = 'webgl-canvas';
  renderer.domElement.setAttribute('aria-label', 'E 纯配色平板三维装配模型画布');
  host.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  scene.environment = makeStudioEnvironment(renderer);
  const camera = new THREE.PerspectiveCamera(30, 4 / 3, 1, 900);
  camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 55;
  controls.maxDistance = 310;
  controls.autoRotateSpeed = 1.35;
  controls.addEventListener('start', () => {
    three.cameraTween = null;
    state.view = 'custom';
    $$('[data-view]').forEach((b) => { b.classList.remove('is-active'); b.setAttribute('aria-pressed', 'false'); });
  });

  scene.add(new THREE.HemisphereLight(0xEFE9FF, 0x2C213B, 0.95));
  const key = new THREE.DirectionalLight(0xFFF6EC, 1.75);
  key.position.set(-78, 92, 82);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = -58; key.shadow.camera.right = 58;
  key.shadow.camera.top = 58; key.shadow.camera.bottom = -58;
  key.shadow.camera.near = 20; key.shadow.camera.far = 280;
  key.shadow.bias = -0.0012;
  key.shadow.normalBias = 0.045;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xDCD2FF, 0.65);
  fill.position.set(95, 40, 35);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0xE3DCFF, 0.85);
  rim.position.set(20, -95, 80);
  scene.add(rim);

  const caseMat = new THREE.MeshStandardMaterial({ color: 0x222226, roughness: 0.62, metalness: 0.02 });
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x9659E3, roughness: 0.48, metalness: 0.04 });
  const trimMat = new THREE.MeshStandardMaterial({ color: 0x18C96B, roughness: 0.46, metalness: 0.04 });
  const coreMat = new THREE.MeshStandardMaterial({ color: 0xD2D5D8, roughness: 0.5, metalness: 0.04 });
  const signalMat = new THREE.MeshStandardMaterial({ color: 0xF59216, roughness: 0.46, metalness: 0.04 });
  const aMat = new THREE.MeshStandardMaterial({ color: 0x26262A, roughness: 0.52 });

  const modelRoot = new THREE.Group();
  modelRoot.position.set(-20, -24, -21);
  scene.add(modelRoot);

  const baseGroup = new THREE.Group();
  const coverGroup = new THREE.Group();
  const shimGroup = new THREE.Group();
  shimGroup.position.set(0, 48, 0);
  shimGroup.rotation.x = Math.PI / 2;

  const baseMesh = new THREE.Mesh(geos.base, caseMat);
  const coverMesh = new THREE.Mesh(geos.cover, caseMat);
  const aShimMesh = new THREE.Mesh(geos.aShim, aMat);
  const shimAllMesh = new THREE.Mesh(geos.shimAll, bodyMat);
  const bodyMesh = new THREE.Mesh(geos.body, bodyMat);
  const trimMesh = new THREE.Mesh(geos.trim, trimMat);
  const coreMesh = new THREE.Mesh(geos.core, coreMat);
  const signalMesh = new THREE.Mesh(geos.signal, signalMat);

  const allMeshes = [baseMesh, coverMesh, aShimMesh, shimAllMesh, bodyMesh, trimMesh, coreMesh, signalMesh];
  for (const m of allMeshes) { m.castShadow = true; m.receiveShadow = true; }

  baseGroup.add(baseMesh);
  coverGroup.add(coverMesh);

  const texture = new THREE.CanvasTexture(screenTexCanvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const screenMesh = new THREE.Mesh(makeScreenGeometry(), new THREE.MeshBasicMaterial({ map: texture, toneMapped: false }));

  const screenLight = new THREE.PointLight(0x18C96B, 1.0, 40, 2);
  screenLight.position.set(20, 22, -6.2);

  shimGroup.add(aShimMesh, shimAllMesh, bodyMesh, trimMesh, coreMesh, signalMesh, screenMesh, screenLight);
  modelRoot.add(baseGroup, coverGroup, shimGroup);

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ color: 0x12091E, opacity: 0.34 }));
  ground.position.z = -21.3;
  ground.receiveShadow = true;
  scene.add(ground);

  const grid = new THREE.GridHelper(160, 20, 0x7E63A8, 0x3D3054);
  grid.rotation.x = Math.PI / 2;
  grid.position.z = -21.35;
  grid.material.transparent = true;
  grid.material.opacity = 0.28;
  scene.add(grid);

  Object.assign(three, {
    ready: true, renderer, scene, camera, controls, baseGroup, coverGroup, shimGroup,
    aShimMesh, shimAllMesh, partMeshes: { body: bodyMesh, trim: trimMesh, core: coreMesh, signal: signalMesh },
    caseMat, bodyMat, trimMat, coreMat, signalMat, aMat, texture, screenLight,
  });

  let lastAspect = 0;
  const resize = () => {
    const w = Math.max(1, host.clientWidth);
    const h = Math.max(1, host.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (lastAspect > 0 && Math.abs(w / h - lastAspect) > 0.16 && ['iso', 'front', 'side', 'back', 'top'].includes(state.view)) {
      setCameraView(state.view, true);
    }
    lastAspect = w / h;
  };
  new ResizeObserver(resize).observe(host);
  resize();
  setCameraView('iso', true);
  applyMaterials();

  let inView = true;
  new IntersectionObserver(([entry]) => { inView = entry.isIntersecting; }, { threshold: 0.02 }).observe(host);

  function animate(now) {
    requestAnimationFrame(animate);
    if (!inView || document.hidden) return;

    if (three.cameraTween) {
      const t = three.cameraTween;
      const p = Math.min(1, (now - t.start) / t.duration);
      const e = 1 - Math.pow(1 - p, 3);
      camera.position.lerpVectors(t.fromPos, t.toPos, e);
      controls.target.lerpVectors(t.fromTarget, t.toTarget, e);
      if (p >= 1) three.cameraTween = null;
    }

    const k = reducedMotion ? 1 : 0.14;
    three.explodeCurrent += (state.explodeTarget - three.explodeCurrent) * k;
    coverGroup.position.z = three.explodeCurrent * 0.9;
    shimGroup.position.y = 48 + three.explodeCurrent;

    controls.autoRotate = state.autoRotate && !three.cameraTween && !reducedMotion;
    controls.update();
    $('#stageDims').classList.toggle('is-hidden', !state.dims || ['side', 'back', 'top'].includes(state.view));
    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);
  $('#stageLoading').hidden = true;
}

// ---------- UI 同步 ----------
function syncVariantUI() {
  const isA = state.variant === 'a';
  $$('.mode-tab').forEach((b) => {
    const on = b.dataset.variant === state.variant;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $('#stageKicker').textContent = isA ? 'A · BASELINE CONTROL' : 'E · COLOR BLOCK PANEL';
  $('#stageTitle').textContent = isA ? 'A 原版基准（平板 + 原厂数据屏）' : 'E · 紫绿撞色纯配色平板';
  $('#envelopeText').textContent = isA ? 'A 基准包络 40 × 48 × 42 mm' : '含 0.4mm 色层包络 40 × 48.4 × 42 mm（外廓同 A 40×42）';
  $('#dimReliefChip').textContent = isA ? '正面浮雕 0 mm' : '齐平色层 0.4 mm';
  $('.stage-corner-note').textContent = isA ? 'A 底座 + A 上盖 + A 原版前面板' : 'A 底座 + A 上盖 + E 四色齐平前面板';
  $('#fallbackImage').src = isA ? './assets/fallback-a.png' : './assets/fallback-e01.png';

  for (const part of ['Case', 'Body', 'Trim', 'Core', 'Signal']) $(`#color${part}`).disabled = isA;
  $$('[data-color-mode]').forEach((b) => { b.disabled = isA; });
  $$('.scheme-btn').forEach((b) => { b.disabled = isA; });

  $('#schemeHint').textContent = isA ? 'A 原版对照' : (state.colorMode === 'ams' ? 'AMS 四色预览' : '单色一体预览');
  $('#schemeNote').textContent = isA
    ? 'A 对照组固定为云朵白壳 + 哑光黑平板 + 原厂蓝白 fnOS 界面；切回 E 可继续比较颜色风格。'
    : state.colorMode === 'mono'
      ? '单色一体预览：直接渲染一体 STL（display_shim.stl）全部为主面紫，0.4mm 细沟槽框出绿块、灰条与橙标位置，可打印后顺沟槽补色。'
      : (state.scheme === 'custom' ? '自定义颜色已应用到外壳、主面紫、翠绿块、侧条灰与点缀橙；屏幕保持紫绿参考配色确保可读性。' : SCHEMES[state.scheme].note);

  for (const [part, id] of [['case', 'Case'], ['body', 'Body'], ['trim', 'Trim'], ['core', 'Core'], ['signal', 'Signal']]) {
    const hex = isA ? { case: '#ECE9E2', body: '#26262A', trim: '#26262A', core: '#26262A', signal: '#26262A' }[part] : state.colors[part];
    $(`#color${id}`).value = hex;
    $(`#hex${id}`).textContent = hex.toUpperCase();
  }

  $$('[data-color-mode]').forEach((b) => {
    const on = b.dataset.colorMode === state.colorMode;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $$('.scheme-btn').forEach((b) => {
    const on = b.dataset.scheme === state.scheme;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });

  applyMaterials();
  renderScreen(true);
  updateBlueprintScreenOnly();
  renderHeroMini();
}

function setVariant(v) {
  state.variant = v;
  syncVariantUI();
  renderBlueprint();
  renderSection();
}

function applyScheme(key) {
  const s = SCHEMES[key];
  if (!s) return;
  state.scheme = key;
  state.colors = { ...pickColors(s) };
  if (state.variant === 'a') state.variant = 'eva';
  syncVariantUI();
  renderBlueprint();
  renderSection();
}

function setColorMode(mode) {
  if (!['ams', 'mono'].includes(mode)) return;
  state.colorMode = mode;
  if (state.variant === 'a') state.variant = 'eva';
  syncVariantUI();
}

function setExplode(mm) {
  state.explodeTarget = Math.max(0, Math.min(30, Number(mm) || 0));
  $('#explodeRange').value = String(Math.round(state.explodeTarget));
  $('#explodeVal').textContent = `${Math.round(state.explodeTarget)} mm`;
  $('#explodeBtn').setAttribute('aria-pressed', String(state.explodeTarget > 0));
  $('#explodeBtn').textContent = state.explodeTarget > 0 ? '合拢装配' : '一键分解';
  if (three.ready && ['iso', 'front', 'side', 'back'].includes(state.view)) setCameraView(state.view, true);
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function downloadBlueprintSvg() {
  const svg = $('#blueprintSvg');
  if (!svg) return;
  const clone = svg.cloneNode(true);
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', '1240');
  clone.setAttribute('height', '1180');
  const src = `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(clone)}`;
  downloadBlob(new Blob([src], { type: 'image/svg+xml;charset=utf-8' }), state.variant === 'a' ? 'FNFO_A_front_blueprint.svg' : 'FNFO_E_colorblock_front_blueprint.svg');
  showToast('已导出当前正视工程图 SVG');
}

function downloadScreenPng() {
  const out = document.createElement('canvas');
  out.width = 640; out.height = 320;
  const ctx = out.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(tmp160, 0, 0, 640, 320);
  out.toBlob((blob) => {
    if (!blob) { showToast('PNG 导出失败，请重试'); return; }
    downloadBlob(blob, state.variant === 'a' ? 'A_stock_dash_160x80_x4.png' : 'E_color_sync_data_160x80_x4.png');
    showToast('已下载 160×80 像素画面的 4 倍最近邻 PNG（640×320）');
  }, 'image/png');
}

function renderVerifyReport() {
  const total = MESH_REPORT.checks.length;
  const passed = MESH_REPORT.checks.filter((c) => c.pass).length;
  $('#heroVerifyBadge').textContent = `${passed}/${total} 几何校验通过`;
  const badge = $('#bigPassBadge');
  badge.textContent = `${passed} / ${total}`;
  badge.classList.toggle('has-fail', passed !== total);
  $('#kpiVolDelta').textContent = `${MESH_REPORT.volumeDeltaPct.toFixed(5)}%`;
  $('#kpiWall').textContent = `${MESH_REPORT.pocketMinWallMm.toFixed(2)} mm`;
  $('#kpiTrim').textContent = String(MESH_REPORT.trimUnsupportedFaces);
  $('#volDeltaText').textContent = `${MESH_REPORT.volumeDeltaPct.toFixed(5)}%`;

  $('#checkList').innerHTML = MESH_REPORT.checks.map((c) => `
    <li><span class="tag ${c.pass ? '' : 'fail'}">${c.pass ? 'PASS' : 'FAIL'}</span><div><strong>${c.name}</strong><small>${c.detail}</small></div></li>
  `).join('');

  const names = {
    all: 'display_shim.stl（一体件）',
    body: 'body.stl（背板+紫罗兰主面）',
    trim: 'trim.stl（翠绿角块×4）',
    core: 'core.stl（浅灰侧条×2）',
    signal: 'signal.stl（暖橙三角×2）',
  };
  $('#meshTableBody').innerHTML = Object.entries(MESH_REPORT.meshes).map(([k, m]) =>
    `<tr><td>${names[k] || k}</td><td>${m.triangles.toLocaleString()}</td><td>${(m.volumeMm3 / 1000).toFixed(3)}</td></tr>`
  ).join('');

  const volCm3 = MESH_REPORT.meshes.all.volumeMm3 / 1000;
  $('#materialEstimate').textContent = `一体前面板净体积 ${volCm3.toFixed(2)} cm³ ≈ ${(volCm3 * 1.24).toFixed(1)} g PLA（不含底座/上盖）`;
  for (const [key, id] of [['body', 'volBody'], ['trim', 'volTrim'], ['core', 'volCore'], ['signal', 'volSignal']]) {
    const m = MESH_REPORT.meshes[key];
    $(`#${id}`).textContent = `${(m.volumeMm3 / 1000).toFixed(3)} cm³ · ${m.triangles} 面`;
  }
}

function bindEvents() {
  $$('.mode-tab').forEach((b) => b.addEventListener('click', () => setVariant(b.dataset.variant)));
  $$('[data-view]').forEach((b) => b.addEventListener('click', () => setCameraView(b.dataset.view)));
  $('#resetViewBtn').addEventListener('click', () => {
    state.xray = false; $('#xrayToggle').checked = false;
    state.autoRotate = false; $('#autoRotateToggle').checked = false;
    setExplode(0);
    applyMaterials();
    setCameraView('iso');
  });
  $('#autoRotateToggle').addEventListener('change', (e) => { state.autoRotate = e.target.checked; });
  $('#dimsToggle').addEventListener('change', (e) => { state.dims = e.target.checked; });
  $('#xrayToggle').addEventListener('change', (e) => { state.xray = e.target.checked; applyMaterials(); });
  $('#explodeRange').addEventListener('input', (e) => setExplode(Number(e.target.value)));
  $('#explodeBtn').addEventListener('click', () => setExplode(state.explodeTarget > 0 ? 0 : 26));

  $('#canvasHost').addEventListener('keydown', (e) => {
    if (!three.ready) return;
    const key = e.key;
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '=', '-', '_'].includes(key)) return;
    e.preventDefault();
    three.cameraTween = null;
    const target = three.controls.target;
    const off = three.camera.position.clone().sub(target);
    if (key === 'ArrowLeft') off.applyAxisAngle(new THREE.Vector3(0, 0, 1), 0.14);
    else if (key === 'ArrowRight') off.applyAxisAngle(new THREE.Vector3(0, 0, 1), -0.14);
    else if (key === 'ArrowUp' || key === 'ArrowDown') {
      const right = new THREE.Vector3().crossVectors(off, three.camera.up).normalize();
      off.applyAxisAngle(right, key === 'ArrowUp' ? 0.1 : -0.1);
    } else if (key === '+' || key === '=') off.multiplyScalar(0.9);
    else if (key === '-' || key === '_') off.multiplyScalar(1.1);
    const dist = off.length();
    if (dist < three.controls.minDistance || dist > three.controls.maxDistance) off.setLength(Math.max(three.controls.minDistance, Math.min(three.controls.maxDistance, dist)));
    three.camera.position.copy(target).add(off);
    three.controls.update();
  });

  $$('[data-color-mode]').forEach((b) => b.addEventListener('click', () => setColorMode(b.dataset.colorMode)));
  $$('.scheme-btn').forEach((b) => b.addEventListener('click', () => applyScheme(b.dataset.scheme)));

  for (const [part, id] of [['case', 'Case'], ['body', 'Body'], ['trim', 'Trim'], ['core', 'Core'], ['signal', 'Signal']]) {
    $(`#color${id}`).addEventListener('input', (e) => {
      state.colors[part] = e.target.value.toUpperCase();
      state.scheme = 'custom';
      if (state.variant === 'a') state.variant = 'eva';
      if (state.colorMode !== 'ams') state.colorMode = 'ams';
      syncVariantUI();
      renderBlueprint();
      renderSection();
    });
  }

  $('#simLiveToggle').addEventListener('change', (e) => {
    state.simLive = e.target.checked;
    showToast(state.simLive ? '模拟负载波动已开启（CPU / 内存每 1.6s 小幅刷新）' : '模拟负载波动已暂停，屏幕数值保持当前状态');
  });
  $('#downloadScreenPng').addEventListener('click', downloadScreenPng);

  const syncBlueButtons = () => {
    for (const [id, on] of [['blueDimsBtn', state.blueDims], ['blueZonesBtn', state.blueZones], ['blueWireBtn', state.blueWire]]) {
      $(`#${id}`).classList.toggle('is-on', on);
      $(`#${id}`).setAttribute('aria-pressed', String(on));
    }
  };
  $('#blueDimsBtn').addEventListener('click', () => { state.blueDims = !state.blueDims; renderBlueprint(); syncBlueButtons(); });
  $('#blueZonesBtn').addEventListener('click', () => { state.blueZones = !state.blueZones; renderBlueprint(); syncBlueButtons(); });
  $('#blueWireBtn').addEventListener('click', () => { state.blueWire = !state.blueWire; renderBlueprint(); syncBlueButtons(); });
  $('#downloadBlueprintBtn').addEventListener('click', downloadBlueprintSvg);

  $('#featureButtons').addEventListener('click', (e) => {
    const b = e.target.closest('[data-feature]');
    if (b) selectFeature(b.dataset.feature);
  });
  $('#blueprintMount').addEventListener('click', (e) => {
    const g = e.target.closest('[data-feature]');
    if (g) selectFeature(g.dataset.feature);
  });
  $('#blueprintMount').addEventListener('keydown', (e) => {
    const g = e.target.closest('[data-feature]');
    if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); selectFeature(g.dataset.feature); }
  });

  $$('[data-print-tab]').forEach((b) => b.addEventListener('click', () => {
    state.printTab = b.dataset.printTab;
    $$('[data-print-tab]').forEach((x) => {
      const on = x.dataset.printTab === state.printTab;
      x.classList.toggle('is-active', on);
      x.setAttribute('aria-pressed', String(on));
    });
    $('#monoPrintPanel').hidden = state.printTab !== 'mono';
    $('#amsPrintPanel').hidden = state.printTab !== 'ams';
  }));
  $('#previewPrintModeBtn').addEventListener('click', () => {
    setColorMode(state.printTab === 'ams' ? 'ams' : 'mono');
    $('#workbench').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
    showToast(`已在 3D 中应用「${state.printTab === 'ams' ? 'AMS 四色齐平嵌件' : '单色一体沟槽成形'}」预览`);
  });

  $$('[data-section]').forEach((b) => b.addEventListener('click', () => { state.section = b.dataset.section; renderSection(); }));
}

function bootUI() {
  renderVerifyReport();
  renderBlueprint();
  renderSection();
  bindEvents();
  renderScreen(true);
  renderHeroMini();
  syncVariantUI();

  setInterval(() => {
    if (!state.simLive || document.hidden) return;
    const drift = (v, step, lo, hi) => Math.min(hi, Math.max(lo, Math.round(v + (Math.random() - 0.5) * step)));
    sim.cpu = drift(sim.cpu, 10, 5, 78);
    sim.mem = drift(sim.mem, 4, 24, 66);
    if (renderScreen(false)) {
      updateBlueprintScreenOnly();
      renderHeroMini();
    }
  }, 1600);
  setInterval(() => {
    if (document.hidden) return;
    if (renderScreen(false)) {
      updateBlueprintScreenOnly();
      renderHeroMini();
    }
  }, 5000);

  const files = {
    base: './stl/esp32c3_base.stl',
    cover: './stl/esp32c3_cover.stl',
    aShim: './stl/a_display_shim.stl',
    shimAll: './stl/display_shim.stl',
    body: './stl/parts/body.stl',
    trim: './stl/parts/trim.stl',
    core: './stl/parts/core.stl',
    signal: './stl/parts/signal.stl',
  };

  const ready = (async () => {
    try {
      const entries = await Promise.all(Object.entries(files).map(async ([k, url]) => {
        const res = await fetch(url);
        if (!res.ok) throw new Error(`${url} HTTP ${res.status}`);
        return [k, parseBinarySTL(await res.arrayBuffer())];
      }));
      initThree(Object.fromEntries(entries));
      syncVariantUI();
      renderBlueprint();
      renderSection();
      return { ok: true };
    } catch (err) {
      console.warn('三维初始化失败，切换静态后备图：', err);
      $('#stageLoading').hidden = true;
      $('#stageFallback').hidden = false;
      $('#fallbackImage').src = state.variant === 'a' ? './assets/fallback-a.png' : './assets/fallback-e01.png';
      return { ok: false, error: String(err) };
    }
  })();

  window.__evaPreview = {
    ready, state, sim, MESH_REPORT,
    setVariant, setColorMode, applyScheme,
    setCameraView: (v, instant = true) => setCameraView(v, instant),
    setExplode,
    renderScreen: () => renderScreen(true),
    screenAudit: () => lastAudit ? { overlaps: lastAudit.overlaps, missingChars: lastAudit.missingChars, textCount: lastAudit.textBoxes.length } : null,
    rendererInfo: () => three.renderer ? { triangles: three.renderer.info.render.triangles, calls: three.renderer.info.render.calls } : null,
    debugScene: () => {
      if (!three.ready) return null;
      const box = (o) => { const b = new THREE.Box3().setFromObject(o); return { min: b.min.toArray(), max: b.max.toArray() }; };
      return {
        camPos: three.camera.position.toArray(),
        target: three.controls.target.toArray(),
        shimBox: box(three.shimGroup),
        visibleParts: {
          aShim: three.aShimMesh.visible, shimAll: three.shimAllMesh.visible,
          body: three.partMeshes.body.visible, trim: three.partMeshes.trim.visible, core: three.partMeshes.core.visible, signal: three.partMeshes.signal.visible,
        },
        matHex: {
          case: '#' + three.caseMat.color.getHexString().toUpperCase(),
          body: '#' + three.bodyMat.color.getHexString().toUpperCase(),
          trim: '#' + three.trimMat.color.getHexString().toUpperCase(),
          core: '#' + three.coreMat.color.getHexString().toUpperCase(),
          signal: '#' + three.signalMat.color.getHexString().toUpperCase(),
        },
      };
    },
  };
}

bootUI();
