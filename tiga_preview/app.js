import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { BLUEPRINT_DATA } from './blueprint-data.js';
import { MESH_REPORT } from './mesh-report.js';
import { renderStockScreen, rgb565ToRgb888, renderTigaPixels, drawPixelsToCanvas, TIGA_DEFAULTS, TIGA_SLOT_LABELS } from './screen-engine.js';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const SCHEMES = {
  multi: {
    case: '#738196', body: '#DCE3EC', red: '#C92330', purple: '#563A96', accent: '#25BFF2',
    title: '红紫银 · 复合型色彩印象', code: 'MULTI PALETTE',
    note: '顶部恢复纯银留白，下方一道赤红与一道蓝紫平行折线加一颗小蓝点，干净克制。',
  },
  power: {
    case: '#6F7B8C', body: '#E2E6EC', red: '#D12A32', purple: '#D12A32', accent: '#D12A32',
    title: '赤红银 · 强力型色彩印象', code: 'POWER PALETTE',
    note: '图形完全不变，把紫折线和蓝点在预览中统一换为赤红；切片时把 purple、accent 两个分件也指派给红色耗材即可。',
  },
  sky: {
    case: '#77869B', body: '#E0E7F0', red: '#4B43C8', purple: '#4B43C8', accent: '#2EC7F2',
    title: '蓝紫银 · 空中型色彩印象', code: 'SKY PALETTE',
    note: '图形不变，两条折线统一为蓝紫耗材，蓝点换成清亮浅蓝；切片时 red、purple 指派同一卷蓝紫料即可。',
  },
  whiteShell: {
    case: '#ECE9E2', body: '#E4E7EC', red: '#C92330', purple: '#563A96', accent: '#25BFF2',
    title: '沿用 A 云朵白壳 · 只换前面板', code: 'A WHITE SHELL',
    note: '直接沿用 A 原版云朵白底座和上盖，甚至不用重打外壳——只打印这块低浮雕前面板做配色点缀。',
  },
};

// 界面 8（uiType="tiga"）三形态屏幕配色预设：只覆盖非默认 colors 键、不改几何，对应外壳换耗材不换模型。
// 与外壳 multi / power / sky 配色思路一一对应（key 均属于 TIGA_DEFAULTS 六槽）。
const SCREEN_PRESETS = {
  multi: {
    name: '复合型印象',
    colors: {},
    note: '默认参考配色：赤红 CPU 直条 + 蓝紫 MEM 直条，对应外壳「复合型」的赤红与蓝紫主色（无需任何 colors 覆盖键）。',
  },
  power: {
    name: '强力型印象',
    colors: { purple: '#E5323E' },
    note: '只覆盖 purple 为赤红（red 默认已是赤红），CPU 与 MEM 两条平直光条及标签统一红色；对应外壳把 red、purple 指派同一红色耗材。',
  },
  sky: {
    name: '空中型印象',
    colors: { red: '#6C4FF8', purple: '#6C4FF8' },
    note: '把 red、purple 统一覆盖为蓝紫，两条平直光条与标签同为蓝紫；对应外壳把 red、purple 指派同一蓝紫耗材。',
  },
};

const LAB_DEMO_STATE = {
  ip: '192.168.1.6', name: 'fnos', cpu: 23, mem: 41, cputemp: 45,
  rx: Math.round(3.2 * 1024 * 1024), tx: 480 * 1024, clock: '22:36',
};

const state = {
  variant: 'tiga',
  scheme: 'multi',
  displayMode: 'parts',
  colors: { case: SCHEMES.multi.case, body: SCHEMES.multi.body, red: SCHEMES.multi.red, purple: SCHEMES.multi.purple, accent: SCHEMES.multi.accent },
  screen: 'theme',
  screenPreset: 'multi',
  screenColors: {},
  view: 'iso',
  autoRotate: false,
  dims: true,
  xray: false,
  explodeTarget: 0,
  feature: 'plate',
  showDims: true,
  showZones: true,
  wire: false,
  printRoute: 'ams',
};

const sim = {
  cpu: 23, mem: 41, ip: '192.168.1.6', clock: '14:27',
  name: 'fnos', cputemp: 45, rx: Math.round(3.2 * 1024 * 1024), tx: 480 * 1024,
};
const clockNow = () => { const d = new Date(); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
sim.clock = clockNow();

let toastTimer = 0;
function toast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.classList.add('is-visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-visible'), 2600);
}

// ---------- 3D 贴图与工程图屏幕渲染（F-01 默认主题界面 8 tiga，A 对照固定 A 原版示意） ----------
const tmp160 = document.createElement('canvas');
tmp160.width = 160; tmp160.height = 80;
const stockTexCanvas = document.createElement('canvas');
stockTexCanvas.width = 640; stockTexCanvas.height = 354;
const stockTexCtx = stockTexCanvas.getContext('2d');
let stockDataUrl = '';
let lastStockRender = null;
let lastThemeRender = null;

function isThemeScreenActive() {
  return state.variant !== 'a' && state.screen === 'theme';
}

