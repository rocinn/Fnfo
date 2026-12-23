import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { BLUEPRINT_DATA } from './blueprint-data.js';
import { MESH_REPORT } from './mesh-report.js';
import { renderEvaPixels, PixelCanvas, rgb565ToRgb888, hexToRgb565 } from './screen-engine.js';
import { textL, textR } from './screen-scenes.js';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- 配色与常量 ----------
const SCHEMES = {
  classic: {
    case: '#262330', body: '#5E2D96', trim: '#A6E322', signal: '#F28A1E', core: '#D9362B', metal: false, screenTheme: 'classic',
    note: '紫甲 + 荧光绿顶甲 + 橙进气口 + 红核心，外壳打深炭黑作为拘束外框，让紫色装甲从黑色骨架里“长”出来。',
  },
  berserk: {
    case: '#1E1726', body: '#4A2273', trim: '#C6FF2E', signal: '#FF3B30', core: '#FF2A4A', metal: false, screenTheme: 'berserk',
    note: '深紫黑拘束框配暗紫主甲，荧光绿与警示红拉高压迫感；再点「触发暴走」，面甲会亮起红眼并闪警戒边框。',
  },
  metallic: {
    case: '#242732', body: '#7C4DCC', trim: '#B7F53D', signal: '#E8A33D', core: '#E03A2F', metal: true, screenTheme: 'metallic',
    note: '致敬电镀紫/电镀绿金属限定风格：3D 中开启工作室环境反射预览；实体需喷涂电镀或金属耗材，普通换色只能接近色相。',
  },
  whiteShell: {
    case: '#ECE9E2', body: '#5E2D96', trim: '#A6E322', signal: '#F28A1E', core: '#D9362B', metal: false, screenTheme: 'whiteShell',
    note: '直接沿用 A 原版云朵白底座与上盖，甚至不用重打底座/上盖——只换一块 E-01 前面板就能完成主题换装。',
  },
};

const F = { F_5X8: 0, F_6X10: 1, F_6X13: 2, F_6X13B: 3, F_7X13B: 4, F_9X15B: 5, F_10X20: 6, F_WQY12: 7, F_WQY14: 8 };

const state = {
  variant: 'eva',
  scheme: 'classic',
  colors: { ...SCHEMES.classic },
  colorMode: 'ams',
  screenPage: 0,
  berserk: false,
  simLive: true,
  manualBlinkUntil: 0,
  countdownSec: 299,
  timerRunning: false,
  explodeTarget: 0,
  explodeCurrent: 0,
  autoRotate: false,
  dims: true,
  xray: false,
  view: 'iso',
  blueDims: true,
  blueZones: true,
  blueWire: false,
  feature: 'horn',
  section: 'center',
  printTab: 'duo',
};

const sim = { cpu: 23, mem: 41, ip: '192.168.1.6', clock: '22:36', beat: true, blink: false };

let toastTimer = 0;
function showToast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.classList.add('is-visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-visible'), 2600);
}

