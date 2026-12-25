import * as THREE from 'three';
import { OrbitControls } from './vendor/OrbitControls.js';
import { renderD1Pixels, renderD2Pixels, drawPixelsToCanvas, D1_DEFAULTS, D2_DEFAULTS, D1_SLOT_LABELS, D2_SLOT_LABELS } from './screen-engine.js';

const SCHEMES = {
  cyan: {
    name: '经典蓝青', case: '#ECE9E2', body: '#23ADE5', trim: '#F7FBFF', accent: '#23ADE5',
    note: '白机身 + 蓝青电视面 + 白色饰圈顶面，最接近经典小电视识别色。',
  },
  pink: {
    name: '品牌粉', case: '#F1EFEA', body: '#FB7299', trim: '#FFF8FA', accent: '#FB7299',
    note: '柔白机身配高识别度粉色前面板；屏幕表情用深蓝眼睛压住甜度。',
  },
  night: {
    name: '暗夜霓虹', case: '#2B313B', body: '#202632', trim: '#FB7299', accent: '#23ADE5',
    note: '深灰机身与暗色面板，仅让顶部饰圈和天线帽变成亮粉色；适合深色桌面。',
  },
  cream: {
    name: '奶油复古', case: '#DED5C4', body: '#F3EFE6', trim: '#E76F51', accent: '#E76F51',
    note: '暖米机身、奶油面板与珊瑚色细饰圈，更偏家居摆件，弱化屏幕设备感。',
  },
};

const MODE_META = {
  a: { kicker: 'A · BASELINE CONTROL', title: 'A 原版前面板', code: 'FNFO-A-FP · BASELINE' },
  relief: { kicker: 'D1 · RELIEF TV', title: 'D1 内嵌小电视', code: 'FNFO-D1-FP · REV P0' },
  ears: { kicker: 'D2 · OUTLINE EARS', title: 'D2 外伸天线小电视', code: 'FNFO-D2-FP · REV P0' },
};

const state = {
  mode: 'relief',
  scheme: 'cyan',
  colors: { case: SCHEMES.cyan.case, body: SCHEMES.cyan.body, trim: SCHEMES.cyan.trim },
  colorMode: 'multi',
  screen: 'face',
  lastDScreen: 'face',
  cbore: false,
  xray: false,
  explode: false,
  autoRotate: false,
  dims: true,
  blueDims: true,
  zones: true,
  feature: 'frame',
  view: 'iso',
};

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

let screenDataUrl = '';
let toastTimer = 0;
function showToast(text) {
  const el = $('#toast');
  el.textContent = text;
  el.classList.add('is-visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-visible'), 2400);
}

function activeTrimColor() {
  return state.colorMode === 'mono' ? state.colors.body : state.colors.trim;
}

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function luminance(hex) {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// ---------- 屏幕画面 ----------
// 与官网 CaseViewer CASE_DEMO_SCREEN 一致的演示输入（ts=52560 → UTC+8 22:36）
const THEME_DEMO_STATE = { ip: '192.168.1.6', name: 'fnos', cpu: 23, mem: 41, cputemp: 45, ts: 52560 };
const baseScreenCanvas = document.createElement('canvas');
baseScreenCanvas.width = 640;
baseScreenCanvas.height = 354;
let blinkTimer = 0;
let blinking = false;

function rr(ctx, x, y, w, h, r, fill, stroke = null, lineWidth = 2) {
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lineWidth; ctx.stroke(); }
}

function drawFace(ctx, eyeClosed) {
  const bg = luminance(state.colors.body) < 0.12 ? '#FB7299' : state.colors.body;
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 640, 354);
  // 外沿一圈同色深边，形成屏幕里的“小电视机身”
  ctx.strokeStyle = 'rgba(12, 38, 56, 0.24)';
  ctx.lineWidth = 10;
  ctx.strokeRect(5, 5, 630, 344);
  rr(ctx, 40, 24, 560, 306, 48, '#F7FCFF');

  // 小天线符号放在内屏左上角，轻量点题
  ctx.strokeStyle = '#23ADE5';
  ctx.lineWidth = 5;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(72, 49); ctx.lineTo(61, 36);
  ctx.moveTo(72, 49); ctx.lineTo(84, 36);
  ctx.stroke();

  const eyeColor = '#172A40';
  if (eyeClosed) {
    rr(ctx, 198, 151, 48, 10, 5, eyeColor);
    rr(ctx, 394, 151, 48, 10, 5, eyeColor);
  } else {
    rr(ctx, 198, 105, 46, 92, 23, eyeColor);
    rr(ctx, 396, 105, 46, 92, 23, eyeColor);
    rr(ctx, 209, 116, 11, 24, 5.5, '#FFFFFF');
    rr(ctx, 407, 116, 11, 24, 5.5, '#FFFFFF');
  }

  ctx.fillStyle = '#FB7299';
  ctx.globalAlpha = 0.88;
  ctx.beginPath(); ctx.ellipse(154, 208, 30, 15, 0, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(486, 208, 30, 15, 0, 0, Math.PI * 2); ctx.fill();
  ctx.globalAlpha = 1;

  ctx.strokeStyle = eyeColor;
  ctx.lineWidth = 10;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.arc(320, 195, 36, Math.PI * 0.17, Math.PI * 0.83);
  ctx.stroke();
}

function drawSystem(ctx, accent) {
  ctx.fillStyle = '#050708';
  ctx.fillRect(0, 0, 640, 354);
  ctx.fillStyle = '#EEF6F8';
  ctx.font = '700 38px Consolas, monospace';
  ctx.textBaseline = 'top';
  ctx.fillText('CPU 23%', 30, 24);
  ctx.textAlign = 'right';
  ctx.fillText('内存 41%', 610, 24);
  ctx.textAlign = 'left';

  rr(ctx, 30, 78, 580, 10, 5, '#23313B');
  rr(ctx, 30, 78, 136, 10, 5, accent);
  rr(ctx, 30, 98, 580, 7, 3.5, '#1A252D');
  rr(ctx, 30, 98, 238, 7, 3.5, '#FB7299');

  ctx.textAlign = 'center';
  ctx.font = '700 72px Consolas, monospace';
  ctx.fillStyle = '#FFFFFF';
  ctx.fillText('192.168.1.6', 320, 142);
  ctx.font = '600 27px Consolas, monospace';
  ctx.fillStyle = accent;
  ctx.fillText('fnOS  ·  ONLINE', 320, 226);

  ctx.textAlign = 'left';
  ctx.font = '700 30px Consolas, monospace';
  ctx.fillStyle = '#DCE7EC';
  ctx.fillText('DESKTOP-E', 30, 296);
  ctx.textAlign = 'right';
  ctx.fillText('14:36', 610, 296);
  ctx.textAlign = 'left';
}