function renderStockDisplay(force = false) {
  const themeActive = isThemeScreenActive();
  const r = themeActive
    ? renderTigaPixels({ colors: state.screenColors, state: sim })
    : renderStockScreen(sim);
  const sig = themeActive
    ? `theme|${sim.cpu}|${sim.mem}|${sim.cputemp}|${sim.ip}|${sim.clock}|${sim.rx}|${sim.tx}|${sim.name}|${JSON.stringify(state.screenColors)}`
    : `stock|${sim.cpu}|${sim.mem}|${sim.ip}|${sim.clock}`;
  if (!force && sig === renderStockDisplay.lastSig) return false;
  renderStockDisplay.lastSig = sig;
  lastStockRender = r;
  if (themeActive) lastThemeRender = r;
  const ctx = tmp160.getContext('2d');
  const img = ctx.createImageData(160, 80);
  for (let i = 0; i < r.pixels.length; i++) {
    const [rr, gg, bb] = rgb565ToRgb888(r.pixels[i]);
    const o = i * 4;
    img.data[o] = rr; img.data[o + 1] = gg; img.data[o + 2] = bb; img.data[o + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  // 160×80 整数 4 倍最近邻放大为 640×320，上下各留 17px 主题底色遮边成 A 视窗比例（不拉伸像素）
  stockTexCtx.fillStyle = themeActive ? r.hex.bg : '#0D0D10';
  stockTexCtx.fillRect(0, 0, 640, 354);
  stockTexCtx.imageSmoothingEnabled = false;
  stockTexCtx.drawImage(tmp160, 0, 17, 640, 320);
  stockDataUrl = stockTexCanvas.toDataURL('image/png');
  if (three.texture) three.texture.needsUpdate = true;
  return true;
}

function stockScreenChecksum() {
  const p = lastStockRender ? lastStockRender.pixels : renderStockScreen(sim).pixels;
  let h = 2166136261 >>> 0;
  for (let i = 0; i < p.length; i++) { h ^= p[i]; h = Math.imul(h, 16777619) >>> 0; }
  return h >>> 0;
}

function blueprintColors() {
  if (state.wire) return { body: 'none', red: 'none', purple: 'none', accent: 'none', stroke: '#1E3552', paper: '#F4F7FB' };
  const isA = state.variant === 'a';
  const body = isA ? '#26262A' : state.colors.body;
  const colored = !isA && state.displayMode === 'parts';
  return {
    body,
    red: colored ? state.colors.red : body,
    purple: colored ? state.colors.purple : body,
    accent: colored ? state.colors.accent : body,
    stroke: '#253850',
    paper: '#F4F7FB',
  };
}

function renderHeroMini() {
  const b = BLUEPRINT_DATA.front, c = blueprintColors(), isA = state.variant === 'a';
  $('#heroMiniFront').innerHTML = `
    <svg viewBox="0 0 230 176" role="img" aria-label="当前前面板缩略正视图">
      <rect x="45" y="14" width="140" height="147" rx="14" fill="${isA ? '#26262A' : c.body}" stroke="rgba(220,232,246,.3)" stroke-width="1.5"/>
      ${!isA ? `<g transform="matrix(-3.5,0,0,-3.5,185,161)">
        <path d="${b.body}" fill="${c.body}" fill-rule="evenodd"/>
        <path d="${b.red}" fill="${c.red}" fill-rule="evenodd"/>
        <path d="${b.purple}" fill="${c.purple}" fill-rule="evenodd"/>
        <path d="${b.accent}" fill="${c.accent}" fill-rule="evenodd"/>
      </g>` : ''}
      <rect x="${45 + (40 - 32.75) * 3.5}" y="${14 + (42 - 29.05) * 3.5}" width="${25.5 * 3.5}" height="${14.1 * 3.5}" fill="#0D0D10"/>
      ${stockDataUrl ? `<image href="${stockDataUrl}" x="${45 + (40 - 32.75) * 3.5}" y="${14 + (42 - 29.05) * 3.5}" width="${25.5 * 3.5}" height="${14.1 * 3.5}" preserveAspectRatio="none"/>` : ''}
      <text x="115" y="173" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="#AFC0D6">${isA ? 'A BASELINE' : 'F-01 · 0.6mm RELIEF'}</text>
    </svg>`;
}

// ---------- 简洁正视构成图 ----------
const FEATURES = [
  { key: 'plate', label: '切角银托台（0.6mm 低浮雕）' },
  { key: 'redLine', label: '赤红主折线（一道斜切带）' },
  { key: 'purpleLine', label: '蓝紫副折线（平行留白）' },
  { key: 'accentDot', label: '一颗蓝点（⌀2.1mm）' },
  { key: 'space', label: '顶部留白与零正面刻字' },
];

function featureInfo(key) {
  if (state.variant === 'a') {
    return {
      tag: 'A 原版对照', title: 'A 就是一块干净的圆角平板',
      desc: 'A 正面为 40×42 R4 平板，厚 3.2mm、倒角 0.6mm，没有正面浮雕。F-01 保留它的全部接口，只把正面视觉浓缩成两道折线和一颗点。',
      specs: [['核心外廓', '40.0 × 42.0 mm'], ['背板厚 / 倒角', '3.2 mm / 0.6 mm'], ['视窗', '25.5 × 14.1 mm 贯通']],
    };
  }
  const map = {
    plate: {
      tag: '轻 · 不堆叠甲块', title: '一整块简洁切角银托台',
      desc: '不再在顶部捏头冠、不再沿屏幕两侧竖红色“面纹”，只用一块 C1.8 切角的低矮银台把视窗和下方色带收成一个整体。正面所有彩色块都与这块银台顶面齐平。',
      specs: [['托台外廓', '31.0 × 27.5 mm · 切角 1.8 mm'], ['托台高度', '0.60 mm（局部顶面 z=-0.6）'], ['新增减薄背板', '0.00 mm（沟槽止于 z=0）']],
    },
    redLine: {
      tag: '主色记忆点', title: '赤红主折线：只画一笔',
      desc: '一条宽 1.36mm 的斜切折线，借鉴迪迦红 V 领的利落方向感，但不做双边描线、不做胸甲分块，也不往上延伸成“领口”。',
      specs: [['折线带宽', '1.36 mm（圆头半径 0.68 mm）'], ['中心折点', '局部 (20, 8.25)'], ['嵌件厚度', '0.60 mm（直接贴在完整背板上）']],
    },
    purpleLine: {
      tag: '副色节奏', title: '蓝紫副折线：平行与留白',
      desc: '第二道蓝紫折线与红线保持近似平行，两线之间留一条约 0.55mm 宽的干净银道。紫线只比红线略细一点，形成主次，而不是画复杂花纹。',
      specs: [['折线带宽', '1.16 mm（圆头半径 0.58 mm）'], ['中心折点', '局部 (20, 5.45)'], ['与红折线间银道', '约 0.55 mm 净宽']],
    },
    accentDot: {
      tag: '计时器的一点蓝', title: '一颗小蓝点，不配金环',
      desc: '迪迦计时器的蓝用一颗 ⌀2.1mm 的圆点暗示即可，去掉椭圆计时器外圈、金色包边和内部刻线，让它成为画面里唯一的圆形焦点。',
      specs: [['直径实测', '2.100 mm（STL 实测）'], ['圆心位置', '局部 (20, 11.65)'], ['周边分色沟槽', '宽 0.4 × 深 0.6 mm（止 z=0）']],
    },
    space: {
      tag: '克制感来源', title: '把顶部留给干净银色',
      desc: '视窗上方银面完全留白：去掉额头水晶包后不再加任何立体点缀，也没有眉眼口缝或正面字样。四角螺丝位周围 R2.5mm 禁布区同样保持平整。',
      specs: [['正面新增刻字 / 新增孔', '0 处 / 0 个'], ['沉孔禁布半径', '2.50 mm（留 0.75mm 平环）'], ['A 原版视窗与背结构', '100% 保留']],
    },
  };
  return map[key] || map.plate;
}

function renderFeatureList() {
  const list = state.variant === 'a' ? FEATURES.filter((f) => f.key === 'space') : FEATURES;
  if (!list.some((f) => f.key === state.feature)) state.feature = list[0].key;
  $('#featureButtons').innerHTML = list.map((f, i) => `<button type="button" data-feature="${f.key}" class="${state.feature === f.key ? 'is-active' : ''}" aria-pressed="${state.feature === f.key}"><span>${String(i + 1).padStart(2, '0')}</span>${state.variant === 'a' ? 'A 原版平板与视窗' : f.label}</button>`).join('');
  const d = featureInfo(state.feature);
  $('#featureTag').textContent = d.tag;
  $('#featureTitle').textContent = d.title;
  $('#featureDesc').textContent = d.desc;
  $('#featureSpecs').innerHTML = d.specs.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  $$('#drawingSvg .bp-hit').forEach((g) => g.classList.toggle('is-selected', g.dataset.feature === state.feature));
}

function renderDrawing() {
  const c = blueprintColors(), b = BLUEPRINT_DATA.front, isA = state.variant === 'a';
  const sx = (x) => 540 - 11 * x, sy = (y) => 518 - 11 * y;
  const line = (x1, y1, x2, y2) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#2B5D92" stroke-width="1.3" marker-start="url(#arr)" marker-end="url(#arr)"/>`;
  const pathLocal = (d, fill, sw = 1.2) => `<path d="${d}" transform="matrix(-11,0,0,-11,540,518)" fill="${fill}" stroke="${c.stroke}" stroke-width="${sw}" fill-rule="evenodd" vector-effect="non-scaling-stroke"/>`;
  const hit = (key, label, inner) => `<g class="bp-hit" data-feature="${key}" tabindex="0" role="button" aria-label="${label}" transform="matrix(-11,0,0,-11,540,518)">${inner}</g>`;

  let art = '';
  if (isA || state.wire) {
    art = `<rect x="100" y="56" width="440" height="462" rx="44" fill="${isA ? '#26262A' : c.paper}" stroke="#1E3552" stroke-width="2"/>`;
    if (!isA) {
      art += pathLocal(b.body, 'none') + pathLocal(b.red, 'none') + pathLocal(b.purple, 'none') + pathLocal(b.accent, 'none');
    }
  } else {
    art = `
      <rect x="100" y="56" width="440" height="462" rx="44" fill="${c.body}" stroke="#253850" stroke-width="2"/>
      ${pathLocal(b.body, c.body)}${pathLocal(b.red, c.red)}${pathLocal(b.purple, c.purple)}${pathLocal(b.accent, c.accent)}`;
  }

  const dims = state.showDims ? `
    <g font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#244B78">
      <line x1="100" y1="518" x2="100" y2="568" stroke="#526A86"/><line x1="540" y1="518" x2="540" y2="568" stroke="#526A86"/>
      ${line(100, 556, 540, 556)}
      <rect x="260" y="545" width="120" height="22" rx="3" fill="${c.paper}"/><text x="320" y="560" text-anchor="middle">40.0 mm</text>
      <line x1="540" y1="56" x2="584" y2="56" stroke="#526A86"/><line x1="540" y1="518" x2="584" y2="518" stroke="#526A86"/>
      ${line(574, 56, 574, 518)}
      <g transform="translate(590,287) rotate(-90)"><rect x="-44" y="-11" width="88" height="22" rx="3" fill="${c.paper}"/><text x="0" y="4" text-anchor="middle">42.0 mm</text></g>
      <text x="320" y="47" text-anchor="middle" font-size="10.5">正面浮雕仅 0.60 mm · 顶部纯银留白</text>
    </g>` : '';

  const zones = state.showZones ? `
    <g pointer-events="none">
      ${[[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${1.75 * 11}" fill="none" stroke="#475569" stroke-width="1.2"/><circle cx="${sx(x)}" cy="${sy(y)}" r="${2.5 * 11}" fill="none" stroke="#C88A17" stroke-dasharray="4 3"/>`).join('')}
      <rect x="${sx(31.45)}" y="${sy(34.2)}" width="${18.9 * 11}" height="${5 * 11}" fill="url(#hatch)" stroke="#C88A17" stroke-dasharray="5 3"/>
      ${[[9.25, 12.5], [34.45, 12.4], [9.65, 31.7], [34.65, 31.5]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${0.9 * 11}" fill="none" stroke="#0284C7" stroke-dasharray="2 2"/>`).join('')}
    </g>` : '';

  const hits = isA
    ? hit('space', 'A 平板说明', '<rect x="0" y="0" width="40" height="42" rx="4" class="hl"/>')
    : [
        hit('plate', '银托台说明', `<path d="M4.5,4 L35.5,4 L35.5,31.5 L4.5,31.5 Z M7.25,14.95 L32.75,14.95 L32.75,29.05 L7.25,29.05 Z" fill-rule="evenodd" class="hl"/>`),
        hit('redLine', '红折线说明', '<polygon points="6.2,13.3 20,7.5 33.8,13.3 33.8,14.4 20,8.8 6.2,14.4" class="hl"/>'),
        hit('purpleLine', '紫折线说明', '<polygon points="5.2,10.7 20,4.8 34.8,10.7 34.8,11.8 20,6.0 5.2,11.8" class="hl"/>'),
        hit('accentDot', '蓝点说明', '<circle cx="20" cy="11.65" r="1.8" class="hl"/>'),
        hit('space', '顶部留白说明', '<rect x="5.5" y="31.5" width="29" height="7.5" rx="1" class="hl"/>'),
      ].join('');

  $('#drawingMount').innerHTML = `
    <svg id="drawingSvg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 590" role="img" aria-label="F-01 正面构成正视图">
      <defs>
        <marker id="arr" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,1 L8,4 L0,7 Z" fill="#2B5D92"/></marker>
        <pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="rgba(231,189,89,.08)"/><line x1="0" y1="0" x2="0" y2="8" stroke="#D5A140" opacity=".45"/></pattern>
        <style>
          .hl { vector-effect: non-scaling-stroke; fill: transparent; stroke: transparent; }
          .bp-hit { cursor: pointer; outline: none; }
          .bp-hit:hover .hl { fill: rgba(53,201,243,.13); stroke: #0284C7; stroke-width: 2; }
          .bp-hit.is-selected .hl { fill: rgba(231,189,89,.12); stroke: #C97B12; stroke-width: 2.8; }
          .bp-hit:focus-visible .hl { fill: rgba(53,201,243,.22); stroke: #0F172A; stroke-width: 3; }
        </style>
      </defs>
      <rect x="14" y="10" width="592" height="568" rx="6" fill="${c.paper}" stroke="#C7D5E5"/>
      <text x="28" y="31" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="#3E5F86">${isA ? 'FNFO-A-FP · BASELINE' : 'FNFO-F01-FP · FOUR SIMPLE PARTS'}</text>
      ${state.showZones ? '<text x="592" y="31" text-anchor="end" font-family="Microsoft YaHei, sans-serif" font-size="10.5" fill="#8E5B0B">橙色虚框 = 背坑 / 沉孔投影</text>' : ''}
      ${art}
      <rect x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" fill="#0D0D10" stroke="#1E3552" stroke-width="2"/>
      ${stockDataUrl ? `<image id="bpScreenImage" href="${stockDataUrl}" x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" preserveAspectRatio="none"/>` : ''}
      ${zones}${dims}${hits}
    </svg>`;
  $$('#drawingLegend span').forEach((el, i) => { el.style.display = isA && i < 4 ? 'none' : ''; });
  renderFeatureList();
}

function renderSection() {
  const s = BLUEPRINT_DATA.sectionCenter;
  const sx = 8.2, sz = 20, X0 = 30, Y0 = 44;
  const X = (y) => X0 + y * sx, Y = (z) => Y0 + z * sz;
  const p = (d, fill) => `<path d="${d}" transform="matrix(${sx},0,0,${sz},${X0},${Y0})" fill="${fill}" fill-rule="evenodd" stroke="#22364F" stroke-width="1.1" vector-effect="non-scaling-stroke"/>`;
  const h = (z, col, label, dy = 4) => `<line x1="24" y1="${Y(z)}" x2="376" y2="${Y(z)}" stroke="${col}" stroke-dasharray="4 3" opacity=".7"/><line x1="376" y1="${Y(z)}" x2="382" y2="${Y(z) + dy - 4}" stroke="${col}" opacity=".7"/><text x="385" y="${Y(z) + dy}" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="${col}">${label}</text>`;
  const colored = state.displayMode === 'parts';
  $('#sectionMount').innerHTML = `
    <svg viewBox="0 0 500 158" role="img" aria-label="F-01 低浮雕与完整背板纵剖面">
      <rect x="4" y="4" width="492" height="150" rx="5" fill="#F4F7FB"/>
      ${p(s.body, state.colors.body)}
      ${p(s.purple, colored ? state.colors.purple : state.colors.body)}
      ${p(s.red, colored ? state.colors.red : state.colors.body)}
      ${p(s.accent, colored ? state.colors.accent : state.colors.body)}
      <rect x="${X(29.2)}" y="${Y(1.4)}" width="${5 * sx}" height="${1.8 * sz}" fill="url(#sh)" stroke="#B45309" stroke-dasharray="3 2"/>
      <defs><pattern id="sh" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#D97706" opacity=".55"/></pattern></defs>
      ${h(-0.6, '#2563EB', 'z=-0.6 顶', -2)}
      ${h(0, '#334155', 'z=0 原面', 6)}
      ${h(3.2, '#334155', 'z=3.2 底')}
      <text x="${(X(14.95) + X(29.05)) / 2}" y="132" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" font-weight="700" fill="#244B78">视窗 14.1 mm 贯通</text>
      <text x="${X(8)}" y="132" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#5B7595">面板 0.6mm</text>
      <text x="${X(35)}" y="132" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#5B7595">背板 3.2mm</text>
      <text x="20" y="148" font-family="Consolas, monospace" font-size="9" fill="#5B7595">z thickness exaggerated 2.44× for clarity · 斜线区为背部元件坑</text>
    </svg>`;
}

// ---------- Three.js ----------
const three = { ready: false, partMeshes: {} };

function parseBinarySTL(buffer) {
  const dv = new DataView(buffer), count = dv.getUint32(80, true);
  const positions = new Float32Array(count * 9), normals = new Float32Array(count * 9);
  let offset = 84;
  for (let i = 0; i < count; i++) {
    const a = offset + 12, b = offset + 24, c = offset + 36;
    const ax = dv.getFloat32(a, true), ay = dv.getFloat32(a + 4, true), az = dv.getFloat32(a + 8, true);
    const bx = dv.getFloat32(b, true), by = dv.getFloat32(b + 4, true), bz = dv.getFloat32(b + 8, true);
    const cx = dv.getFloat32(c, true), cy = dv.getFloat32(c + 4, true), cz = dv.getFloat32(c + 8, true);
    const ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az;
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
    for (let v = 0; v < 3; v++) {
      const vi = i * 9 + v * 3, vo = offset + 12 + v * 12;
      positions[vi] = dv.getFloat32(vo, true); positions[vi + 1] = dv.getFloat32(vo + 4, true); positions[vi + 2] = dv.getFloat32(vo + 8, true);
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
  const x0 = 7.25, x1 = 32.75, y0 = 14.95, y1 = 29.05, z = 0.35;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([x1, y1, z, x1, y0, z, x0, y0, z, x0, y1, z], 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1], 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 1, 1], 2));
  geo.setIndex([0, 1, 2, 0, 2, 3]);
  return geo;
}

function makeEnvironment(renderer) {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 512;
  const ctx = c.getContext('2d'), g = ctx.createLinearGradient(0, 0, 0, 512);
  g.addColorStop(0, '#EAF3FF'); g.addColorStop(.4, '#89A7C8'); g.addColorStop(.72, '#233B58'); g.addColorStop(1, '#0A1422');
  ctx.fillStyle = g; ctx.fillRect(0, 0, 1024, 512);
  ctx.fillStyle = '#FFFFFF'; ctx.fillRect(80, 60, 250, 110); ctx.fillRect(590, 50, 300, 120);
  ctx.fillStyle = '#D8F6FF'; ctx.fillRect(370, 100, 120, 60);
  const t = new THREE.CanvasTexture(c); t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace;
  const pm = new THREE.PMREMGenerator(renderer), env = pm.fromEquirectangular(t).texture;
  t.dispose(); pm.dispose(); return env;
}

function viewPosition(name) {
  const base = { iso: new THREE.Vector3(-56, 118, 54), front: new THREE.Vector3(0, 124, 0.02), side: new THREE.Vector3(-124, 4, 2), back: new THREE.Vector3(0, -124, 0.02), top: new THREE.Vector3(0, -5, 128) }[name] || new THREE.Vector3(-56, 118, 54);
  const target = new THREE.Vector3(0, name === 'iso' ? 4 + state.explodeTarget * 0.1 : 0, name === 'iso' ? -1 : 0);
  const aspect = three.camera ? three.camera.aspect : 1.4;
  const f = Math.max(1, Math.pow(1.25 / Math.max(.35, aspect), .85)) * (1 + state.explodeTarget * .01);
  return { pos: base.sub(target).multiplyScalar(f).add(target), target };
}

function setCameraView(name, instant = false) {
  state.view = name;
  $$('[data-view]').forEach((b) => { const on = b.dataset.view === name; b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on)); });
  if (!three.ready) return;
  three.camera.up.set(0, 0, 1);
  const { pos, target } = viewPosition(name);
  if (instant || reducedMotion) {
    three.camera.position.copy(pos); three.controls.target.copy(target); three.controls.update(); three.cameraTween = null;
  } else {
    three.cameraTween = { fromPos: three.camera.position.clone(), toPos: pos, fromTarget: three.controls.target.clone(), toTarget: target, start: performance.now(), duration: 250 };
  }
}

function applyMaterials() {
  if (!three.ready) return;
  const isA = state.variant === 'a';
  const mono = isA || state.displayMode === 'mono';
  three.caseMat.color.set(isA ? '#ECE9E2' : state.colors.case);
  three.caseMat.roughness = isA ? .62 : .48;
  three.caseMat.metalness = isA ? .02 : .2;
  three.caseMat.envMapIntensity = isA ? .25 : .5;
  three.caseMat.transparent = state.xray; three.caseMat.opacity = state.xray ? .2 : 1; three.caseMat.depthWrite = !state.xray;
  three.caseMat.needsUpdate = true;

  three.bodyMat.color.set(isA ? '#26262A' : state.colors.body);
  three.redMat.color.set(state.colors.red);
  three.purpleMat.color.set(state.colors.purple);
  three.accentMat.color.set(state.colors.accent);

  const p = three.partMeshes;
  p.purple.material = state.colors.purple === state.colors.red ? three.redMat : three.purpleMat;
  p.accent.material = state.colors.accent === state.colors.red ? three.redMat : three.accentMat;

  three.aShimMesh.visible = isA;
  three.shimAllMesh.visible = !isA && mono;
  for (const m of Object.values(p)) m.visible = !isA && !mono;

  $('#meshStats').textContent = isA
    ? 'A 对照 · 原前面板 STL'
    : mono
      ? `一体 display_shim.stl · ${(MESH_REPORT.meshes.all?.triangles || 0).toLocaleString()} 面`
      : `常规四色分件 · 合计 ${['body', 'red', 'purple', 'accent'].reduce((a, k) => a + (MESH_REPORT.meshes[k]?.triangles || 0), 0).toLocaleString()} 面`;
}

function initThree(geos) {
  const host = $('#canvasHost');
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'default' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = .92;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.setClearColor(0x000000, 0);
  renderer.domElement.className = 'webgl-canvas';
  host.prepend(renderer.domElement);

  const scene = new THREE.Scene(); scene.environment = makeEnvironment(renderer);
  const camera = new THREE.PerspectiveCamera(30, 4 / 3, 1, 900); camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = .08; controls.minDistance = 55; controls.maxDistance = 300; controls.autoRotateSpeed = 1.2;
  controls.addEventListener('start', () => { three.cameraTween = null; state.view = 'custom'; $$('[data-view]').forEach((b) => { b.classList.remove('is-active'); b.setAttribute('aria-pressed', 'false'); }); });

  scene.add(new THREE.HemisphereLight(0xDCEBFF, 0x18253A, .85));
  const key = new THREE.DirectionalLight(0xFFF6E8, 1.6); key.position.set(-48, 98, 125); key.castShadow = true; key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = -60; key.shadow.camera.right = 60; key.shadow.camera.top = 60; key.shadow.camera.bottom = -60; key.shadow.camera.near = 20; key.shadow.camera.far = 300; key.shadow.bias = -.0012; key.shadow.normalBias = .045;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xBCEBFF, .55); fill.position.set(98, 45, 42); scene.add(fill);
  const rim = new THREE.DirectionalLight(0xFFE2A8, .5); rim.position.set(25, -95, 82); scene.add(rim);

  const caseMat = new THREE.MeshStandardMaterial({ color: 0x738196, roughness: .48, metalness: .2 });
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0xDCE3EC, roughness: .36, metalness: .34, envMapIntensity: .65 });
  const redMat = new THREE.MeshStandardMaterial({ color: 0xC92330, roughness: .48, metalness: .03, envMapIntensity: .25 });
  const purpleMat = new THREE.MeshStandardMaterial({ color: 0x563A96, roughness: .48, metalness: .03, envMapIntensity: .25 });
  const accentMat = new THREE.MeshStandardMaterial({ color: 0x25BFF2, roughness: .38, metalness: .05, envMapIntensity: .3, emissive: 0x25BFF2, emissiveIntensity: .08 });
  const aMat = new THREE.MeshStandardMaterial({ color: 0x26262A, roughness: .52, metalness: .02 });

  const modelRoot = new THREE.Group(); modelRoot.position.set(-20, -24, -21); scene.add(modelRoot);
  const baseGroup = new THREE.Group(), coverGroup = new THREE.Group(), shimGroup = new THREE.Group();
  shimGroup.position.set(0, 48, 0); shimGroup.rotation.x = Math.PI / 2;

  const baseMesh = new THREE.Mesh(geos.base, caseMat), coverMesh = new THREE.Mesh(geos.cover, caseMat);
  const aShimMesh = new THREE.Mesh(geos.aShim, aMat), shimAllMesh = new THREE.Mesh(geos.shimAll, bodyMat);
  const partMeshes = { body: new THREE.Mesh(geos.body, bodyMat), red: new THREE.Mesh(geos.red, redMat), purple: new THREE.Mesh(geos.purple, purpleMat), accent: new THREE.Mesh(geos.accent, accentMat) };
  for (const m of [baseMesh, coverMesh, aShimMesh, shimAllMesh, ...Object.values(partMeshes)]) { m.castShadow = true; m.receiveShadow = true; }
  baseGroup.add(baseMesh); coverGroup.add(coverMesh);

  const texture = new THREE.CanvasTexture(stockTexCanvas); texture.colorSpace = THREE.SRGBColorSpace; texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const screenMesh = new THREE.Mesh(makeScreenGeometry(), new THREE.MeshBasicMaterial({ map: texture, toneMapped: false }));
  shimGroup.add(aShimMesh, shimAllMesh, ...Object.values(partMeshes), screenMesh);
  modelRoot.add(baseGroup, coverGroup, shimGroup);

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ color: 0x020813, opacity: .4 })); ground.position.z = -21.3; ground.receiveShadow = true; scene.add(ground);
  const grid = new THREE.GridHelper(170, 20, 0x46769E, 0x1D3956); grid.rotation.x = Math.PI / 2; grid.position.z = -21.35; grid.material.transparent = true; grid.material.opacity = .28; scene.add(grid);

  Object.assign(three, { ready: true, renderer, scene, camera, controls, modelRoot, baseGroup, coverGroup, shimGroup, aShimMesh, shimAllMesh, partMeshes, caseMat, bodyMat, redMat, purpleMat, accentMat, texture });

  let lastAspect = 0;
  const resize = () => {
    const w = Math.max(1, host.clientWidth), h = Math.max(1, host.clientHeight);
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
    if (lastAspect > 0 && Math.abs(w / h - lastAspect) > .16 && ['iso', 'front', 'side', 'back', 'top'].includes(state.view)) setCameraView(state.view, true);
    lastAspect = w / h;
  };
  new ResizeObserver(resize).observe(host); resize(); setCameraView('iso', true); applyMaterials();

  let inView = true;
  new IntersectionObserver(([e]) => { inView = e.isIntersecting; }, { threshold: .02 }).observe(host);
  function animate(now) {
    requestAnimationFrame(animate);
    if (!inView || document.hidden) return;
    if (three.cameraTween) {
      const t = three.cameraTween, p = Math.min(1, (now - t.start) / t.duration), e = 1 - Math.pow(1 - p, 3);
      camera.position.lerpVectors(t.fromPos, t.toPos, e); controls.target.lerpVectors(t.fromTarget, t.toTarget, e);
      if (p >= 1) three.cameraTween = null;
    }
    three.explode = (three.explode || 0) + (state.explodeTarget - (three.explode || 0)) * (reducedMotion ? 1 : .14);
    const ex = three.explode;
    coverGroup.position.z = ex * .85; shimGroup.position.y = 48 + ex;
    partMeshes.body.position.z = 0; partMeshes.red.position.z = -ex * .06; partMeshes.purple.position.z = -ex * .11; partMeshes.accent.position.z = -ex * .17;
    controls.autoRotate = state.autoRotate && !three.cameraTween && !reducedMotion;
    controls.update();
    $('#stageDims').classList.toggle('is-hidden', !state.dims || ['side', 'back', 'top'].includes(state.view));
    renderer.render(scene, camera);
  }
  requestAnimationFrame(animate);
  $('#stageLoading').hidden = true;
}

// ---------- UI 同步 ----------
function syncUI() {
  const isA = state.variant === 'a';
  if (isA) state.feature = 'space';
  $$('.mode-tab').forEach((b) => { const on = b.dataset.variant === state.variant; b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on)); });
  $('#stageKicker').textContent = isA ? 'A · BASELINE' : `F-01 · ${(SCHEMES[state.scheme]?.code || 'CUSTOM PALETTE')}`;
  $('#stageTitle').textContent = isA ? 'A 原版（平板 + 原版数据屏）' : (SCHEMES[state.scheme]?.title || '自定义外壳配色');
  $('#envelopeText').textContent = isA ? 'A 包络 40 × 48 × 42 mm' : '含浮雕包络 40 × 48.6 × 42 mm';
  $('#fallbackImage').src = isA ? './assets/fallback-a.png' : './assets/fallback-f01.png';

  for (const id of ['Case', 'Body', 'Red', 'Purple', 'Accent']) $(`#color${id}`).disabled = isA;
  $$('[data-display-mode], [data-scheme]').forEach((b) => { b.disabled = isA; });
  for (const [key, id] of [['case', 'Case'], ['body', 'Body'], ['red', 'Red'], ['purple', 'Purple'], ['accent', 'Accent']]) {
    const hex = isA ? { case: '#ECE9E2', body: '#26262A', red: '#26262A', purple: '#26262A', accent: '#26262A' }[key] : state.colors[key];
    $(`#color${id}`).value = hex; $(`#hex${id}`).textContent = hex.toUpperCase();
  }

  $$('[data-display-mode]').forEach((b) => { const on = b.dataset.displayMode === state.displayMode; b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on)); });
  $$('[data-scheme]').forEach((b) => { const on = b.dataset.scheme === state.scheme; b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on)); });

  $('#schemeNote').textContent = isA
    ? 'A 对照组固定为白壳 + 黑平板，屏幕固定显示 A 原版示意数据布局。'
    : state.displayMode === 'mono'
      ? '单色一体预览：直接渲染一体 STL，折线和蓝点由 0.4mm 沟槽勾边，只靠凹凸阴影成形。'
      : (state.scheme === 'custom' ? '自定义外壳配色已应用到四个分件；几何图形保持不变。' : SCHEMES[state.scheme].note);

  $$('[data-screen-mode]').forEach((b) => {
    const mode = b.dataset.screenMode;
    const on = mode === state.screen && !(isA && mode === 'theme');
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
    b.disabled = isA && mode === 'theme';
  });
  const activeTheme = isThemeScreenActive();
  $('#stageScreenTag').textContent = isA
    ? '屏幕：A 原版示意'
    : activeTheme
      ? `屏幕：界面 8 · tiga（${SCREEN_PRESETS[state.screenPreset]?.name || '自定义'}）`
      : '屏幕：A 原版示意';
  $('#screenModeNote').textContent = isA
    ? 'A 对照组固定显示 A 原版示意；切回 F-01 即可预览专属界面 8。'
    : activeTheme
      ? `正在 3D 与工程图上显示 F 专属界面 8（uiType="tiga"），当前为${SCREEN_PRESETS[state.screenPreset]?.name || '自定义'}配色；屏幕每秒数据平滑更新。`
      : '正在显示 A 原版数据布局示意（仅作外壳搭配对照，非 F 专属主题）；切到「界面 8 · tiga」查看专属布局。';

  applyMaterials();
  renderStockDisplay(true);
  renderDrawing();
  renderSection();
  renderHeroMini();
  renderScreenLab();
}

function setScreenMode(mode) {
  state.screen = mode === 'stock' ? 'stock' : 'theme';
  syncUI();
}

function applyScreenPreset(key) {
  const p = SCREEN_PRESETS[key];
  if (!p) return;
  state.screenPreset = key;
  state.screenColors = { ...p.colors };
  syncUI();
}

// #screen-lab 界面 8 大图、三形态预设态、生效色板与 colors JSON 片段（均由 ui_tiga.h 机械生成场景渲染）
function renderScreenLab() {
  const canvas = $('#tigaLabScreen');
  if (!canvas) return;
  const r = renderTigaPixels({ colors: state.screenColors, state: LAB_DEMO_STATE });
  drawPixelsToCanvas(r.pixels, canvas);
  const preset = SCREEN_PRESETS[state.screenPreset] || SCREEN_PRESETS.multi;
  $$('[data-screen-preset]').forEach((b) => {
    const on = b.dataset.screenPreset === state.screenPreset;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $('#labActivePresetChip').textContent = preset.name;
  $('#screenPresetDesc').textContent = preset.note;
  const jsonText = JSON.stringify(state.screenColors);
  $('#tigaColorsJson').textContent = jsonText;
  const swatches = $('#tigaLabSwatches');
  swatches.innerHTML = Object.keys(TIGA_DEFAULTS).map((key) => {
    const hex = r.hex[key];
    const isOverridden = hex.toUpperCase() !== TIGA_DEFAULTS[key].toUpperCase();
    return `<div class="lab-swatch" data-key="${key}" title="槽位 ${key}${isOverridden ? '（当前预设覆盖）' : ''}"><span class="lab-swatch-dot" style="background:${hex}"></span><span class="lab-swatch-name">${TIGA_SLOT_LABELS[key] || key}</span><code>${hex}</code></div>`;
  }).join('');
}

function jumpToThemeScreen() {
  state.variant = 'tiga';
  setScreenMode('theme');
  $('#workbench').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  toast('已在 3D 外壳与正视工程图上显示 F 专属界面 8（tiga）');
}

async function copyTigaColorsJson() {
  const text = JSON.stringify(state.screenColors, null, 2);
  try {
    if (!navigator.clipboard || !navigator.clipboard.writeText) throw new Error('clipboard unavailable');
    await navigator.clipboard.writeText(text);
    toast('已复制界面 8 的 colors JSON');
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch { ok = false; }
    ta.remove();
    toast(ok ? '已复制界面 8 的 colors JSON' : '浏览器限制自动复制，请手动选中 JSON 文本复制');
  }
}

function applyScheme(key) {
  const s = SCHEMES[key];
  if (!s) return;
  state.scheme = key;
  state.colors = { case: s.case, body: s.body, red: s.red, purple: s.purple, accent: s.accent };
  state.variant = 'tiga';
  syncUI();
}

function setDisplayMode(mode) {
  state.displayMode = mode === 'mono' ? 'mono' : 'parts';
  if (state.variant === 'a') state.variant = 'tiga';
  syncUI();
}

function setExplode(mm) {
  state.explodeTarget = Math.max(0, Math.min(28, Number(mm) || 0));
  $('#explodeRange').value = String(Math.round(state.explodeTarget));
  $('#explodeVal').textContent = `${Math.round(state.explodeTarget)} mm`;
  $('#explodeBtn').setAttribute('aria-pressed', String(state.explodeTarget > 0));
  $('#explodeBtn').textContent = state.explodeTarget > 0 ? '合拢装配' : '一键分解';
  if (three.ready && ['iso', 'front', 'side', 'back'].includes(state.view)) setCameraView(state.view, true);
}

function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob), a = document.createElement('a');
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function renderVerify() {
  const total = MESH_REPORT.checks.length, passed = MESH_REPORT.checks.filter((c) => c.pass).length;
  $('#heroVerifyBadge').textContent = `${passed}/${total} 几何校验通过`;
  $('#bigPassBadge').textContent = `${passed} / ${total}`;
  $('#bigPassBadge').classList.toggle('has-fail', passed !== total);
  $('#kpiVol').textContent = `${MESH_REPORT.volumeDeltaPct.toFixed(5)}%`;
  $('#kpiRelief').textContent = `${MESH_REPORT.maxReliefMm.toFixed(2)} mm`;
  $('#volDeltaText').textContent = `${MESH_REPORT.volumeDeltaPct.toFixed(5)}%`;
  $('#checkList').innerHTML = MESH_REPORT.checks.map((c) => `<li><b>${c.pass ? 'PASS' : 'FAIL'}</b><strong>${c.name}</strong><small>${c.detail}</small></li>`).join('');
  const names = { all: 'display_shim.stl（一体件）', body: 'parts/body.stl（银托台）', red: 'parts/red.stl（红折线）', purple: 'parts/purple.stl（紫折线）', accent: 'parts/accent.stl（蓝点）' };
  $('#meshTableBody').innerHTML = Object.entries(MESH_REPORT.meshes).map(([k, m]) => `<tr><td>${names[k] || k}</td><td>${m.triangles.toLocaleString()}</td><td>${(m.volumeMm3 / 1000).toFixed(3)}</td></tr>`).join('');
  const v = (k) => `${(MESH_REPORT.meshes[k].volumeMm3 / 1000).toFixed(3)} cm³`;
  $('#volBody').textContent = v('body'); $('#volRed').textContent = v('red'); $('#volPurple').textContent = v('purple'); $('#volAccent').textContent = v('accent');
  const allCm = MESH_REPORT.meshes.all.volumeMm3 / 1000;
  $('#materialEstimate').textContent = `一体前面板净几何体积 ${allCm.toFixed(2)} cm³（实心 PLA 等效约 ${(allCm * 1.24).toFixed(1)} g）`;
}

function syncPrintRoute() {
  $$('[data-print-route]').forEach((b) => { const on = b.dataset.printRoute === state.printRoute; b.classList.toggle('is-active', on); b.setAttribute('aria-pressed', String(on)); });
  $('#amsPanel').hidden = state.printRoute !== 'ams';
  $('#monoPanel').hidden = state.printRoute !== 'mono';
}

function bindEvents() {
  $$('.mode-tab').forEach((b) => b.addEventListener('click', () => { state.variant = b.dataset.variant; syncUI(); }));
  $$('[data-scheme]').forEach((b) => b.addEventListener('click', () => applyScheme(b.dataset.scheme)));
  $$('[data-display-mode]').forEach((b) => b.addEventListener('click', () => setDisplayMode(b.dataset.displayMode)));
  $$('[data-screen-mode]').forEach((b) => b.addEventListener('click', () => setScreenMode(b.dataset.screenMode)));
  $$('[data-screen-preset]').forEach((b) => b.addEventListener('click', () => applyScreenPreset(b.dataset.screenPreset)));
  $('#labShowOn3dBtn').addEventListener('click', jumpToThemeScreen);
  $('#copyTigaColorsBtn').addEventListener('click', copyTigaColorsJson);
  $$('[data-view]').forEach((b) => b.addEventListener('click', () => setCameraView(b.dataset.view)));

  for (const [key, id] of [['case', 'Case'], ['body', 'Body'], ['red', 'Red'], ['purple', 'Purple'], ['accent', 'Accent']]) {
    $(`#color${id}`).addEventListener('input', (e) => {
      state.colors[key] = e.target.value.toUpperCase(); state.scheme = 'custom'; state.variant = 'tiga'; state.displayMode = 'parts'; syncUI();
    });
  }

  $('#resetViewBtn').addEventListener('click', () => {
    state.xray = false; $('#xrayToggle').checked = false; state.autoRotate = false; $('#autoRotateToggle').checked = false;
    setExplode(0); applyMaterials(); setCameraView('iso');
  });
  $('#autoRotateToggle').addEventListener('change', (e) => { state.autoRotate = e.target.checked; });
  $('#dimsToggle').addEventListener('change', (e) => { state.dims = e.target.checked; });
  $('#xrayToggle').addEventListener('change', (e) => { state.xray = e.target.checked; applyMaterials(); });
  $('#explodeRange').addEventListener('input', (e) => setExplode(Number(e.target.value)));
  $('#explodeBtn').addEventListener('click', () => setExplode(state.explodeTarget > 0 ? 0 : 24));

  $('#canvasHost').addEventListener('keydown', (e) => {
    if (!three.ready || !['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '=', '-', '_'].includes(e.key)) return;
    e.preventDefault(); three.cameraTween = null;
    const target = three.controls.target, off = three.camera.position.clone().sub(target);
    if (e.key === 'ArrowLeft') off.applyAxisAngle(new THREE.Vector3(0, 0, 1), .14);
    else if (e.key === 'ArrowRight') off.applyAxisAngle(new THREE.Vector3(0, 0, 1), -.14);
    else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') off.applyAxisAngle(new THREE.Vector3().crossVectors(off, three.camera.up).normalize(), e.key === 'ArrowUp' ? .1 : -.1);
    else off.multiplyScalar(e.key === '-' || e.key === '_' ? 1.1 : .9);
    three.camera.position.copy(target).add(off); three.controls.update();
  });

  $('#featureButtons').addEventListener('click', (e) => { const b = e.target.closest('[data-feature]'); if (b) { state.feature = b.dataset.feature; renderFeatureList(); } });
  $('#drawingMount').addEventListener('click', (e) => { const g = e.target.closest('[data-feature]'); if (g) { state.feature = g.dataset.feature; renderFeatureList(); } });
  $('#drawingMount').addEventListener('keydown', (e) => { const g = e.target.closest('[data-feature]'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); state.feature = g.dataset.feature; renderFeatureList(); } });

  for (const [id, prop] of [['dimToggleBtn', 'showDims'], ['zoneToggleBtn', 'showZones'], ['lineToggleBtn', 'wire']]) {
    $(`#${id}`).addEventListener('click', () => { state[prop] = !state[prop]; $(`#${id}`).classList.toggle('is-on', state[prop]); $(`#${id}`).setAttribute('aria-pressed', String(state[prop])); renderDrawing(); });
  }
  $('#downloadSvgBtn').addEventListener('click', () => {
    const clone = $('#drawingSvg').cloneNode(true); clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg'); clone.setAttribute('width', '1240'); clone.setAttribute('height', '1180');
    downloadBlob(new Blob([`<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(clone)}`], { type: 'image/svg+xml;charset=utf-8' }), 'FNFO_F01_color_band_front.svg');
    toast('已导出当前正视图 SVG');
  });

  $$('[data-print-route]').forEach((b) => b.addEventListener('click', () => { state.printRoute = b.dataset.printRoute; syncPrintRoute(); }));
  $('#applyPrintPreviewBtn').addEventListener('click', () => {
    setDisplayMode(state.printRoute === 'mono' ? 'mono' : 'parts');
    $('#workbench').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth' });
    toast(`3D 已切换为「${state.displayMode === 'mono' ? '单色一体' : '四色分件'}」预览`);
  });
}

function boot() {
  renderStockDisplay(true);
  renderVerify();
  renderSection();
  bindEvents();
  syncPrintRoute();
  syncUI();

  // 屏幕数据按 2s 节拍小幅游走刷新（A 原版示意与 F 界面 8 共用同一 sim 数据源）
  setInterval(() => {
    if (document.hidden) return;
    sim.cpu = Math.min(70, Math.max(6, sim.cpu + Math.round((Math.random() - .5) * 8)));
    sim.mem = Math.min(65, Math.max(30, sim.mem + Math.round((Math.random() - .5) * 4)));
    sim.cputemp = Math.min(58, Math.max(36, sim.cputemp + Math.round((Math.random() - .5) * 3)));
    sim.rx = Math.max(2048, Math.min(9 * 1024 * 1024, sim.rx + Math.round((Math.random() - .5) * 512000)));
    sim.tx = Math.max(4096, Math.min(12 * 1024 * 1024, sim.tx + Math.round((Math.random() - .5) * 768000)));
    sim.clock = clockNow();
    if (renderStockDisplay(false)) {
      const img = $('#bpScreenImage'); if (img) img.setAttribute('href', stockDataUrl);
      renderHeroMini();
    }
  }, 2000);

  const files = {
    base: './stl/esp32c3_base.stl', cover: './stl/esp32c3_cover.stl', aShim: './stl/a_display_shim.stl', shimAll: './stl/display_shim.stl',
    body: './stl/parts/body.stl', red: './stl/parts/red.stl', purple: './stl/parts/purple.stl', accent: './stl/parts/accent.stl',
  };
  const ready = (async () => {
    try {
      const entries = await Promise.all(Object.entries(files).map(async ([k, url]) => {
        const res = await fetch(url); if (!res.ok) throw new Error(`${url} HTTP ${res.status}`);
        return [k, parseBinarySTL(await res.arrayBuffer())];
      }));
      initThree(Object.fromEntries(entries)); syncUI(); return { ok: true };
    } catch (err) {
      console.warn('WebGL 三维预览不可用，使用静态后备图：', err);
      $('#stageLoading').hidden = true; $('#stageFallback').hidden = false;
      $('#fallbackImage').src = state.variant === 'a' ? './assets/fallback-a.png' : './assets/fallback-f01.png';
      return { ok: false, error: String(err) };
    }
  })();

  window.__tigaPreview = {
    ready, state, MESH_REPORT, stockScreenChecksum,
    stockAudit: () => lastStockRender ? { overlaps: lastStockRender.overlaps, missingChars: lastStockRender.missingChars } : null,
    themeScreenAudit: () => lastThemeRender ? {
      overlaps: lastThemeRender.overlaps, missingChars: lastThemeRender.missingChars,
      texts: lastThemeRender.texts, hex: lastThemeRender.hex,
    } : null,
    labThemeRender: () => renderTigaPixels({ colors: state.screenColors, state: LAB_DEMO_STATE }),
    setVariant: (v) => { state.variant = v === 'a' ? 'a' : 'tiga'; syncUI(); },
    applyScheme, setDisplayMode, setExplode, setScreenMode, applyScreenPreset,
    setCameraView: (v, instant = true) => setCameraView(v, instant),
    renderNow: () => { if (!three.ready) return false; three.controls.update(); three.renderer.render(three.scene, three.camera); return true; },
    rendererInfo: () => three.renderer ? { triangles: three.renderer.info.render.triangles, calls: three.renderer.info.render.calls } : null,
    debugScene: () => {
      if (!three.ready) return null;
      return {
        visibleParts: {
          aShim: three.aShimMesh.visible, shimAll: three.shimAllMesh.visible,
          body: three.partMeshes.body.visible, red: three.partMeshes.red.visible, purple: three.partMeshes.purple.visible, accent: three.partMeshes.accent.visible,
        },
        matHex: {
          case: '#' + three.caseMat.color.getHexString().toUpperCase(),
          body: '#' + three.bodyMat.color.getHexString().toUpperCase(),
          red: '#' + three.partMeshes.red.material.color.getHexString().toUpperCase(),
          purple: '#' + three.partMeshes.purple.material.color.getHexString().toUpperCase(),
          accent: '#' + three.partMeshes.accent.material.color.getHexString().toUpperCase(),
        },
        camPos: three.camera.position.toArray(),
      };
    },
  };
}

boot();