function fmtClock(d = new Date()) {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function fmtTimer(sec) {
  const s = Math.max(0, Math.round(sec));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

// ---------- 屏幕渲染与纹理合成 ----------
const pxSource = document.createElement('canvas');
pxSource.width = 160;
pxSource.height = 80;
const pxSourceCtx = pxSource.getContext('2d');

const screenTexCanvas = document.createElement('canvas');
screenTexCanvas.width = 640;
screenTexCanvas.height = 354;
const screenTexCtx = screenTexCanvas.getContext('2d');

const stockPx = new PixelCanvas();
const labPx = [0, 1, 2].map(() => document.createElement('canvas'));
labPx.forEach((c) => { c.width = 160; c.height = 80; });

let lastScreenSig = '';
let lastPixelBuffer = null;
let lastRenderInfo = null;
let screenDataUrl = '';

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

const tmp160 = document.createElement('canvas');
tmp160.width = 160; tmp160.height = 80;

function putPixelsTo160(buf) {
  const ctx = tmp160.getContext('2d');
  const img = ctx.createImageData(160, 80);
  for (let i = 0; i < buf.length; i++) {
    const [r, g, b] = rgb565ToRgb888(buf[i]);
    img.data[i * 4] = r; img.data[i * 4 + 1] = g; img.data[i * 4 + 2] = b; img.data[i * 4 + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}

function blit160(canvas, dx, dy, dw, dh) {
  const ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(tmp160, dx, dy, dw, dh);
}

function screenThemeKey() {
  if (state.variant === 'a') return 'classic';
  return (SCHEMES[state.scheme] && SCHEMES[state.scheme].screenTheme) || 'classic';
}

function renderScreenAndLab(force = false) {
  const now = performance.now();
  sim.clock = fmtClock();
  sim.beat = state.simLive ? (now % 900) < 450 : true;
  sim.blink = now < state.manualBlinkUntil || (state.simLive && state.screenPage === 1 && ((now + 700) % 2400) < 160);
  const timerText = fmtTimer(state.countdownSec);

  const sig = [state.variant, state.screenPage, state.scheme, state.berserk, sim.beat, sim.blink, sim.cpu, sim.mem, sim.clock, timerText, state.simLive].join('|');
  if (!force && sig === lastScreenSig) return false;
  lastScreenSig = sig;

  const theme = screenThemeKey();
  let activeBuf;
  if (state.variant === 'a') {
    activeBuf = drawStockDash();
    putPixelsTo160(activeBuf);
    blit160($('#miniScreen'), 0, 0, 480, 240);
  } else {
    const r = renderEvaPixels({ page: state.screenPage, theme, state: { ...sim, timerText, remainSec: state.countdownSec } });
    lastRenderInfo = r;
    lastPixelBuffer = r.pixels;
    activeBuf = r.pixels;
    putPixelsTo160(activeBuf);
    blit160($('#miniScreen'), 0, 0, 480, 240);

    // 三张主题卡各自渲染对应页面（共享当前配色与实时状态）
    const labState = { ...sim, timerText, remainSec: state.countdownSec };
    [0, 1, 2].forEach((p) => {
      const lr = renderEvaPixels({ page: p, theme, state: labState });
      putPixelsTo160(lr.pixels);
      blit160($(`canvas[data-lab-screen="${p}"]`), 0, 0, 480, 240);
    });
  }

  // 3D 与蓝图共用的视窗贴图：160×80 整数 4 倍最近邻放大到 640×320，上下补深色目镜遮边成 25.5:14.1 比例
  screenTexCtx.fillStyle = '#140D1F';
  screenTexCtx.fillRect(0, 0, 640, 354);
  screenTexCtx.imageSmoothingEnabled = false;
  screenTexCtx.drawImage(tmp160, 0, 17, 640, 320);
  const tickCol = state.berserk && state.variant !== 'a' ? '#FF3B30' : (state.variant === 'a' ? '#4F8CFF' : '#B4F22A');
  screenTexCtx.fillStyle = tickCol;
  screenTexCtx.fillRect(12, 6, 28, 3); screenTexCtx.fillRect(600, 6, 28, 3);
  screenTexCtx.fillRect(12, 345, 28, 3); screenTexCtx.fillRect(600, 345, 28, 3);

  screenDataUrl = screenTexCanvas.toDataURL('image/png');
  if (three.texture) three.texture.needsUpdate = true;

  // 主控制栏计时与暴走按钮状态
  $('#timerReadout').textContent = timerText;
  $('#timerReadout').classList.toggle('is-running', state.timerRunning);
  $('#timerToggleBtn').setAttribute('aria-pressed', String(state.timerRunning));
  $('#timerToggleBtn').textContent = state.timerRunning ? '暂停计时' : (state.countdownSec < 299 && state.countdownSec > 0 ? '继续计时' : (state.countdownSec === 0 ? '重新计时' : '启动倒计时'));

  const glow = three.screenLight;
  if (glow) {
    if (state.variant === 'a') { glow.color.set('#4F8CFF'); glow.intensity = 1.0; }
    else if (state.berserk) { glow.color.set('#FF2A3E'); glow.intensity = sim.beat ? 3.2 : 1.6; }
    else { glow.color.set('#B4F22A'); glow.intensity = 1.3; }
  }
  return true;
}

function updateBlueprintScreenOnly() {
  const img = $('#bpScreenImage');
  if (img && screenDataUrl) img.setAttribute('href', screenDataUrl);
}

// ---------- 首页小正视图（同样来自真实 STL 切片） ----------
function renderHeroMini() {
  const b = BLUEPRINT_DATA.front;
  const f = BLUEPRINT_DATA.front;
  const isA = state.variant === 'a';
  const body = isA ? '#26262A' : state.colors.body;
  const trim = isA ? body : state.colors.trim;
  const sig = isA ? body : state.colors.signal;
  const core = isA ? body : state.colors.core;
  const screenImg = screenDataUrl || '';
  $('#heroMiniFront').innerHTML = `
    <svg viewBox="0 0 230 178" role="img" aria-label="当前前面板缩略正视图">
      <rect x="44" y="16" width="142" height="149" rx="14" fill="${body}" stroke="rgba(246,242,252,0.25)" stroke-width="1.5"/>
      ${!isA ? `
      <g transform="matrix(-3.55,0,0,-3.55,186,165)">
        <path d="${b.body}" fill="${body}" fill-rule="evenodd"/>
        <path d="${b.trim}" fill="${trim}" fill-rule="evenodd"/>
        <path d="${b.signal}" fill="${sig}" fill-rule="evenodd"/>
        <path d="${b.core}" fill="${core}" fill-rule="evenodd"/>
      </g>` : ''}
      <rect x="69.74" y="61.87" width="90.53" height="50.05" fill="#140D1F"/>
      ${screenImg ? `<image href="${screenImg}" x="69.74" y="61.87" width="90.53" height="50.05" preserveAspectRatio="none"/>` : ''}
      <text x="115" y="175" text-anchor="middle" font-family="Cascadia Mono, Consolas, monospace" font-size="9" fill="#B9ACD6">${isA ? 'A BASELINE · 40 × 42' : 'E-01 FRONT · 40 × 42 CORE'}</text>
    </svg>`;
}

// ---------- 工程蓝图与特征数据 ----------
const FEATURES_E = [
  { key: 'horn', label: '中央独角（凿刃不越界）' },
  { key: 'pylon', label: '双肩拘束器与肩鳍绿芯' },
  { key: 'visor', label: '怒眉目镜框与战术视窗' },
  { key: 'cheek', label: '绿色面颊与分件刻线' },
  { key: 'signal', label: '橙色进气口信号分区' },
  { key: 'core', label: '红色核心、领甲与底纹' },
  { key: 'screw', label: '四角合壳沉孔禁布区' },
];

const FEATURES_A = [
  { key: 'flat', label: 'A 平板外廓与倒角' },
  { key: 'screen', label: 'A 原屏幕阶梯窗' },
  { key: 'screw', label: 'A 四角合壳沉孔' },
];

const P_HORN = [[18.35, 33.2], [21.65, 33.2], [21.75, 37.6], [20.78, 41.25], [19.22, 41.25], [18.25, 37.6]];
const P_PYLON_L = [[5.7, 29.4], [12.2, 29.2], [13.5, 31.6], [11.7, 41.15], [6.2, 40.5]];
const P_PYLON_R = P_PYLON_L.map(([x, y]) => [40 - x, y]);
const P_CHEEK_L = [[4.2, 9.2], [7.4, 11.8], [5.2, 12.6], [5.1, 29.2], [2.3, 27.8], [2.1, 12.0]];
const P_CHEEK_R = P_CHEEK_L.map(([x, y]) => [40 - x, y]);
const P_SIG_L = [[8.6, 12.35], [15.4, 12.35], [14.0, 9.8], [9.2, 10.1]];
const P_SIG_R = P_SIG_L.map(([x, y]) => [40 - x, y]);

function featureInfo(key) {
  const minWall = MESH_REPORT.pocketMinWallMm || 2.6;
  const isA = state.variant === 'a';
  if (isA) {
    if (key === 'screen') return {
      tag: 'A 原结构 · 严格不动', title: '屏幕阶梯窗与固定结构',
      desc: '穿透开口、右侧背部 1.7mm 阶梯下沉、背部 4 个屏幕固定圆坑与 18.9×5×1.8mm 元件坑完全复制 A。屏幕仍从背面用 4 颗 M2×3 自攻锁紧。',
      specs: [['正视贯通开口', 'X 7.25–32.75 / Y 14.95–29.05（25.5×14.1）'], ['右侧背阶梯', '深 1.7 mm（底面 z=1.5）'], ['屏幕固定圆坑', '4 × ⌀1.8 × 深 1.0（背面盲孔）'], ['背部元件坑', '18.9 × 5.0 × 深 1.8（不与正面贯通）']],
    };
    if (key === 'screw') return {
      tag: 'A 原结构 · 合壳基准', title: '四角合壳沉孔',
      desc: '四角锁孔中心与 B/C/D1/D2 统一：⌀2.3mm 通孔配正面 ⌀3.5×深 1.2mm 沉孔，使用 M2×8 自攻螺丝锁付上盖与底座。E-01 也完全沿用这一规格。',
      specs: [['孔心位置', '距左右边 3.0，距上下边 4.15'], ['通孔', '4 × ⌀2.3 mm'], ['沉孔', '4 × ⌀3.5 × 深 1.2 mm'], ['合壳螺丝', 'M2×8 自攻 × 4（长边）']],
    };
    return {
      tag: '对照基准', title: 'A 的 40×42 R4 平板',
      desc: 'A 是简洁的哑光黑圆角平板，外廓 40×42、厚 3.2mm、正面倒角 0.6mm。E-01 没有改动这块平板的外轮廓和任何装配界面，只在正面加装甲浮雕与浅刻。',
      specs: [['核心外廓', '40.0 × 42.0 mm'], ['背板厚度', '3.2 mm'], ['外角圆角 / 倒角', 'R4 / 0.6 mm'], ['A 正面最大浮雕', '0 mm（纯平面）']],
    };
  }

  const map = {
    horn: {
      tag: '标志性剪影 · 不做悬空针', title: '中央独角（平顶凿刃）',
      desc: '初号机最具辨识度的额头单角从紫甲上冠正中伸出，顶部收成 1.56mm 宽平凿刃而非细针尖。最高点仍在 A 的 42mm 顶边以内，下方是完整 3.2mm 背板，所以角的总实体厚度达到 4.4mm。角刃两侧切出 0.65mm 宽、1.2mm 深的阴影沟槽（从 y=34.8 起，避开下方背坑），根部自然融入头冠——即使单色打印也有清晰角刃轮廓。',
      specs: [['最高点（局部 y）', '41.25 mm（距顶边 0.75 mm）'], ['顶部平刃宽度', '1.56 mm'], ['根部宽度', '3.30 mm'], ['浮雕高度 / 总实体厚', '1.2 / 4.4 mm'], ['角刃两侧沟槽', '宽 0.65 × 深 1.2 mm（y≥34.8，底 z=0）']],
    },
    pylon: {
      tag: '双肩拘束器', title: '双肩拘束器与肩鳍绿芯',
      desc: '把初号机高耸的肩拘束器浓缩成左右两片梯形肩鳍，与头部两侧后掠耳鳍、上冠连成紫甲剪影。每片肩鳍内部嵌一条荧光绿内芯顶甲（顶面高出正面 1.6mm），对应原作黑框绿芯的肩部块面。全部最高点低于 42mm，左右关于 x=20 严格镜像。',
      specs: [['肩鳍最高点', '41.15 mm（核心高 42 内）'], ['绿芯顶甲总高', '1.60 mm（高出正面）'], ['紫甲边框宽度', '≥1.0 mm 包围绿芯'], ['外伸越界', '0 mm（不外凸超出宽/高）']],
    },
    visor: {
      tag: '屏幕即目镜', title: '怒眉目镜框与战术视窗',
      desc: '原 25.5×14.1mm 屏幕窗被包装成初号机的战术目镜：外侧是八边倒角硬表面装甲框，上方两条荧光绿眉檐内低外高，压出下俯怒眉。绿檐最低点距屏幕顶边仍留 0.5mm 以上净距，贯通切削最后执行，绝不会遮挡屏幕发光区。',
      specs: [['屏幕贯通窗', '25.5 × 14.1 mm（A 原窗不动）'], ['外框宽 / 角切', '30.2 × 18.6 mm / 2.4 mm 切角'], ['怒眉绿檐厚度', '1.35–1.7 mm'], ['眉檐顶面高', '1.60 mm（Z_print 4.8 mm）']],
    },
    cheek: {
      tag: '侧面甲与浅刻', title: '绿色面颊与分件刻线',
      desc: '屏幕左右两侧向外翻出的紫色面颊甲嵌入两条荧光绿竖条，呼应初号机头部两侧绿色面甲；竖条与屏幕唇口之间切 0.76mm 宽纵向分件槽，让三层块面各自独立。所有刻线只切入 1.2mm 浮雕至 z=-0.65，不碰背板。',
      specs: [['绿面颊宽', '约 1.2 mm'], ['分件刻线宽 / 深', '0.76–0.96 / 0.55 mm'], ['刻线槽底位置', '局部 z = -0.65 mm'], ['正面新增通孔', '0 个']],
    },
    signal: {
      tag: 'AMS / 笔涂补色区', title: '橙色进气口信号分区',
      desc: '胸口两侧橙色进气口做成四边形斜切嵌块，顶面与 1.2mm 紫甲齐平，四周留 0.45mm 宽工艺沟槽（深至正面基准面 z=0）。AMS 四色导入时它们独立指定橙色；单喷头双色时自动并入紫甲，沟槽则帮你把橙色后补色圈在框内。',
      specs: [['单块尺寸', '约 6.8 × 2.55 mm（梯形）'], ['顶面高度', '1.20 mm（与紫甲齐平）'], ['周边工艺沟槽', '宽 0.45 × 深 1.2 mm（底 z=0）'], ['分件文件', 'stl/parts/signal.stl']],
    },
    core: {
      tag: '胸口视觉锚点', title: '红色核心、领甲与底部警示刻',
      desc: '下巴下方的 V 形胸甲正中嵌一颗 ⌀2.9mm 核心（默认 EVA 红），外圈切环形仪表座刻线，左右以荧光绿斜纹收束；再往下是下巴小 V 领甲，背板底部还有 0.45mm 深的警示斜纹与「EVA-01」浅刻字。',
      specs: [['核心中心 / 直径', '局部 (20, 9.35) / ⌀2.9 mm'], ['外圈仪表刻线', 'r 2.35–2.95 × 深 0.55 mm'], ['底刻字深度', '0.45 mm（槽底 z=+0.45）'], ['分件文件', 'stl/parts/core.stl']],
    },
    screw: {
      tag: '装配零容忍区', title: '四角合壳沉孔与 R2.5 禁布区',
      desc: `四角孔心、⌀2.3 通孔与 ⌀3.5×深 1.2 沉孔与 A 完全一致。所有正面浮雕额外避开半径 2.5mm 的圆形禁布区，确保沉孔外留有 0.75mm 宽的纯平面压环、螺丝刀不会被浮雕挡到；沉孔刀具从 z=-3 直切，连上方若有浮雕也不会残留遮挡。背坑前最小壁厚实测 ${minWall.toFixed(2)}mm。`,
      specs: [['孔心坐标（局部 XY）', '(3, 4.15) / (37, 4.15) / (3, 37.85) / (37, 37.85)'], ['通孔 / 沉孔', '⌀2.3 / ⌀3.5×深 1.2 mm'], ['浮雕禁布半径', '2.50 mm（外留 0.75mm 平环）'], ['背坑前最小壁厚', `${minWall.toFixed(2)} mm（A 原板 1.40）`]],
    },
  };
  return map[key] || map.horn;
}

function blueprintColors() {
  if (state.blueWire) return { body: 'none', trim: 'none', signal: 'none', core: 'none', stroke: '#2B1B45', paper: '#F5F3FA' };
  const isA = state.variant === 'a';
  return {
    body: isA ? '#26262A' : state.colors.body,
    trim: isA ? '#26262A' : state.colors.trim,
    signal: isA ? '#26262A' : state.colors.signal,
    core: isA ? '#26262A' : state.colors.core,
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
  const polyPts = (pts) => pts.map(([x, y]) => `${sx(x).toFixed(2)},${sy(y).toFixed(2)}`).join(' ');
  const pathLocal = (d, attrs) => `<path d="${d}" transform="matrix(-11,0,0,-11,540,518)" fill-rule="evenodd" ${attrs}/>`;
  const fillAttrs = (fill, stroke = c.stroke, sw = 1.3) => `fill="${fill}" stroke="${stroke}" stroke-width="${sw}" vector-effect="non-scaling-stroke"`;

  const line = (x1, y1, x2, y2, stroke = '#5E5472', dash = '') =>
    `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="1.2" ${dash ? `stroke-dasharray="${dash}"` : ''}/>`;

  let hitZones = '';
  const hit = (key, label, inner) =>
    `<g class="bp-hit" data-feature="${key}" tabindex="0" role="button" aria-label="${label}" style="pointer-events:all">${inner}</g>`;

  if (isA) {
    hitZones = [
      hit('flat', 'A 平板外廓说明', `<rect x="100" y="56" width="440" height="462" rx="44" class="hl" fill="transparent" stroke="transparent"/><rect x="180.5" y="198" width="279" height="154" fill="transparent" style="pointer-events:none"/>`),
      hit('screen', 'A 屏幕阶梯窗说明', `<rect x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('screw', 'A 四角沉孔说明', [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${3.3 * 11}" class="hl" fill="transparent" stroke="transparent"/>`).join('')),
    ].join('');
  } else {
    const bezOuter = 'M7.3,12.7 L32.7,12.7 L35.1,15.1 L35.1,28.9 L32.7,31.3 L7.3,31.3 L4.9,28.9 L4.9,15.1 Z';
    const winInner = 'M7.25,14.95 L32.75,14.95 L32.75,29.05 L7.25,29.05 Z';
    hitZones = [
      hit('horn', '中央独角说明', `<polygon points="${polyPts(P_HORN)}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('pylon', '双肩拘束器说明', `<polygon points="${polyPts(P_PYLON_L)}" class="hl" fill="transparent" stroke="transparent"/><polygon points="${polyPts(P_PYLON_R)}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('visor', '怒眉目镜框说明', `<path d="${bezOuter} ${winInner}" fill-rule="evenodd" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('cheek', '绿色面颊说明', `<polygon points="${polyPts(P_CHEEK_L)}" class="hl" fill="transparent" stroke="transparent"/><polygon points="${polyPts(P_CHEEK_R)}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('signal', '橙色进气口说明', `<polygon points="${polyPts(P_SIG_L)}" class="hl" fill="transparent" stroke="transparent"/><polygon points="${polyPts(P_SIG_R)}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('core', '红色核心与领甲说明', `<circle cx="${sx(20)}" cy="${sy(9.35)}" r="${3.5 * 11}" class="hl" fill="transparent" stroke="transparent"/><rect x="${sx(29)}" y="${sy(4.4)}" width="${14 * 11}" height="${3.5 * 11}" class="hl" fill="transparent" stroke="transparent"/>`),
      hit('screw', '四角沉孔禁布区说明', [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${3.2 * 11}" class="hl" fill="transparent" stroke="transparent"/>`).join('')),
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

      ${!isA ? `<text x="320" y="48" text-anchor="middle" font-size="10.5" fill="#5B3FA8">独角最高 y=41.25 ＜ 42.0</text>` : `<text x="320" y="48" text-anchor="middle" font-size="10.5" fill="#5B3FA8">R4 圆角 · 正面倒角 0.6</text>`}
      <rect x="230" y="356" width="180" height="19" rx="3" fill="rgba(241,238,248,0.92)"/>
      <text x="320" y="369.5" text-anchor="middle" font-size="10.5" fill="#4B3672">视窗 25.5 × 14.1（A 原窗）</text>
    </g>` : '';

  const zones = state.blueZones ? `
    <g pointer-events="none">
      ${[[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `
        ${isA ? '' : `<circle cx="${sx(x)}" cy="${sy(y)}" r="${2.5 * 11}" fill="rgba(242,138,30,0.08)" stroke="#D97706" stroke-width="1.2" stroke-dasharray="4 3"/>`}
        <circle cx="${sx(x)}" cy="${sy(y)}" r="${1.75 * 11}" fill="none" stroke="#334155" stroke-width="1.2"/>
      `).join('')}
      <rect x="${sx(31.45)}" y="${sy(34.2)}" width="${18.9 * 11}" height="${5 * 11}" fill="url(#bpHatch)" stroke="#D97706" stroke-width="1.2" stroke-dasharray="5 3"/>
      <g font-family="Microsoft YaHei, sans-serif" font-size="10" font-weight="700">
        <rect x="${sx(31.45) + 6}" y="${sy(34.2) + 6}" width="116" height="18" rx="3" fill="rgba(255,249,235,0.94)" stroke="#E5A445"/>
        <text x="${sx(31.45) + 12}" y="${sy(34.2) + 18.5}" font-size="9.5" fill="#9A5B0B">背坑 18.9×5 投影</text>
        ${[[9.25, 12.5], [34.45, 12.4], [9.65, 31.7], [34.65, 31.5]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="${0.9 * 11}" fill="none" stroke="#0E7490" stroke-width="1.2" stroke-dasharray="2 2"/>`).join('')}
      </g>
    </g>` : '';

  const bodyArt = isA
    ? `<rect x="100" y="56" width="440" height="462" rx="44" fill="#26262A" stroke="#1F1930" stroke-width="2"/>`
    : `
      <rect x="100" y="56" width="440" height="462" rx="44" fill="${c.body}" stroke="#241736" stroke-width="2"/>
      ${pathLocal(b.body, fillAttrs(c.body, c.stroke, 1.2))}
      ${pathLocal(b.trim, fillAttrs(c.trim, c.stroke, 1.1))}
      ${pathLocal(b.signal, fillAttrs(c.signal, c.stroke, 1.1))}
      ${pathLocal(b.core, fillAttrs(c.core, c.stroke, 1.1))}
      ${state.blueWire ? '' : `<text x="320" y="494" font-family="Cascadia Mono, Consolas, monospace" font-size="12" font-weight="700" fill="#3B2360" text-anchor="middle">EVA-01</text>`}
      <g transform="matrix(-11,0,0,-11,540,518)" fill="${state.blueWire ? 'none' : '#3B2360'}" stroke="${state.blueWire ? '#5B3FA8' : 'none'}" stroke-width="0.18" vector-effect="non-scaling-stroke">
        ${[8.0, 9.95, 11.9, 40 - 8.0, 40 - 9.95, 40 - 11.9].map((x) => `<polygon points="${x - 0.42},1.45 ${x + 0.42},1.45 ${x + 1.05},3.65 ${x + 0.21},3.65"/>`).join('')}
      </g>`;

  $('#blueprintMount').innerHTML = `
    <svg id="blueprintSvg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 590" role="img" aria-label="当前方案正视工程图">
      <defs>
        <marker id="bpArr" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,1 L8,4 L0,7 Z" fill="#5B3FA8"/></marker>
        <pattern id="bpHatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="rgba(242,138,30,0.10)"/><line x1="0" y1="0" x2="0" y2="8" stroke="#E59A2F" stroke-width="1.5" opacity="0.45"/></pattern>
        <style>
          .bp-hit { cursor: pointer; }
          .bp-hit .hl { transition: opacity 140ms ease-out; }
          .bp-hit:hover .hl { fill: rgba(142, 82, 222, 0.12); stroke: #7C3AED; stroke-width: 2.5; }
          .bp-hit.is-selected .hl { fill: rgba(255, 255, 255, 0.07); stroke: #E8472E; stroke-width: 3.4; }
          .bp-hit:focus-visible { outline: none; }
          .bp-hit:focus-visible .hl { fill: rgba(180, 242, 42, 0.22); stroke: #2E6B00; stroke-width: 3.5; }
        </style>
      </defs>
      <rect x="14" y="10" width="592" height="568" rx="6" fill="${c.paper}" stroke="#CFC6E2"/>
      <text x="28" y="31" font-family="Cascadia Mono, Consolas, monospace" font-size="11" font-weight="700" fill="#5E4C82">${isA ? 'FNFO-A-FP · BASELINE' : 'FNFO-E01-FP · STL SLICE z=-1.0/-1.4/-0.6'}</text>
      <text x="592" y="31" text-anchor="end" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#6B5C86">物理正视 · 非镜像</text>

      ${bodyArt}
      <rect x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" fill="#140D1F" stroke="#1E1630" stroke-width="2"/>
      ${screenDataUrl ? `<image id="bpScreenImage" href="${screenDataUrl}" x="${sx(32.75)}" y="${sy(29.05)}" width="${25.5 * 11}" height="${14.1 * 11}" preserveAspectRatio="none"/>` : ''}

      ${zones}
      ${dims}
      ${hitZones}
    </svg>`;

  $('#drawingCode').textContent = isA ? 'FNFO-A-FP · BASELINE' : 'FNFO-E01-FP · REV P0.1';
  $('#legendZoneItem').innerHTML = `<i class="lg-zone"></i>${isA ? '合壳沉孔 / 背坑投影' : '沉孔禁布 / 背坑投影'}`;
  $('#drawingNote').textContent = isA
    ? 'A 对照组：40×42 R4 平板、正面倒角 0.6mm、无正面浮雕与底部警示刻；图中虚线投影显示隐藏的四角沉孔、背坑与屏幕固定圆坑位置。'
    : '坐标说明：你正对面板时，模型局部 x 轴指向你的左侧（右手装配系）；全部装甲特征关于中线 x=20 对称。正面底部 0.45mm 浅刻警示纹与「EVA-01」字样按实际阅读方向标注。';
  $$('#blueLegend span').forEach((el, i) => { el.style.display = isA && i < 4 ? 'none' : ''; });
  renderFeatureButtons();
  updateFeatureInspector();
}

function renderSection() {
  const isCenter = state.section === 'center';
  $$('[data-section]').forEach((btn) => {
    const on = btn.dataset.section === state.section;
    btn.classList.toggle('is-active', on);
    btn.setAttribute('aria-pressed', String(on));
  });

  const sx = 8.4, sz = 14, X0 = 36, Y0 = 52;
  const X = (y) => X0 + y * sx;
  const Y = (z) => Y0 + z * sz;
  const d = isCenter ? BLUEPRINT_DATA.sectionCenter.d : BLUEPRINT_DATA.sectionSideTrim.bodyD;
  const trimD = isCenter ? '' : BLUEPRINT_DATA.sectionSideTrim.d;

  const hLine = (z, color, dash, label, dy = 3.5) => `<g>
    <line x1="30" y1="${Y(z)}" x2="420" y2="${Y(z)}" stroke="${color}" stroke-width="1" ${dash ? `stroke-dasharray="${dash}"` : ''} opacity="0.7"/>
    <text x="425" y="${Y(z) + dy}" font-size="11.5" font-family="Consolas, monospace" fill="${color}" font-weight="700">${label}</text>
  </g>`;

  $('#sectionMount').innerHTML = `
    <svg viewBox="0 0 500 188" role="img" aria-label="${isCenter ? '中央纵剖面' : '侧部纵剖面'} STL 截切图">
      <defs>
        <pattern id="secHatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#D97706" stroke-width="1.2" opacity="0.6"/></pattern>
      </defs>
      <rect x="4" y="4" width="492" height="180" rx="5" fill="#F4F1FA"/>
      <!-- 剖切实体：输入 (局部y, 局部z)，横向局部 y，纵向局部 z（正面负 z 在上，背面 z=3.2 贴床在下） -->
      <path d="${d}" transform="matrix(${sx},0,0,${sz},${X0},${Y0})" fill="#6E3EB0" fill-rule="evenodd" stroke="#2E1850" stroke-width="1.4" vector-effect="non-scaling-stroke"/>
      ${trimD ? `<path d="${trimD}" transform="matrix(${sx},0,0,${sz},${X0},${Y0})" fill="#A6E322" fill-rule="evenodd" stroke="#3F5E00" stroke-width="1" vector-effect="non-scaling-stroke"/>` : ''}
      ${isCenter ? `<rect x="${X(29.2)}" y="${Y(1.4)}" width="${5 * sx}" height="${1.8 * sz}" fill="url(#secHatch)" stroke="#B45309" stroke-width="1" stroke-dasharray="3 2"/>` : ''}
      <line x1="${X(14.95)}" y1="114" x2="${X(29.05)}" y2="114" stroke="#5B3FA8" stroke-width="1.2"/>
      <text x="${(X(14.95) + X(29.05)) / 2}" y="128" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" font-weight="700" fill="#4B3672">屏幕视窗 14.1 mm 贯通</text>
      <text x="${X(6.5)}" y="128" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#6B5C86">底侧 y=0</text>
      <text x="${X(35.5)}" y="128" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="10" fill="#6B5C86">顶侧 y=42</text>
      ${hLine(0, '#334155', '', 'z=0 正面')}
      ${hLine(-1.2, '#B4238A', '4 3', 'z=-1.2 换色')}
      ${isCenter ? '' : hLine(-1.6, '#5B8C00', '', 'z=-1.6 绿顶', -7)}
      ${hLine(3.2, '#334155', '', 'z=3.2 贴床')}
      <text x="28" y="148" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#4B3672">${isCenter ? 'X=19.72 中央剖：上方凸起为独角/核心浮雕，下方虚框为背部元件坑（坑底 z=1.4）' : 'X=9.50 侧剖：绿色块为 trim 顶甲（z=-1.6..-1.2），下方全部为紫甲实体承托'}</text>
      <text x="28" y="163" font-family="Microsoft YaHei, sans-serif" font-size="11" font-weight="700" fill="#9B1C7C">打印姿态：正面浮雕朝上，z=3.2 背面贴床 · 换色面 z=-1.2 对应 Z_print=4.4mm</text>
      <text x="28" y="177" font-family="Consolas, monospace" font-size="9" fill="#6B5C86">y scale 8.4 px/mm · z scale 14 px/mm（厚度方向放大 1.67×）</text>
    </svg>`;

  $('#sectionCaption').innerHTML = isCenter
    ? `图中上方为正面浮雕侧（局部 z&lt;0），下方为背面贴床面（z=3.2），与切片打印方向一致。紫红色虚线 <strong>z=-1.2</strong> 即单喷头双色换色平面（打印高度 Z=4.4mm）。`
    : `侧剖可见绿色顶甲（局部 z=-1.6..-1.2）完整贴在紫甲顶面上；换色面 z=-1.2（Z=4.4mm）下方全部为实心紫甲，无悬空。`;
}

// ---------- Three.js 三维场景 ----------
const three = {
  ready: false,
  renderer: null,
  scene: null,
  camera: null,
  controls: null,
  modelRoot: null,
  baseGroup: null,
  coverGroup: null,
  shimGroup: null,
  aShimMesh: null,
  shimAllMesh: null,
  partMeshes: {},
  caseMat: null,
  bodyMat: null,
  trimMat: null,
  signalMat: null,
  coreMat: null,
  aMat: null,
  texture: null,
  screenLight: null,
  cameraTween: null,
  explodeCurrent: 0,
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

// 屏幕四边形：front 相机（+Y 看向原点，Z 向上）下屏幕右方向为 -X，
// 因此画布左侧 (u=0) 放在 x1 端、画布右侧 (u=1) 放在 x0 端，保证文字正视不镜像。
function makeScreenGeometry() {
  const x0 = 7.25, x1 = 32.75, y0 = 14.95, y1 = 29.05, z = 0.35;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    x1, y1, z, x1, y0, z, x0, y0, z, x0, y1, z,
  ], 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([
    0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1,
  ], 3));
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
  // 三条柔光箱亮带
  ctx.fillStyle = '#FAF7FF';
  ctx.fillRect(80, 80, 220, 95);
  ctx.fillRect(560, 60, 300, 110);
  ctx.fillStyle = '#E8FFD0';
  ctx.fillRect(380, 130, 90, 60);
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
  const metal = !isA && !!SCHEMES[state.scheme]?.metal;
  const mode = isA ? 'mono' : state.colorMode;

  const cCase = isA ? '#ECE9E2' : state.colors.case;
  const cBody = isA ? '#26262A' : state.colors.body;
  const cTrim = mode === 'mono' ? cBody : state.colors.trim;
  const cSig = mode === 'ams' ? state.colors.signal : cBody;
  const cCore = mode === 'ams' ? state.colors.core : cBody;

  three.caseMat.color.set(cCase);
  three.caseMat.roughness = 0.62;
  three.caseMat.metalness = 0.02;
  three.caseMat.envMapIntensity = 0.22;
  three.caseMat.transparent = state.xray;
  three.caseMat.opacity = state.xray ? 0.2 : 1;
  three.caseMat.depthWrite = !state.xray;
  three.caseMat.needsUpdate = true;

  const bodyMat = three.bodyMat;
  bodyMat.color.set(cBody);
  bodyMat.metalness = metal ? 0.58 : 0.04;
  bodyMat.roughness = metal ? 0.27 : 0.48;
  bodyMat.envMapIntensity = metal ? 1.3 : 0.26;
  for (const [m, hex] of [[three.trimMat, cTrim], [three.signalMat, cSig], [three.coreMat, cCore]]) {
    m.color.set(hex);
    m.metalness = metal ? 0.58 : 0.04;
    m.roughness = metal ? 0.27 : 0.46;
    m.envMapIntensity = metal ? 1.3 : 0.26;
  }
  three.aMat.color.set('#26262A');
  three.aMat.roughness = 0.52;

  three.aShimMesh.visible = isA;
  three.shimAllMesh.visible = !isA && state.colorMode === 'mono';
  for (const m of Object.values(three.partMeshes)) m.visible = !isA && state.colorMode !== 'mono';

  const totalPartTris = ['body', 'trim', 'signal', 'core'].reduce((acc, k) => acc + (MESH_REPORT.meshes[k]?.triangles || 0), 0);
  $('#meshStats').textContent = isA
    ? `A 对照 · 三件 STL 装配`
    : state.colorMode === 'mono'
      ? `一体 STL display_shim.stl · ${(MESH_REPORT.meshes.all?.triangles || 0).toLocaleString()} 面`
      : `四色分区网格 · 共 ${totalPartTris.toLocaleString()} 面`;
}

function viewTargetPosition(name) {
  const base = {
    iso: new THREE.Vector3(-58, 116, 54),
    front: new THREE.Vector3(0, 124, 0.02),
    side: new THREE.Vector3(-124, 4, 2),
    back: new THREE.Vector3(0, -124, 0.02),
    top: new THREE.Vector3(0, -5, 130),
  }[name] || new THREE.Vector3(-58, 116, 54);
  const target = new THREE.Vector3(0, name === 'iso' ? 6 : 0, name === 'iso' ? -1 : 0);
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
      fromPos: three.camera.position.clone(),
      toPos: pos,
      fromTarget: three.controls.target.clone(),
      toTarget: target,
      start: performance.now(),
      duration: 260,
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
  renderer.domElement.setAttribute('aria-label', 'E-01 三维装配模型画布');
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

  scene.add(new THREE.HemisphereLight(0xEFE9FF, 0x2C213B, 0.9));
  const key = new THREE.DirectionalLight(0xFFF6EC, 1.7);
  key.position.set(-48, 96, 120);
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

  const caseMat = new THREE.MeshStandardMaterial({ color: 0x262330, roughness: 0.62, metalness: 0.02 });
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x6838A8, roughness: 0.48, metalness: 0.04 });
  const trimMat = new THREE.MeshStandardMaterial({ color: 0xA6E322, roughness: 0.45, metalness: 0.04 });
  const signalMat = new THREE.MeshStandardMaterial({ color: 0xF28A1E, roughness: 0.45, metalness: 0.04 });
  const coreMat = new THREE.MeshStandardMaterial({ color: 0xD9362B, roughness: 0.42, metalness: 0.04 });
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
  const signalMesh = new THREE.Mesh(geos.signal, signalMat);
  const coreMesh = new THREE.Mesh(geos.core, coreMat);

  const allMeshes = [baseMesh, coverMesh, aShimMesh, shimAllMesh, bodyMesh, trimMesh, signalMesh, coreMesh];
  for (const m of allMeshes) { m.castShadow = true; m.receiveShadow = true; }

  baseGroup.add(baseMesh);
  coverGroup.add(coverMesh);

  const texture = new THREE.CanvasTexture(screenTexCanvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const screenMesh = new THREE.Mesh(makeScreenGeometry(), new THREE.MeshBasicMaterial({ map: texture, toneMapped: false }));

  const screenLight = new THREE.PointLight(0xB4F22A, 1.3, 42, 2);
  screenLight.position.set(20, 22, -6.2);

  shimGroup.add(aShimMesh, shimAllMesh, bodyMesh, trimMesh, signalMesh, coreMesh, screenMesh, screenLight);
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
    ready: true, renderer, scene, camera, controls, modelRoot, baseGroup, coverGroup, shimGroup,
    aShimMesh, shimAllMesh, partMeshes: { body: bodyMesh, trim: trimMesh, signal: signalMesh, core: coreMesh },
    caseMat, bodyMat, trimMat, signalMat, coreMat, aMat, texture, screenLight,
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
  $('#stageKicker').textContent = isA ? 'A · BASELINE CONTROL' : 'E-01 · TEST TYPE-01';
  $('#stageTitle').textContent = isA ? 'A 原版基准（平板 + 原厂数据屏）' : '初号机拘束装甲';
  $('#envelopeText').textContent = isA ? 'A 基准包络 40 × 48 × 42 mm' : '含浮雕包络 40 × 49.6 × 42 mm（不越 40×42 核心）';
  $('#dimReliefChip').textContent = isA ? '正面浮雕 0 mm' : '浮雕 ≤ 1.6 mm';
  $('.stage-corner-note').textContent = isA ? 'A 底座 + A 上盖 + A 原版前面板' : 'A 底座 + A 上盖 + E-01 前面板';
  $('#fallbackImage').src = isA ? './assets/fallback-a.png' : './assets/fallback-e01.png';

  for (const part of ['Case', 'Body', 'Trim', 'Signal', 'Core']) {
    const input = $(`#color${part}`);
    input.disabled = isA;
  }
  $$('[data-color-mode]').forEach((b) => { b.disabled = isA; });
  $$('.scheme-btn').forEach((b) => { b.disabled = isA; });

  $('#schemeHint').textContent = isA ? 'A 原版对照' : (state.colorMode === 'ams' ? 'AMS 四色预览' : state.colorMode === 'duo' ? '单喷头一次换色' : '单色浮雕一体');
  $('#schemeNote').textContent = isA
    ? 'A 对照组固定为云朵白壳 + 哑光黑平板 + 原厂蓝白 fnOS 仪表盘；切回 E-01 可继续调色。'
    : state.colorMode === 'duo'
      ? `单喷头双色预览：橙进气口与红核心并入主甲色，只有荧光绿顶甲在第 23 层换色出现。当前主色 ${state.colors.body}。`
      : state.colorMode === 'mono'
        ? '单色一体打印预览：隐藏所有颜色分区材质，直接渲染一体 STL（display_shim.stl），只靠 0.45–0.55mm 深浅刻线与 1.2mm 浮雕阴影呈现装甲层次。'
        : (state.scheme === 'custom' ? '自定义配色已实时应用到 3D 各分件；屏幕保持初号机经典战术色以保证可读性。' : SCHEMES[state.scheme].note);

  for (const [part, id] of [['case', 'Case'], ['body', 'Body'], ['trim', 'Trim'], ['signal', 'Signal'], ['core', 'Core']]) {
    const hex = isA
      ? { case: '#ECE9E2', body: '#26262A', trim: '#26262A', signal: '#26262A', core: '#26262A' }[part]
      : state.colors[part];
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
  $$('[data-screen-page]').forEach((b) => {
    const on = Number(b.dataset.screenPage) === state.screenPage;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $$('.screen-card').forEach((card, idx) => card.classList.toggle('is-active', state.variant !== 'a' && idx === state.screenPage));
  $('#berserkBtn').classList.toggle('is-active', state.berserk);
  $('#berserkBtn').setAttribute('aria-pressed', String(state.berserk));
  $('#berserkBtn').textContent = state.berserk ? '解除暴走拘束' : '触发暴走';

  applyMaterials();
  renderScreenAndLab(true);
  updateBlueprintScreenOnly();
  renderHeroMini();
}

function setVariant(v) {
  state.variant = v;
  if (v === 'a') {
    state.berserk = false;
  } else if (state.feature === 'flat') {
    state.feature = 'horn';
  }
  syncVariantUI();
  renderBlueprint();
  renderSection();
}

function applyScheme(key) {
  const s = SCHEMES[key];
  if (!s) return;
  state.scheme = key;
  state.colors = { case: s.case, body: s.body, trim: s.trim, signal: s.signal, core: s.core };
  if (state.variant === 'a') state.variant = 'eva';
  syncVariantUI();
  renderBlueprint();
}

function setColorMode(mode) {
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

let blinkBtnTimer = 0;
let blinkStageTimer = 0;

function triggerBlink() {
  const btn = $('#blinkBtn');
  if (btn.disabled) return;
  if (state.screenPage !== 1) {
    state.screenPage = 1;
    if (state.variant === 'a') state.variant = 'eva';
    syncVariantUI();
  }
  state.manualBlinkUntil = performance.now() + 160;
  btn.disabled = true;
  btn.textContent = '闭眼 160ms…';
  clearTimeout(blinkBtnTimer);
  clearTimeout(blinkStageTimer);
  blinkStageTimer = setTimeout(() => {
    btn.textContent = '恢复凝视…';
    renderScreenAndLab(true);
  }, 170);
  blinkBtnTimer = setTimeout(() => {
    renderScreenAndLab(true);
    btn.disabled = false;
    btn.textContent = '让它眨眼';
  }, 420);
}

function toggleBerserk(force) {
  state.berserk = typeof force === 'boolean' ? force : !state.berserk;
  if (state.berserk && state.variant === 'a') state.variant = 'eva';
  syncVariantUI();
  showToast(state.berserk ? 'B-09 暴走拘束已解除：红眼点亮、警戒框闪烁（点击按钮可恢复）' : '已恢复拘束：面甲与屏幕回到常规配色');
}

// ---------- 下载 ----------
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
  clone.setAttribute('height', '1096');
  // 导出文件保留选中高亮即可直接阅读，不携带运行时交互样式歧义
  const src = `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(clone)}`;
  downloadBlob(new Blob([src], { type: 'image/svg+xml;charset=utf-8' }), state.variant === 'a' ? 'FNFO_A_front_blueprint.svg' : 'FNFO_E01_front_blueprint.svg');
  showToast('已导出当前正视工程图 SVG（内嵌当前屏幕画面）');
}

function downloadScreenPng() {
  const out = document.createElement('canvas');
  out.width = 640; out.height = 320;
  const ctx = out.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(tmp160, 0, 0, 640, 320);
  out.toBlob((blob) => {
    if (!blob) { showToast('PNG 导出失败，请重试'); return; }
    downloadBlob(blob, `${state.variant === 'a' ? 'A_stock_dash' : `E01_screen_P${state.screenPage}`}_160x80_x4.png`);
    showToast('已下载 160×80 像素画面的 4 倍最近邻 PNG（640×320）');
  }, 'image/png');
}

// ---------- 验证报告填充 ----------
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

  const names = { all: 'display_shim.stl（一体件）', body: 'body.stl（背板+紫甲）', trim: 'trim.stl（绿顶甲）', signal: 'signal.stl（橙进气）', core: 'core.stl（红核心）' };
  $('#meshTableBody').innerHTML = Object.entries(MESH_REPORT.meshes).map(([k, m]) =>
    `<tr><td>${names[k] || k}</td><td>${m.triangles.toLocaleString()}</td><td>${(m.volumeMm3 / 1000).toFixed(3)}</td></tr>`
  ).join('');

  const volCm3 = MESH_REPORT.meshes.all.volumeMm3 / 1000;
  $('#materialEstimate').textContent = `一体前面板净体积 ${volCm3.toFixed(2)} cm³ ≈ ${(volCm3 * 1.24).toFixed(1)} g PLA（未计填充/支撑差异）`;
  for (const [key, id] of [['body', 'volBody'], ['trim', 'volTrim'], ['signal', 'volSignal'], ['core', 'volCore']]) {
    const m = MESH_REPORT.meshes[key];
    $(`#${id}`).textContent = `${(m.volumeMm3 / 1000).toFixed(3)} cm³ · ${m.triangles} 面`;
  }
}

// ---------- 事件绑定 ----------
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

  // 键盘 3D 操作替代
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

  for (const [part, id] of [['case', 'Case'], ['body', 'Body'], ['trim', 'Trim'], ['signal', 'Signal'], ['core', 'Core']]) {
    $(`#color${id}`).addEventListener('input', (e) => {
      state.colors[part] = e.target.value.toUpperCase();
      state.scheme = 'custom';
      if (state.variant === 'a') state.variant = 'eva';
      if (state.colorMode !== 'ams') state.colorMode = 'ams';
      syncVariantUI();
      renderBlueprint();
    });
  }

  $$('[data-screen-page]').forEach((b) => b.addEventListener('click', () => {
    state.screenPage = Number(b.dataset.screenPage);
    if (state.variant === 'a') state.variant = 'eva';
    syncVariantUI();
  }));
  $('#blinkBtn').addEventListener('click', triggerBlink);
  $('#berserkBtn').addEventListener('click', () => toggleBerserk());

  $('#timerToggleBtn').addEventListener('click', () => {
    if (state.countdownSec <= 0) {
      state.countdownSec = 299;
      state.berserk = false;
      state.timerRunning = true;
    } else {
      state.timerRunning = !state.timerRunning;
    }
    if (state.timerRunning && state.screenPage !== 2) {
      state.screenPage = 2;
      if (state.variant === 'a') state.variant = 'eva';
    }
    syncVariantUI();
    if (state.timerRunning) showToast('内部电源倒计时已启动：面板上屏已切到「使徒警报」，归零将触发暴走');
  });
  $('#timerResetBtn').addEventListener('click', () => {
    state.timerRunning = false;
    state.countdownSec = 299;
    state.berserk = false;
    syncVariantUI();
    showToast('内部电源已重置为 04:59，并解除暴走状态');
  });
  $('#simLiveToggle').addEventListener('change', (e) => {
    state.simLive = e.target.checked;
    renderScreenAndLab(true);
    showToast(state.simLive ? '自动动画相位已开启（2.4s 眨眼 / 0.9s 呼吸灯）' : '自动动画相位已暂停，可用按钮手动眨眼或触发警报');
  });
  $('#downloadScreenPng').addEventListener('click', downloadScreenPng);

  $$('[data-load-page]').forEach((b) => b.addEventListener('click', () => {
    state.screenPage = Number(b.dataset.loadPage);
    if (state.variant === 'a') state.variant = 'eva';
    syncVariantUI();
    $('#workbench').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
    showToast(`已将 P${state.screenPage} 屏幕画面载入上方 3D 与主屏`);
  }));

  $('#blueDimsBtn').addEventListener('click', () => { state.blueDims = !state.blueDims; renderBlueprint(); syncBlueButtons(); });
  $('#blueZonesBtn').addEventListener('click', () => { state.blueZones = !state.blueZones; renderBlueprint(); syncBlueButtons(); });
  $('#blueWireBtn').addEventListener('click', () => { state.blueWire = !state.blueWire; renderBlueprint(); syncBlueButtons(); });
  $('#downloadBlueprintBtn').addEventListener('click', downloadBlueprintSvg);

  function syncBlueButtons() {
    for (const [id, on] of [['blueDimsBtn', state.blueDims], ['blueZonesBtn', state.blueZones], ['blueWireBtn', state.blueWire]]) {
      $(`#${id}`).classList.toggle('is-on', on);
      $(`#${id}`).setAttribute('aria-pressed', String(on));
    }
  }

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
    $('#duoPrintPanel').hidden = state.printTab !== 'duo';
    $('#amsPrintPanel').hidden = state.printTab !== 'ams';
  }));
  $('#previewPrintModeBtn').addEventListener('click', () => {
    setColorMode(state.printTab === 'ams' ? 'ams' : 'duo');
    $('#workbench').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
    showToast(`已在 3D 中应用「${state.printTab === 'ams' ? 'AMS 四色' : '单喷头双色'}」预览`);
  });

  $$('[data-section]').forEach((b) => b.addEventListener('click', () => { state.section = b.dataset.section; renderSection(); }));
}

// ---------- 初始化 ----------
function bootUI() {
  renderVerifyReport();
  renderBlueprint();
  renderSection();
  bindEvents();
  renderScreenAndLab(true);
  syncVariantUI();

  // 100ms 状态键轮询：相位或倒计时秒数变化时才重绘（与固件 animStateKey 思想一致）
  setInterval(() => {
    if (renderScreenAndLab(false)) updateBlueprintScreenOnly();
  }, 100);

  // 数据漂移（1.6s）与内部电源倒计时（1s）
  setInterval(() => {
    if (!state.simLive || document.hidden) return;
    const drift = (v, step, lo, hi) => Math.min(hi, Math.max(lo, Math.round(v + (Math.random() - 0.5) * step)));
    sim.cpu = drift(sim.cpu, 12, 4, 78);
    sim.mem = drift(sim.mem, 5, 24, 68);
  }, 1600);

  setInterval(() => {
    if (!state.timerRunning || document.hidden) return;
    state.countdownSec = Math.max(0, state.countdownSec - 1);
    if (state.countdownSec === 0) {
      state.timerRunning = false;
      state.berserk = true;
      syncVariantUI();
      showToast('00:00 内部电源耗尽 —— S² 觉醒！初号机进入暴走状态');
    } else {
      renderScreenAndLab(true);
      updateBlueprintScreenOnly();
    }
  }, 1000);

  // 几何网格加载与 3D 启动
  const files = {
    base: './stl/esp32c3_base.stl',
    cover: './stl/esp32c3_cover.stl',
    aShim: './stl/a_display_shim.stl',
    shimAll: './stl/display_shim.stl',
    body: './stl/parts/body.stl',
    trim: './stl/parts/trim.stl',
    signal: './stl/parts/signal.stl',
    core: './stl/parts/core.stl',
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
    ready,
    state,
    sim,
    MESH_REPORT,
    setVariant,
    setColorMode,
    applyScheme,
    setCameraView: (v, instant = true) => setCameraView(v, instant),
    setExplode,
    toggleBerserk,
    triggerBlink,
    renderScreenAndLab: () => renderScreenAndLab(true),
    screenAudit: () => lastRenderInfo ? {
      overlaps: lastRenderInfo.overlaps,
      missingChars: lastRenderInfo.missingChars,
      textCount: lastRenderInfo.textBoxes.length,
    } : null,
    rendererInfo: () => three.renderer ? {
      triangles: three.renderer.info.render.triangles,
      calls: three.renderer.info.render.calls,
      geometries: three.renderer.info.memory.geometries,
    } : null,
    debugScene: () => {
      if (!three.ready) return null;
      const box = (o) => { const b = new THREE.Box3().setFromObject(o); return { min: b.min.toArray().map(v => +v.toFixed(2)), max: b.max.toArray().map(v => +v.toFixed(2)) }; };
      return {
        camPos: three.camera.position.toArray(),
        camUp: three.camera.up.toArray(),
        target: three.controls.target.toArray(),
        baseBox: box(three.baseGroup),
        coverBox: box(three.coverGroup),
        shimBox: box(three.shimGroup),
        bodyBox: box(three.partMeshes.body),
        shimRot: [three.shimGroup.rotation.x, three.shimGroup.rotation.y, three.shimGroup.rotation.z],
        shimPos: three.shimGroup.position.toArray(),
        coverPos: three.coverGroup.position.toArray(),
        visibleParts: {
          aShim: three.aShimMesh.visible,
          shimAll: three.shimAllMesh.visible,
          body: three.partMeshes.body.visible,
          trim: three.partMeshes.trim.visible,
          signal: three.partMeshes.signal.visible,
          core: three.partMeshes.core.visible,
        },
        matHex: {
          case: '#' + three.caseMat.color.getHexString().toUpperCase(),
          body: '#' + three.bodyMat.color.getHexString().toUpperCase(),
          trim: '#' + three.trimMat.color.getHexString().toUpperCase(),
          signal: '#' + three.signalMat.color.getHexString().toUpperCase(),
          core: '#' + three.coreMat.color.getHexString().toUpperCase(),
        },
      };
    },
  };
}

bootUI();