function drawDanmaku(ctx) {
  ctx.fillStyle = '#0C2233';
  ctx.fillRect(0, 0, 640, 354);
  ctx.fillStyle = 'rgba(35,173,229,0.14)';
  for (let i = 0; i < 9; i++) ctx.fillRect(i * 80, 0, 2, 354);

  const rows = [
    [28, 30, 360, '#23ADE5', '前排围观小电视 · fnOS 在线'],
    [168, 96, 410, '#FB7299', '233333  这个天线太可爱了'],
    [40, 164, 330, '#E9F7FC', 'CPU 23%  内存 41%'],
    [200, 232, 360, '#8DE1FF', '信号满格 · 弹幕发射中'],
  ];
  for (const [x, y, w, c, text] of rows) {
    rr(ctx, x, y, w, 46, 23, 'rgba(5,17,28,0.72)', c, 2);
    ctx.fillStyle = c;
    ctx.beginPath(); ctx.arc(x + 23, y + 23, 6, 0, Math.PI * 2); ctx.fill();
    ctx.font = '700 23px "Microsoft YaHei", sans-serif';
    ctx.fillText(text, x + 39, y + 12);
  }
}

function renderScreenCanvases() {
  const isThemeScreen = state.screen === 'theme' && state.mode !== 'a';
  const ctx = baseScreenCanvas.getContext('2d');
  if (isThemeScreen) {
    // D1（relief）→ 界面 6 d1，D2（ears）→ 界面 7 d2：直接画生产头文件机械生成场景的像素帧
    const isD2 = state.mode === 'ears';
    const r = isD2 ? renderD2Pixels({ state: THEME_DEMO_STATE }) : renderD1Pixels({ state: THEME_DEMO_STATE });
    drawPixelsToCanvas(r.pixels, baseScreenCanvas, r.hex.bg);
  } else if (state.screen === 'face') drawFace(ctx, blinking);
  else if (state.screen === 'system') drawSystem(ctx, state.colors.body === '#202632' ? '#23ADE5' : state.colors.body);
  else drawDanmaku(ctx);

  const mini = $('#miniScreen');
  const mctx = mini.getContext('2d');
  mctx.imageSmoothingEnabled = !isThemeScreen;
  mctx.clearRect(0, 0, mini.width, mini.height);
  mctx.drawImage(baseScreenCanvas, 0, 0, mini.width, mini.height);

  if (threeState.texture) {
    threeState.ctx.imageSmoothingEnabled = !isThemeScreen;
    threeState.ctx.drawImage(baseScreenCanvas, 0, 0, threeState.canvas.width, threeState.canvas.height);
    threeState.texture.needsUpdate = true;
  }
  screenDataUrl = baseScreenCanvas.toDataURL('image/png');
  renderBlueprint();
}

function triggerBlink() {
  clearInterval(blinkTimer);
  blinking = true;
  renderScreenCanvases();
  const btn = $('#blinkButton');
  btn.disabled = true;
  btn.textContent = '眨眼完成，正在恢复…';
  setTimeout(() => { blinking = false; renderScreenCanvases(); }, 170);
  setTimeout(() => {
    clearInterval(blinkTimer);
    blinking = true;
    renderScreenCanvases();
  }, 260);
  setTimeout(() => {
    blinking = false;
    renderScreenCanvases();
    btn.disabled = false;
    btn.textContent = '让它眨眼一次';
  }, 430);
}

// ---------- 正视缩略图与工程图 ----------
function miniFrontSVG(mode, colors) {
  const trim = state.colorMode === 'mono' ? colors.body : colors.trim;
  const sx = (x) => 110 + (x - 20) * 2.25;
  const sy = (y) => 151 - y * 2.25;
  const w = (v) => v * 2.25;
  const rx = (l, yBottom, width, height, r, fill, stroke = 'none', sw = 0, extra = '') =>
    `<rect x="${sx(l).toFixed(2)}" y="${sy(yBottom + height).toFixed(2)}" width="${w(width).toFixed(2)}" height="${w(height).toFixed(2)}" rx="${w(r).toFixed(2)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" ${extra}/>`;
  const circles = [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]].map(([x, y]) => `<circle cx="${sx(x)}" cy="${sy(y)}" r="2.6" fill="#273444"/>`).join('');
  let content = rx(0, 0, 40, 42, 4, mode === 'a' ? '#26262A' : colors.body, '#243244', 1.2);
  if (mode !== 'a') {
    content += `<g fill="none" stroke-linecap="round">
      <path d="M${sx(15.3)} ${sy(33.8)}L${sx(mode === 'ears' ? 10.6 : 11.5)} ${sy(mode === 'ears' ? 44.62 : 39.5)}M${sx(24.7)} ${sy(33.8)}L${sx(mode === 'ears' ? 29.4 : 28.5)} ${sy(mode === 'ears' ? 44.62 : 39.5)}" stroke="${colors.body}" stroke-width="5.5"/>
      <path d="M${sx(15.3)} ${sy(33.8)}L${sx(mode === 'ears' ? 10.6 : 11.5)} ${sy(mode === 'ears' ? 44.62 : 39.5)}M${sx(24.7)} ${sy(33.8)}L${sx(mode === 'ears' ? 29.4 : 28.5)} ${sy(mode === 'ears' ? 44.62 : 39.5)}" stroke="${trim}" stroke-width="3"/>
    </g>`;
    content += rx(8.2, 5.1, 6, 2.6, 1.1, colors.body, 'rgba(20,40,60,.3)', 1) + rx(25.8, 5.1, 6, 2.6, 1.1, colors.body, 'rgba(20,40,60,.3)', 1);
    content += rx(2.7, 7.4, 34.6, 29.2, 6.2, colors.body, trim, w(1.2));
    content += rx(3.9, 8.6, 32.2, 26.8, 5.0, colors.body, 'none', 0);
  }
  content += `<rect x="${sx(7.25)}" y="${sy(29.05)}" width="${w(25.5)}" height="${w(14.1)}" rx="2" fill="${mode === 'a' ? '#17324D' : colors.body === '#202632' ? '#FB7299' : colors.body}" stroke="#102536" stroke-width="1.2"/>`;
  if (mode !== 'a') {
    content += `<rect x="${sx(8.4)}" y="${sy(28)}" width="${w(23.2)}" height="${w(12)}" rx="4" fill="#F7FCFF"/>
      <rect x="${sx(13.8)}" y="${sy(23.8)}" width="4.5" height="11" rx="2.2" fill="#172A40"/>
      <rect x="${sx(23.8)}" y="${sy(23.8)}" width="4.5" height="11" rx="2.2" fill="#172A40"/>
      <circle cx="${sx(11.4)}" cy="${sy(19.6)}" r="2.5" fill="#FB7299"/><circle cx="${sx(28.6)}" cy="${sy(19.6)}" r="2.5" fill="#FB7299"/>
      <path d="M${sx(18.2)} ${sy(19.3)}Q${sx(20)} ${sy(17)} ${sx(21.8)} ${sy(19.3)}" fill="none" stroke="#172A40" stroke-width="1.7" stroke-linecap="round"/>`;
  }
  content += circles;
  return `<svg viewBox="0 0 220 172" role="img" aria-label="${MODE_META[mode].title}正视示意图">
    <line x1="30" y1="151" x2="190" y2="151" stroke="#AEB9C6" stroke-dasharray="3 3"/>
    ${content}
    <text x="110" y="168" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#526174">${mode === 'ears' ? 'CORE 40×42 · MAX H 46' : 'CORE 40×42 · MAX H 42'}</text>
  </svg>`;
}

function renderMiniCards() {
  $$('[data-mini-front]').forEach((host) => {
    const mode = host.dataset.miniFront;
    host.innerHTML = miniFrontSVG(mode, mode === 'a' ? { body: '#26262A', trim: '#F7FBFF' } : state.colors);
  });
}

function renderBlueprint() {
  const S = 9;
  const X = (x) => 88 + x * S;
  const Y = (y) => 488 - y * S;
  const W = (v) => v * S;
  const isA = state.mode === 'a';
  const body = isA ? '#26262A' : state.colors.body;
  const trim = isA ? body : activeTrimColor();
  const cb = state.cbore && !isA;
  const sel = state.feature;
  const selStroke = '#FB7299';

  const rrect = (x, yBottom, w, h, r, attrs = '') =>
    `<rect x="${X(x).toFixed(2)}" y="${Y(yBottom + h).toFixed(2)}" width="${W(w).toFixed(2)}" height="${W(h).toFixed(2)}" rx="${W(r).toFixed(2)}" ${attrs}/>`;
  const line = (x1, y1, x2, y2, attrs = '') => `<line x1="${x1.toFixed(2)}" y1="${y1.toFixed(2)}" x2="${x2.toFixed(2)}" y2="${y2.toFixed(2)}" ${attrs}/>`;

  const badge = (n, lx, ly) => {
    const active = sel === ({ 1: 'frame', 2: 'antenna', 3: 'chin', 4: 'screen', 5: 'screw' })[n];
    return `<g pointer-events="none"><circle cx="${X(lx)}" cy="${Y(ly)}" r="11" fill="${active ? selStroke : '#172A40'}" stroke="#fff" stroke-width="2.5"/><text x="${X(lx)}" y="${Y(ly) + 4}" text-anchor="middle" font-size="11" font-weight="800" fill="#fff" font-family="Consolas, sans-serif">${n}</text></g>`;
  };

  const dimH = (x1, x2, ySvg, label, extY) => state.blueDims ? `<g class="bp-dim">
    ${line(x1, extY, x1, ySvg + 5, 'stroke="#6D7E91" stroke-width="1"')}
    ${line(x2, extY, x2, ySvg + 5, 'stroke="#6D7E91" stroke-width="1"')}
    ${line(x1, ySvg, x2, ySvg, 'stroke="#2B6073" stroke-width="1.3" marker-start="url(#dimArrow)" marker-end="url(#dimArrow)"')}
    <rect x="${(x1 + x2) / 2 - 58}" y="${ySvg - 11}" width="116" height="22" rx="4" fill="#F9FCFE"/>
    <text x="${(x1 + x2) / 2}" y="${ySvg + 4}" text-anchor="middle" font-family="Cascadia Mono, Consolas, monospace" font-size="11" font-weight="700" fill="#16576D">${label}</text>
  </g>` : '';

  const dimV = (y1, y2, xSvg, label, extX) => state.blueDims ? `<g class="bp-dim">
    ${line(extX, y1, xSvg - 5, y1, 'stroke="#6D7E91" stroke-width="1"')}
    ${line(extX, y2, xSvg - 5, y2, 'stroke="#6D7E91" stroke-width="1"')}
    ${line(xSvg, y1, xSvg, y2, 'stroke="#2B6073" stroke-width="1.3" marker-start="url(#dimArrow)" marker-end="url(#dimArrow)"')}
    <g transform="translate(${xSvg + 17} ${(y1 + y2) / 2}) rotate(-90)"><rect x="-48" y="-11" width="96" height="22" rx="4" fill="#F9FCFE"/><text x="0" y="4" text-anchor="middle" font-family="Cascadia Mono, Consolas, monospace" font-size="11" font-weight="700" fill="#16576D">${label}</text></g>
  </g>` : '';

  let antennaGroup = '';
  if (!isA) {
    const endL = state.mode === 'ears' ? [10.6, 44.62] : [11.5, 39.5];
    const endR = state.mode === 'ears' ? [29.4, 44.62] : [28.5, 39.5];
    const bodyW = W(state.mode === 'ears' ? 2.16 : 1.9);
    const capW = W(state.mode === 'ears' ? 1.56 : 1.32);
    const tipR = W(state.mode === 'ears' ? 1.38 : 1.32);
    const capTip = W(state.mode === 'ears' ? 1.12 : 1.06);
    antennaGroup = `<g class="bp-clickable" data-feature="antenna" tabindex="0" role="button" aria-label="查看 V 形天线说明">
      ${sel === 'antenna' ? `<path d="M${X(15.3)} ${Y(33.8)}L${X(endL[0])} ${Y(endL[1])}M${X(24.7)} ${Y(33.8)}L${X(endR[0])} ${Y(endR[1])}" stroke="${selStroke}" stroke-width="${bodyW + 14}" stroke-linecap="round" opacity="0.25" fill="none"/>` : ''}
      <path d="M${X(15.3)} ${Y(33.8)}L${X(endL[0])} ${Y(endL[1])}M${X(24.7)} ${Y(33.8)}L${X(endR[0])} ${Y(endR[1])}" stroke="${body}" stroke-width="${bodyW}" stroke-linecap="round" fill="none"/>
      <circle cx="${X(endL[0])}" cy="${Y(endL[1])}" r="${tipR}" fill="${body}"/><circle cx="${X(endR[0])}" cy="${Y(endR[1])}" r="${tipR}" fill="${body}"/>
      <path d="M${X(15.3)} ${Y(33.8)}L${X(endL[0])} ${Y(endL[1])}M${X(24.7)} ${Y(33.8)}L${X(endR[0])} ${Y(endR[1])}" stroke="${trim}" stroke-width="${capW}" stroke-linecap="round" fill="none"/>
      <circle cx="${X(endL[0])}" cy="${Y(endL[1])}" r="${capTip}" fill="${trim}"/><circle cx="${X(endR[0])}" cy="${Y(endR[1])}" r="${capTip}" fill="${trim}"/>
      <title>V 形天线：点击查看说明</title>
    </g>`;
  }

  const absRR = (x, yb, w, h, r) => {
    const l = X(x), rr0 = X(x + w), t = Y(yb + h), b = Y(yb), q = W(r);
    return `M${l + q} ${t}H${rr0 - q}A${q} ${q} 0 0 1 ${rr0} ${t + q}V${b - q}A${q} ${q} 0 0 1 ${rr0 - q} ${b}H${l + q}A${q} ${q} 0 0 1 ${l} ${b - q}V${t + q}A${q} ${q} 0 0 1 ${l + q} ${t}Z`;
  };
  const tvGroup = !isA ? `<g class="bp-clickable" data-feature="frame" tabindex="0" role="button" aria-label="查看小电视圆角框说明">
      ${rrect(2.7, 7.4, 34.6, 29.2, 6.2, `fill="${body}" stroke="${sel === 'frame' ? selStroke : 'rgba(20,45,65,0.35)'}" stroke-width="${sel === 'frame' ? 4 : 1.4}"`)}
      <path fill-rule="evenodd" fill="${trim}" d="${absRR(2.7, 7.4, 34.6, 29.2, 6.2)} ${absRR(3.9, 8.6, 32.2, 26.8, 5.0)}"/>
    </g>` : '';

  const feetGroup = !isA ? `<g class="bp-clickable" data-feature="chin" tabindex="0" role="button" aria-label="查看下巴与短脚说明">
      ${rrect(8.2, 5.1, 6, 2.6, 1.1, `fill="${body}" stroke="rgba(20,45,65,.35)" stroke-width="1"`)}
      ${rrect(25.8, 5.1, 6, 2.6, 1.1, `fill="${body}" stroke="rgba(20,45,65,.35)" stroke-width="1"`)}
      ${rrect(12.13, 10.88, 4.14, 0.84, 0.42, 'fill="rgba(15,40,58,0.32)"')}
      ${rrect(23.73, 10.88, 4.14, 0.84, 0.42, 'fill="rgba(15,40,58,0.32)"')}
      <circle cx="${X(20)}" cy="${Y(11.3)}" r="${W(0.8)}" fill="rgba(15,40,58,0.4)"/>
      ${sel === 'chin' ? rrect(7.7, 4.7, 24.6, 9.6, 2, `fill="none" stroke="${selStroke}" stroke-width="3" stroke-dasharray="5 4"`) : ''}
    </g>` : '';

  const screenGroup = `<g class="bp-clickable" data-feature="screen" tabindex="0" role="button" aria-label="查看屏幕阶梯窗说明">
    <rect x="${X(7.25)}" y="${Y(29.05)}" width="${W(25.5)}" height="${W(14.1)}" fill="#10293B" stroke="${sel === 'screen' ? selStroke : '#152E3F'}" stroke-width="${sel === 'screen' ? 4 : 1.6}"/>
    ${screenDataUrl ? `<image href="${screenDataUrl}" x="${X(7.25)}" y="${Y(29.05)}" width="${W(25.5)}" height="${W(14.1)}" preserveAspectRatio="none" pointer-events="none"/>` : ''}
  </g>`;

  const screwCoords = [[3, 4.15], [37, 4.15], [3, 37.85], [37, 37.85]];
  const screwGroup = `<g class="bp-clickable" data-feature="screw" tabindex="0" role="button" aria-label="查看四角合壳锁孔说明">
    ${screwCoords.map(([x, y]) => `${cb ? `<circle cx="${X(x)}" cy="${Y(y)}" r="${W(2)}" fill="${body}" stroke="#415266" stroke-width="1.2"/>` : ''}<circle cx="${X(x)}" cy="${Y(y)}" r="${W(1.15)}" fill="#F7FAFC" stroke="#29394D" stroke-width="1.5"/>${sel === 'screw' ? `<circle cx="${X(x)}" cy="${Y(y)}" r="${W(3)}" fill="none" stroke="${selStroke}" stroke-width="2.5"/>` : ''}`).join('')}
  </g>`;

  const zones = state.zones ? `<g pointer-events="none">
    <rect x="${X(12.55)}" y="${Y(34.2)}" width="${W(18.9)}" height="${W(5)}" fill="url(#keepoutHatch)" stroke="#D88922" stroke-width="1.2" stroke-dasharray="4 3"/>
    <rect x="${X(12.55) + 8}" y="${Y(34.2) - 22}" width="152" height="18" rx="3" fill="#FFF8EA" opacity="0.95"/>
    <text x="${X(12.55) + 14}" y="${Y(34.2) - 9}" font-size="10" font-family="Microsoft YaHei, sans-serif" font-weight="700" fill="#9A5C0C">背部元件坑投影（非贯通）</text>
    ${screwCoords.map(([x, y]) => `<circle cx="${X(x)}" cy="${Y(y)}" r="${W(3.2)}" fill="rgba(251,114,153,0.08)" stroke="#E76A8E" stroke-width="1.2" stroke-dasharray="3 3"/>`).join('')}
  </g>` : '';

  const svg = `<svg id="blueprintSvg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 560" role="img" aria-label="当前方案正视工程图">
    <defs>
      <marker id="dimArrow" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 1L8 4L0 7Z" fill="#2B6073"/></marker>
      <pattern id="keepoutHatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="rgba(255,190,80,0.13)"/><line x1="0" y1="0" x2="0" y2="7" stroke="#E9A33B" stroke-width="1.5" opacity="0.45"/></pattern>
      <filter id="softDrop" x="-10%" y="-10%" width="120%" height="125%"><feDropShadow dx="0" dy="4" stdDeviation="4" flood-color="#263B53" flood-opacity="0.14"/></filter>
      <style>.bp-clickable{cursor:pointer;outline:none}.bp-clickable:focus-visible{filter:drop-shadow(0 0 4px #23ADE5)}text{user-select:none}</style>
    </defs>
    <rect x="20" y="18" width="560" height="522" rx="10" fill="#F9FCFE" fill-opacity="0.86" stroke="#CBD6E2"/>
    <text x="36" y="42" font-family="Cascadia Mono, Consolas, monospace" font-size="11" font-weight="700" fill="#536477">${MODE_META[state.mode].code}</text>
    <text x="562" y="42" text-anchor="end" font-family="Microsoft YaHei, sans-serif" font-size="11" fill="#536477">局部 XY 正视 · 比例一致</text>
    <line x1="36" y1="49" x2="564" y2="49" stroke="#D6E0EA"/>

    <g filter="url(#softDrop)">${rrect(0, 0, 40, 42, 4, `fill="${body}" stroke="#243548" stroke-width="1.8"`)}</g>
    ${isA ? '<text x="' + (X(20)) + '" y="' + (Y(9)) + '" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="12" fill="#B8C2CE">A 原版正面 · 无凸起浮雕</text>' : ''}
    ${feetGroup}
    ${antennaGroup}
    ${tvGroup}
    ${zones}
    ${screenGroup}
    ${screwGroup}

    ${badge(5, 40.8, 38.6)}
    ${!isA ? badge(2, state.mode === 'ears' ? 32.8 : 31.2, state.mode === 'ears' ? 44.6 : 40.2) + badge(1, 35.5, 9.5) + badge(3, 31.8, 11.3) : ''}
    ${badge(4, 33.7, 28.3)}

    ${dimH(X(0), X(40), 527, '40.0 mm', Y(0))}
    ${dimV(Y(42), Y(0), 505, '42.0 mm', X(40))}
    ${!isA && state.mode === 'ears' ? dimV(Y(46), Y(42), 58, '+4.0 mm', X(10)) : ''}
    ${!isA && state.mode !== 'ears' && state.blueDims ? `<text x="${X(20)}" y="${Y(43.3)}" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-size="11" font-weight="700" fill="#16576D">内嵌天线最高点 40.82 mm ＜ 42.0 mm</text>` : ''}
    ${state.blueDims ? `<g><line x1="${X(7.25)}" y1="${Y(14.95) + 13}" x2="${X(32.75)}" y2="${Y(14.95) + 13}" stroke="#FB7299" stroke-width="1.5"/><text x="${X(20)}" y="${Y(14.95) + 27}" text-anchor="middle" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="#C83F69">窗口 25.5 × 14.1</text></g>` : ''}
    ${cb && state.blueDims ? `<text x="${X(20)}" y="515" text-anchor="middle" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#A63658">角孔含 ⌀4.0 沉孔（试验开关）</text>` : ''}
  </svg>`;

  $('#blueprintMount').innerHTML = svg;
  $('#drawingCode').textContent = MODE_META[state.mode].code;
  $('.legend-body').style.background = body;
  $('.legend-trim').style.background = trim;
  renderFeatureInspector();
}

function featureData(key) {
  const isA = state.mode === 'a';
  const cb = state.cbore && !isA;
  if (key === 'antenna') {
    if (isA) return { tag: '对照组特征', title: 'A 原版没有天线', desc: 'A 保持一块干净的 R4 圆角平板。切回 D1 或 D2 可查看天线浮雕与外伸轮廓的差别。', specs: [['A 正面最高浮雕', '0 mm'], ['核心外廓', '40 × 42 mm']] };
    if (state.mode === 'ears') return {
      tag: 'D2 剪影强化', title: '外伸短粗 V 天线',
      desc: '天线越过 A 顶边 4.0 mm，但仍与前面板在同一个 XY 平面、同一套板厚内成形。背面贴床打印时没有悬空段，也不需要支撑。白色顶端帽由第 23–24 层换色生成。',
      specs: [['最高点（局部 Y）', '46.00 mm（+4.00）'], ['杆宽 / 端帽直径', '2.16 / 2.76 mm'], ['分色顶帽宽度', '1.56 mm（帽径 2.24）'], ['支撑需求', '无（平面一体成形）']],
    };
    return {
      tag: 'D1 推荐首打', title: '内嵌浮雕 V 天线',
      desc: '两根短 V 天线收在 42 mm 核心高度之内，靠 1.2 mm 主体杆高与顶部 0.4 mm 异色帽形成剪影。既保留小电视的天线特征，也不改变 A 的顶部占地和叠放空间。',
      specs: [['最高点（局部 Y）', '40.82 mm（＜42）'], ['杆宽 / 端帽直径', '1.90 / 2.64 mm'], ['主体杆顶高', '距原正面 1.20 mm'], ['换色顶帽高度', '0.40 mm（2 层）']],
    };
  }
  if (key === 'frame') return isA ? {
    tag: '结构继承', title: 'A 平板与 R4 外角',
    desc: 'A 只做 40 × 42 R4 外轮廓与 0.6 mm 边缘倒角，正面没有额外凸起。D 保留整块背板，是为了与 A 上盖前缘、R4 转角和四角螺丝孔连续衔接。',
    specs: [['核心尺寸', '40 × 42 × 3.2 mm'], ['四角圆角', 'R4'], ['正边倒角', '0.6 mm']],
  } : {
    tag: '外观主特征', title: '小电视圆角框',
    desc: '以原屏幕中心 (20, 22) 为中心做圆角矩形机身浮雕，上方容纳天线、下方形成略厚的电视下巴。四角合壳孔落在圆角框外侧的四个“安装耳区”，不被饰圈压住。',
    specs: [['机身外轮廓', '34.6 × 29.2 mm'], ['机身外圆角', 'R6.2 mm'], ['饰圈内轮廓', '32.2 × 26.8 mm（R5）'], ['机身浮雕 / 顶面总高', '0.85 / 1.60 mm']],
  };
  if (key === 'chin') return isA ? {
    tag: '原版留白', title: '下方留白',
    desc: 'A 的屏幕下方只保留平整面板。D 在此加入两只短脚浮雕与非贯通浅装饰，不新增通孔。',
    specs: [['新增通孔', '0 个'], ['底部支承面', '保持 A 原样']],
  } : {
    tag: '轻量化点缀', title: '下巴细节与短脚',
    desc: '两只 6.0 × 2.6 mm 短脚只做正面浮雕，不向下伸出 Z=0，因此不改变 A 底座的落地范围。下巴三条浅槽均不贯通，避免给屏幕和杜邦线后方增加孔洞。',
    specs: [['单脚尺寸', '6.0 × 2.6 mm，R1.1'], ['脚中心 X', '11.2 / 28.8 mm'], ['两侧浅槽', '长约 4.14 × 0.84 mm，深 0.45'], ['中间圆点', '⌀1.6 × 深 0.6（盲坑）']],
  };
  if (key === 'screen') return {
    tag: '严格不动', title: 'A 原屏幕阶梯窗',
    desc: '透视开口与背部屏幕固定几何完全复制 A。只在外圈叠加 0.85 mm 机身浮雕和分色饰圈，屏幕仍以原方式从背面用 4 颗 M2×3 固定。',
    specs: [['正视开口范围 X', '7.25 → 32.75（25.5）'], ['正视开口范围 Y', '14.95 → 29.05（14.10）'], ['屏幕圆坑', '4 × ⌀1.8 × 深 1.0'], ['背部元件坑', '18.9 × 5.0 × 深 1.8（位置不动）']],
  };
  return {
    tag: cb ? '试验性改动' : '严格对齐 A', title: cb ? '带浅沉孔的四角锁孔' : 'A 原四角合壳锁孔',
    desc: cb
      ? '孔心与通孔直径完全不变，只把正面入口扩成 ⌀4.0 × 1.2 浅沉孔以藏螺丝头。副作用是螺丝座向内移动，M2×8 尾端会更深入内腔，所以默认关闭、必须试装确认。'
      : '孔心 (3 / 37, 4.15 / 37.85) 与 ⌀2.3 直径完全沿用 A，合壳方式和螺丝咬合位置不变。圆角小电视框在孔位处向内收圆，避开四个安装区。',
    specs: [['孔心坐标', 'X = 3 / 37；Y = 4.15 / 37.85'], ['通孔', '4 × ⌀2.3 mm'], ['沉孔（当前）', cb ? '4 × ⌀4.0 × 深 1.2' : '关闭（与 A 一致）'], ['沉孔旁最小外壁', cb ? '约 1.0 mm（待试打）' : '—']],
  };
}

function renderFeatureInspector() {
  const d = featureData(state.feature);
  $('#featureTag').textContent = d.tag;
  $('#featureTitle').textContent = d.title;
  $('#featureDesc').textContent = d.desc;
  $('#featureSpecs').innerHTML = d.specs.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  $$('#featureButtons button').forEach((b) => {
    const on = b.dataset.feature === state.feature;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
}

// ---------- Three.js 三维装配 ----------
const threeState = {
  ready: false,
  canvas: document.createElement('canvas'),
  ctx: null,
  texture: null,
  renderer: null,
  scene: null,
  camera: null,
  controls: null,
  geometries: {},
  bodyMesh: null,
  trimMesh: null,
  coverGroup: null,
  baseGroup: null,
  shimGroup: null,
  caseMat: null,
  bodyMat: null,
  trimMat: null,
  cameraTween: null,
  viewScale: 1,
};
threeState.canvas.width = 640;
threeState.canvas.height = 354;
threeState.ctx = threeState.canvas.getContext('2d');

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
    // A 版 cover STL 的头部法线全为 0；统一按右手绕序计算外法线。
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

function makeScreenMesh(zLocal) {
  const x0 = 7.25, x1 = 32.75, y0 = 14.95, y1 = 29.05;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    x0, y1, zLocal, x1, y1, zLocal, x1, y0, zLocal, x0, y0, zLocal,
  ], 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([
    0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1,
  ], 3));
  // 正面相机位于 +Y 看向 -Y（up=+Z）时屏幕右方向为世界 -X，而本网格 u=1 顶点在较大局部 x；
  // 翻转 U 映射使贴图左缘落在观者左侧，避免 3D 屏幕文字左右镜像（不改变正面绕序与法线）。
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([1, 1, 0, 1, 0, 0, 1, 0], 2));
  geo.setIndex([0, 1, 2, 0, 2, 3]);
  return geo;
}

function applyMaterialColors() {
  if (!threeState.bodyMat) return;
  const isA = state.mode === 'a';
  const caseHex = isA ? '#ECE9E2' : state.colors.case;
  const bodyHex = isA ? '#26262A' : state.colors.body;
  const trimHex = isA ? bodyHex : activeTrimColor();
  threeState.caseMat.color.set(caseHex);
  threeState.bodyMat.color.set(bodyHex);
  threeState.trimMat.color.set(trimHex);
  threeState.caseMat.transparent = state.xray;
  threeState.caseMat.opacity = state.xray ? 0.23 : 1;
  threeState.caseMat.depthWrite = !state.xray;
  threeState.caseMat.needsUpdate = true;
}

function updateBodyGeometry() {
  if (!threeState.bodyMesh || !threeState.ready) return;
  const key = state.mode === 'a'
    ? 'a_shim'
    : state.mode === 'ears'
      ? (state.cbore ? 'D_body_ears_cb' : 'D_body_ears')
      : (state.cbore ? 'D_body_relief_cb' : 'D_body_relief');
  threeState.bodyMesh.geometry = threeState.geometries[key];
  threeState.trimMesh.visible = state.mode !== 'a';
  applyMaterialColors();
  const tris = (threeState.bodyMesh.geometry.getAttribute('position').count / 3).toLocaleString();
  $('#meshStats').textContent = `前面板 ${tris} 面 · 装配三件`;
}

function viewTargetPosition(name) {
  const pos = {
    iso: new THREE.Vector3(-57, 112, 50),
    front: new THREE.Vector3(0, 116, 0.01),
    side: new THREE.Vector3(-118, 0, 0.01),
    back: new THREE.Vector3(0, -116, 0.01),
  }[name] || new THREE.Vector3(-54, 104, 46);
  const target = new THREE.Vector3(0, name === 'iso' ? 4 : 0, name === 'iso' ? -0.5 : 0);
  if (pos.clone().sub(target).length() > 0) {
    const explodeFactor = state.explode ? 1.34 : 1;
    const factor = Math.max(1, (1.34 / Math.max(0.45, threeState.viewScale)) ** 0.68) * explodeFactor;
    pos.sub(target).multiplyScalar(factor).add(target);
  }
  return { pos, target };
}

function setCameraView(name, instant = false) {
  state.view = name;
  $$('[data-view]').forEach((b) => {
    const on = b.dataset.view === name;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  if (!threeState.camera) return;
  const { pos, target } = viewTargetPosition(name);
  if (instant || reducedMotion) {
    threeState.camera.position.copy(pos);
    threeState.controls.target.copy(target);
    threeState.controls.update();
    threeState.cameraTween = null;
  } else {
    threeState.cameraTween = {
      fromPos: threeState.camera.position.clone(),
      toPos: pos,
      fromTarget: threeState.controls.target.clone(),
      toTarget: target,
      start: performance.now(),
      duration: 270,
    };
  }
}

function initThree(geometries) {
  const host = $('#canvasHost');
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.setClearColor(0x000000, 0);
  renderer.domElement.className = 'webgl-canvas';
  renderer.domElement.setAttribute('aria-label', '可拖拽旋转的 D 版小电视外壳三维预览');
  host.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(31, 4 / 3, 1, 900);
  camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 58;
  controls.maxDistance = 320;
  controls.autoRotateSpeed = 1.25;
  controls.addEventListener('start', () => {
    threeState.cameraTween = null;
    state.view = 'custom';
    $$('[data-view]').forEach((b) => { b.classList.remove('is-active'); b.setAttribute('aria-pressed', 'false'); });
  });

  scene.add(new THREE.HemisphereLight(0xFFFFFF, 0x7B8798, 1.85));
  const key = new THREE.DirectionalLight(0xFFFDF8, 2.35);
  key.position.set(-45, 95, 120);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = -58; key.shadow.camera.right = 58;
  key.shadow.camera.top = 58; key.shadow.camera.bottom = -58;
  key.shadow.camera.near = 20; key.shadow.camera.far = 260;
  key.shadow.bias = -0.0006;
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xBDEFFF, 1.05);
  fill.position.set(90, 35, 30);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0xFFFFFF, 1.2);
  rim.position.set(15, -95, 85);
  scene.add(rim);

  const caseMat = new THREE.MeshStandardMaterial({ color: 0xECE9E2, roughness: 0.58, metalness: 0.0 });
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x23ADE5, roughness: 0.47, metalness: 0.0 });
  const trimMat = new THREE.MeshStandardMaterial({ color: 0xF7FBFF, roughness: 0.42, metalness: 0.0 });

  const modelRoot = new THREE.Group();
  modelRoot.position.set(-20, -24, -21);
  scene.add(modelRoot);

  const baseGroup = new THREE.Group();
  const coverGroup = new THREE.Group();
  const shimGroup = new THREE.Group();
  shimGroup.position.set(0, 48, 0);
  shimGroup.rotation.x = Math.PI / 2;

  const baseMesh = new THREE.Mesh(geometries.base, caseMat);
  const coverMesh = new THREE.Mesh(geometries.cover, caseMat);
  const bodyMesh = new THREE.Mesh(geometries.D_body_relief, bodyMat);
  const trimMesh = new THREE.Mesh(geometries.D_trim, trimMat);
  for (const m of [baseMesh, coverMesh, bodyMesh, trimMesh]) { m.castShadow = true; m.receiveShadow = true; }
  baseGroup.add(baseMesh);
  coverGroup.add(coverMesh);
  shimGroup.add(bodyMesh, trimMesh);

  const texture = new THREE.CanvasTexture(threeState.canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const screenMesh = new THREE.Mesh(makeScreenMesh(0.78), new THREE.MeshBasicMaterial({ map: texture, toneMapped: false }));
  shimGroup.add(screenMesh);

  modelRoot.add(baseGroup, coverGroup, shimGroup);

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(180, 180), new THREE.ShadowMaterial({ color: 0x26384F, opacity: 0.14 }));
  ground.rotation.x = 0;
  ground.position.set(0, 0, -21.15);
  ground.receiveShadow = true;
  scene.add(ground);

  Object.assign(threeState, {
    ready: true, renderer, scene, camera, controls,
    geometries, baseGroup, coverGroup, shimGroup,
    bodyMesh, trimMesh, caseMat, bodyMat, trimMat, texture,
  });

  let lastAspect = 0;
  const resize = () => {
    const w = Math.max(1, host.clientWidth);
    const h = Math.max(1, host.clientHeight);
    threeState.viewScale = w / h;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (lastAspect > 0 && Math.abs(w / h - lastAspect) > 0.18 && ['iso', 'front', 'side', 'back'].includes(state.view)) {
      const preset = viewTargetPosition(state.view);
      camera.position.copy(preset.pos);
      controls.target.copy(preset.target);
      controls.update();
    }
    lastAspect = w / h;
  };
  new ResizeObserver(resize).observe(host);
  resize();
  setCameraView('iso', true);
  applyMaterialColors();
  renderScreenCanvases();

  let inView = true;
  new IntersectionObserver(([entry]) => { inView = entry.isIntersecting; }, { threshold: 0.02 }).observe(host);



  function animate(now) {
    requestAnimationFrame(animate);
    if (!inView || document.hidden) return;

    if (threeState.cameraTween) {
      const t = threeState.cameraTween;
      const p = Math.min(1, (now - t.start) / t.duration);
      const e = 1 - (1 - p) ** 3;
      camera.position.lerpVectors(t.fromPos, t.toPos, e);
      controls.target.lerpVectors(t.fromTarget, t.toTarget, e);
      if (p >= 1) threeState.cameraTween = null;
    }

    const k = reducedMotion ? 1 : 0.13;
    const targetCoverZ = state.explode ? 27 : 0;
    const targetShimY = state.explode ? 76 : 48;
    coverGroup.position.z += (targetCoverZ - coverGroup.position.z) * k;
    shimGroup.position.y += (targetShimY - shimGroup.position.y) * k;
    controls.autoRotate = state.autoRotate && !threeState.cameraTween;
    controls.update();
    renderer.render(scene, camera);

    $('#stageDims').classList.toggle('is-hidden', !state.dims || state.view === 'side' || state.view === 'back');
  }
  requestAnimationFrame(animate);
  $('#stageLoading').hidden = true;
}

// ---------- 状态同步与 UI ----------
function syncUI() {
  $$('.mode-tab').forEach((b) => {
    const on = b.dataset.mode === state.mode;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $$('[data-compare-card]').forEach((c) => c.classList.toggle('is-current', c.dataset.compareCard === state.mode));

  const meta = MODE_META[state.mode];
  $('#stageKicker').textContent = meta.kicker;
  $('#stageTitle').textContent = meta.title;

  const isA = state.mode === 'a';
  const cb = state.cbore && !isA;
  const effectiveColors = isA ? { case: '#ECE9E2', body: '#26262A', trim: '#26262A' } : state.colors;
  $('#envelopeText').textContent = isA
    ? 'A 基准包络 40 × 48 × 42 mm'
    : state.mode === 'ears'
      ? '含浮雕与天线包络 40 × 49.6 × 46 mm'
      : '含浮雕包络 40 × 49.6 × 42 mm';
  $('#dimChipH').textContent = !isA && state.mode === 'ears' ? '总高 46.0 mm（+4.0）' : '核心高 42.0 mm';
  $('#specOutline').textContent = isA || state.mode !== 'ears' ? '40 × 42 mm' : '核心 40×42 / 顶 46';
  $('#specHoles').textContent = cb ? '⌀4.0 沉孔 + ⌀2.3 通孔' : '4 × ⌀2.3 直孔';
  $('#specAntenna').textContent = isA ? '原版平板无天线' : state.mode === 'ears' ? '上探 4.0 mm · 全厚一体' : '内嵌浮雕 · 不越界';
  $('#structureTag').textContent = isA ? 'A 对照组' : state.mode === 'ears' ? 'D2 参数组' : 'D1 参数组';

  $('#cboreToggle').checked = cb;
  $('#cboreToggle').disabled = isA;
  $('#xrayToggle').checked = state.xray;
  $('#explodeToggle').checked = state.explode;
  $('#autoRotateToggle').checked = state.autoRotate;
  $('#stageDimsToggle').checked = state.dims;

  $$('.scheme-btn').forEach((b) => {
    const on = b.dataset.scheme === state.scheme;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
    b.disabled = isA;
  });
  for (const [id, hex] of [['colorCase', effectiveColors.case], ['colorBody', effectiveColors.body], ['colorTrim', state.colorMode === 'mono' ? effectiveColors.body : effectiveColors.trim]]) {
    const input = $(`#${id}`);
    input.value = hex;
    input.disabled = isA;
    $(`#${id}Hex`).textContent = hex.toUpperCase();
  }
  $('#schemeNote').textContent = isA
    ? 'A 对照组固定为白机身 + 哑光黑面板；切到 D1 或 D2 后可自由调色。'
    : state.colorMode === 'mono'
      ? `单色预览：饰圈与天线帽暂时同色，实际仍为 ${state.colors.body} 主体。${SCHEMES[state.scheme]?.name || '自定义'}配色参数已保留。`
      : (SCHEMES[state.scheme]?.note || '自定义配色已实时应用到面板、饰圈和屏幕表情。');
  $('#schemeHint').textContent = state.colorMode === 'mono' ? '单色一体预览' : '顶面分色效果';

  $$('[data-color-mode]').forEach((b) => {
    const on = b.dataset.colorMode === state.colorMode;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
  });
  $$('[data-screen]').forEach((b) => {
    const on = b.dataset.screen === state.screen;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', String(on));
    if (b.dataset.screen === 'theme') b.disabled = isA;
  });
  const themeHint = $('#screenThemeHint');
  if (themeHint) {
    themeHint.textContent = isA
      ? 'A 对照组保持原 fnOS 状态示意；切回 D1 或 D2 后可查看专属主题数据屏。'
      : state.screen === 'theme'
        ? `当前显示 ${state.mode === 'ears' ? 'D2 专属界面 7（uiType="d2" · 品牌粉信号电平台）' : 'D1 专属界面 6（uiType="d1" · 蓝青复古电视 OSD）'}，与固件 2.3.10+ 同一头文件同源绘制。`
        : 'D1 配界面 6（蓝青 OSD）/ D2 配界面 7（粉色电平）；点「主题数据屏」与 D1/D2 标签即可在 3D 小电视上切换专属界面。';
  }

  $('#blueDimToggle').classList.toggle('is-active', state.blueDims);
  $('#blueDimToggle').setAttribute('aria-pressed', String(state.blueDims));
  $('#zoneToggle').classList.toggle('is-active', state.zones);
  $('#zoneToggle').setAttribute('aria-pressed', String(state.zones));

  $('#sectionReliefRect').style.display = isA ? 'none' : '';
  $('#sectionReliefRect2').style.display = isA ? 'none' : '';
  $('#sectionEarBlock').style.display = !isA && state.mode === 'ears' ? '' : 'none';
  $('#sectionEarLabel').style.display = !isA && state.mode === 'ears' ? '' : 'none';
  $('#fallbackImage').src = `./assets/fallback-${isA ? 'a' : state.mode === 'ears' ? 'd2' : 'd1'}.png`;

  applyMaterialColors();
  updateBodyGeometry();
  renderScreenCanvases();
  renderMiniCards();
}

function setMode(mode) {
  const previous = state.mode;
  state.mode = mode;
  if (mode === 'a') {
    if (previous !== 'a' && state.screen !== 'system') state.lastDScreen = state.screen;
    state.screen = 'system';
  } else if (previous === 'a') {
    state.screen = state.lastDScreen || 'face';
  }
  syncUI();
}

function applyScheme(key) {
  const s = SCHEMES[key];
  state.scheme = key;
  state.colors = { case: s.case, body: s.body, trim: s.trim };
  if (state.mode === 'a') state.mode = 'relief';
  syncUI();
}

function selectFeature(key) {
  state.feature = key;
  renderBlueprint();
}

function downloadBlueprint() {
  const source = $('#blueprintSvg');
  if (!source) return;
  const clone = source.cloneNode(true);
  clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  clone.setAttribute('width', '1200');
  clone.setAttribute('height', '1120');
  const blob = new Blob(['<?xml version="1.0" encoding="UTF-8"?>\n', new XMLSerializer().serializeToString(clone)], { type: 'image/svg+xml;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `FNFO_${state.mode.toUpperCase()}_front_concept${state.cbore && state.mode !== 'a' ? '_cbore' : ''}.svg`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showToast('已导出当前参数对应的正视 SVG（屏幕画面也已内嵌）');
}

// 事件绑定
$$('.mode-tab').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
$$('[data-jump-mode]').forEach((b) => b.addEventListener('click', () => {
  setMode(b.dataset.jumpMode);
  $('#overview').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
}));
$$('.scheme-btn').forEach((b) => b.addEventListener('click', () => applyScheme(b.dataset.scheme)));
for (const [id, part] of [['colorCase', 'case'], ['colorBody', 'body'], ['colorTrim', 'trim']]) {
  $(`#${id}`).addEventListener('input', (e) => {
    state.colors[part] = e.target.value.toUpperCase();
    state.scheme = 'custom';
    if (state.mode === 'a') state.mode = 'relief';
    syncUI();
  });
}
$$('[data-color-mode]').forEach((b) => b.addEventListener('click', () => {
  state.colorMode = b.dataset.colorMode;
  syncUI();
}));
$$('[data-screen]').forEach((b) => b.addEventListener('click', () => {
  state.screen = b.dataset.screen;
  if (state.mode !== 'a') state.lastDScreen = state.screen;
  syncUI();
}));
$('#blinkButton').addEventListener('click', () => {
  if (state.screen !== 'face') {
    state.screen = 'face';
    if (state.mode !== 'a') state.lastDScreen = 'face';
    syncUI();
  }
  triggerBlink();
});

$('#cboreToggle').addEventListener('change', (e) => {
  state.cbore = e.target.checked;
  if (state.cbore) showToast('已开启 ⌀4.0×1.2 沉孔预览：螺丝座内移，试装前需复核 M2×8 尾端');
  syncUI();
});
$('#xrayToggle').addEventListener('change', (e) => { state.xray = e.target.checked; syncUI(); });
$('#explodeToggle').addEventListener('change', (e) => {
  state.explode = e.target.checked;
  setCameraView('iso');
});
$('#autoRotateToggle').addEventListener('change', (e) => { state.autoRotate = e.target.checked; });
$('#stageDimsToggle').addEventListener('change', (e) => { state.dims = e.target.checked; });
$$('[data-view]').forEach((b) => b.addEventListener('click', () => setCameraView(b.dataset.view)));
$('#resetView').addEventListener('click', () => {
  state.explode = false;
  $('#explodeToggle').checked = false;
  setCameraView('iso');
});

$('#blueDimToggle').addEventListener('click', () => { state.blueDims = !state.blueDims; syncUI(); });
$('#zoneToggle').addEventListener('click', () => { state.zones = !state.zones; syncUI(); });
$('#downloadSvg').addEventListener('click', downloadBlueprint);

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

$('#applyRecommended').addEventListener('click', () => {
  const s = SCHEMES.cyan;
  state.scheme = 'cyan';
  state.colors = { case: s.case, body: s.body, trim: s.trim };
  state.colorMode = 'multi';
  state.cbore = false;
  state.xray = false;
  state.explode = false;
  state.autoRotate = false;
  state.screen = 'face';
  state.lastDScreen = 'face';
  setMode('relief');
  setCameraView('iso');
  $('#overview').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  showToast('已应用推荐首打组合：D1 内嵌天线 · 经典蓝青 · 无沉孔');
});

// D1 / D2 专属主题界面大图与 7 槽色板（与固件头文件机械生成场景同源）
function renderScreenLab() {
  const r1 = renderD1Pixels({ state: THEME_DEMO_STATE });
  const r2 = renderD2Pixels({ state: THEME_DEMO_STATE });
  drawPixelsToCanvas(r1.pixels, $('#d1LabScreen'));
  drawPixelsToCanvas(r2.pixels, $('#d2LabScreen'));
  const fillSwatches = (host, defaults, labels) => {
    if (!host) return;
    host.innerHTML = Object.keys(defaults).map((key) =>
      `<div class="lab-swatch" title="槽位 ${key}"><span class="lab-swatch-dot" style="background:${defaults[key]}"></span><span class="lab-swatch-name">${labels[key] || key}</span><code>${defaults[key]}</code></div>`
    ).join('');
  };
  fillSwatches($('#d1LabSwatches'), D1_DEFAULTS, D1_SLOT_LABELS);
  fillSwatches($('#d2LabSwatches'), D2_DEFAULTS, D2_SLOT_LABELS);
}

function jumpToThemeScreen(mode) {
  state.screen = 'theme';
  state.lastDScreen = 'theme';
  setMode(mode);
  $('#overview').scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  showToast(mode === 'ears' ? '已把 D2 主题屏（界面 7 · d2）投到上方 3D 小电视' : '已把 D1 主题屏（界面 6 · d1）投到上方 3D 小电视');
}

$$('[data-lab-jump]').forEach((b) => b.addEventListener('click', () => jumpToThemeScreen(b.dataset.labJump)));

// 初始渲染 + 加载实网格
renderScreenLab();
renderMiniCards();
renderScreenCanvases();
renderBlueprint();

const meshFiles = [
  'base', 'cover', 'a_shim', 'D_trim',
  'D_body_relief', 'D_body_relief_cb', 'D_body_ears', 'D_body_ears_cb',
];

const readyPromise = (async () => {
  try {
    const entries = await Promise.all(meshFiles.map(async (name) => {
      const res = await fetch(`./stl/${name}.stl`);
      if (!res.ok) throw new Error(`${name}.stl HTTP ${res.status}`);
      return [name, parseBinarySTL(await res.arrayBuffer())];
    }));
    const geometries = Object.fromEntries(entries);
    initThree(geometries);
    syncUI();
    return { ok: true };
  } catch (err) {
    console.error('3D 初始化失败，启用静态后备图：', err);
    $('#stageLoading').hidden = true;
    $('#stageFallback').hidden = false;
    syncUI();
    return { ok: false, error: String(err) };
  }
})();

window.__dPreview = {
  ready: readyPromise,
  state,
  setMode: (m) => setMode(m),
  jumpToThemeScreen: (m) => jumpToThemeScreen(m),
  setView: (v, instant = true) => setCameraView(v, instant),
  setExplode: (v) => { state.explode = v; syncUI(); },
  triggerBlink,
  rendererInfo: () => threeState.renderer ? {
    triangles: threeState.renderer.info.render.triangles,
    calls: threeState.renderer.info.render.calls,
    geometries: threeState.renderer.info.memory.geometries,
  } : null,
  meshDebug: () => {
    threeState.trimMesh.geometry.computeBoundingBox();
    const box = threeState.trimMesh.geometry.boundingBox;
    return {
      trimVisible: threeState.trimMesh.visible,
      trimColor: threeState.trimMat.color.getHexString(),
      bodyColor: threeState.bodyMat.color.getHexString(),
      trimParentVisible: threeState.trimMesh.parent?.visible,
      trimBox: { min: box.min.toArray(), max: box.max.toArray() },
      trimWorldY: (() => { const p = new THREE.Vector3(); threeState.trimMesh.getWorldPosition(p); return p.toArray(); })(),
      trimOpacity: threeState.trimMat.opacity,
    };
  },
};
