// 160×80 ST7735S RGB565 像素缓冲：与固件同源 U8g2 点阵 + 由生产头文件机械生成的 D1/D2 绘制场景。
import { TFT_FONTS } from './tft-fonts-data.js';
import { FONT_NAMES, runD1Scene } from './screen-d1-scenes.js';
import { runD2Scene } from './screen-d2-scenes.js';

export const W = 160;
export const H = 80;

export function hexToRgb565(hex) {
  const n = parseInt(String(hex).replace('#', ''), 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return (((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)) & 0xffff;
}

export function isHexColor(v) {
  return typeof v === 'string' && /^#[0-9A-Fa-f]{6}$/.test(v);
}

// D1 六槽默认配色（键顺序与 ui_d1_tv.h D1Pal / tftSim.ts UI_COLOR_DEFAULTS.d1 一致）
export const D1_DEFAULTS = {
  bg: '#071C29', panel: '#0E2C40', cyan: '#23ADE5', label: '#7CD6F7',
  text: '#F7FBFF', dim: '#16435C',
};

// D2 七槽默认配色（键顺序与 ui_d2_tv.h D2Pal / tftSim.ts UI_COLOR_DEFAULTS.d2 一致）
export const D2_DEFAULTS = {
  bg: '#1A0D17', panel: '#33172B', pink: '#FB7299', cyan: '#23ADE5',
  label: '#F3B8CB', text: '#FFF8FA', track: '#3D2138',
};

export const D1_SLOT_LABELS = {
  bg: '背景', panel: '底部信息条', cyan: '内框与进度条', label: 'CPU/MEM 标签',
  text: '文字/数值/IP', dim: '轨道与分隔线',
};

export const D2_SLOT_LABELS = {
  bg: '背景', panel: 'IP 卡片底色', pink: '品牌粉/CPU', cyan: '信号青/内存',
  label: '柱顶标签', text: '时钟/IP/温度', track: '暗槽/分隔线',
};

export function fmtRate(bps) {
  if (bps < 0) bps = 0;
  if (bps < 1024) return Math.trunc(bps) + 'B';
  const kb = bps / 1024;
  if (kb < 10) {
    const scaled = Math.trunc(kb * 10 + 0.5) / 10;
    return scaled.toFixed(1) + 'K';
  }
  if (kb < 1024) {
    const v = Math.trunc(kb + 0.5);
    if (v < 1024) return v + 'K';
  }
  const mb = kb / 1024;
  if (mb < 10) {
    const scaled = Math.trunc(mb * 10 + 0.5) / 10;
    return scaled.toFixed(1) + 'M';
  }
  return Math.trunc(mb + 0.5) + 'M';
}

export function formatClock(tsSec) {
  const ts = Math.trunc(Number(tsSec) || 0);
  if (ts <= 0) return '';
  let t = (ts + 8 * 3600) % 86400;
  if (t < 0) t += 86400;
  return `${String(Math.trunc(t / 3600)).padStart(2, '0')}:${String(Math.trunc((t % 3600) / 60)).padStart(2, '0')}`;
}

export class PixelCanvas {
  constructor() {
    this.buf = new Uint16Array(W * H);
    this.fontName = FONT_NAMES[1];
    this.font = TFT_FONTS[this.fontName];
    this.color = 0xffff;
    this.cx = 0;
    this.cy = 0;
    this.wrap = true;
    this._textBoxes = [];
    this.missingChars = new Set();
  }

  reset() {
    this._textBoxes.length = 0;
    this.missingChars.clear();
  }

  setTextWrap(w) {
    this.wrap = !!w;
  }

  put(x, y, c) {
    if (x >= 0 && x < W && y >= 0 && y < H) this.buf[y * W + x] = c & 0xffff;
  }

  fillRect(x, y, w, h, c) {
    const x0 = Math.max(0, x);
    const y0 = Math.max(0, y);
    const x1 = Math.min(W, x + w);
    const y1 = Math.min(H, y + h);
    for (let yy = y0; yy < y1; yy++) {
      const base = yy * W;
      for (let xx = x0; xx < x1; xx++) this.buf[base + xx] = c & 0xffff;
    }
  }

  setFont(name) {
    this.fontName = TFT_FONTS[name] ? name : FONT_NAMES[1];
    this.font = TFT_FONTS[this.fontName];
  }

  setFontById(id) {
    this.setFont(fontNameById(id));
  }

  setTextColor(c) {
    this.color = c & 0xffff;
  }

  setCursor(x, y) {
    this.cx = Math.trunc(x);
    this.cy = Math.trunc(y);
  }

  // 与 app/src/lib/tftSim.ts 的 TftCanvas.getTextBounds 完全同算法（含 wrap 判断与初值）
  getTextBounds(s, x, y) {
    if (!this.font) return [x, y, 0, 0];
    let x1Ret = x, y1Ret = y, wRet = 0, hRet = 0;
    let minx = W - 1, miny = H - 1, maxx = 0, maxy = 0;
    let cx = x;
    const cy = y;
    for (const ch of s) {
      const g = this.font.glyphs[ch];
      if (!g) { this.missingChars.add(ch); continue; }
      const [gw, gh, ox, oy, dx] = g;
      if (gw > 0) {
        if (this.wrap && cx + gw - 1 > W - 1) cx = 0;
        const bx1 = cx + ox;
        const by1 = cy - (gh + oy);
        const bx2 = bx1 + gw - 1;
        const by2 = by1 + gh - 1;
        if (bx1 < minx) minx = bx1;
        if (by1 < miny) miny = by1;
        if (bx2 > maxx) maxx = bx2;
        if (by2 > maxy) maxy = by2;
      }
      cx += dx;
    }
    if (maxx >= minx) { x1Ret = minx; wRet = maxx - minx + 1; }
    if (maxy >= miny) { y1Ret = miny; hRet = maxy - miny + 1; }
    return [x1Ret, y1Ret, wRet, hRet];
  }

  drawGlyph(ch, cx, cy) {
    const g = this.font.glyphs[ch];
    if (!g) { this.missingChars.add(ch); return 0; }
    const [gw, gh, ox, oy, dx, rows] = g;
    if (gw > 0) {
      const tx = cx + ox;
      const ty = cy - (gh + oy);
      for (let ry = 0; ry < gh; ry++) {
        const mask = rows[ry] || 0;
        if (!mask) continue;
        for (let rx = 0; rx < gw; rx++) {
          if ((mask >>> (gw - 1 - rx)) & 1) this.put(tx + rx, ty + ry, this.color);
        }
      }
    }
    return dx;
  }

  print(s) {
    if (!this.font) return;
    for (const ch of s) {
      const code = ch.codePointAt(0);
      if (code === 10) { this.cx = 0; this.cy += this.font.maxH; continue; }
      if (code === 13) continue;
      const g = this.font.glyphs[ch];
      if (!g) continue;
      if (g[0] > 0 && this.wrap && this.cx + g[0] - 1 > W - 1) {
        this.cx = 0;
        this.cy += this.font.maxH;
      }
      this.cx += this.drawGlyph(ch, this.cx, this.cy);
    }
  }
}

function fontNameById(id) {
  return FONT_NAMES[id] || FONT_NAMES[1];
}

export function findTextOverlaps(boxes) {
  const overlaps = [];
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left) + 1;
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) + 1;
      if (w > 0 && h > 0) overlaps.push({ a: a.text, b: b.text, w, h, area: w * h });
    }
  }
  return overlaps;
}

function buildPal(defaults, overrides, keys) {
  const outHex = {};
  const pal = {};
  for (const k of keys) {
    const v = overrides && isHexColor(overrides[k]) ? overrides[k].toUpperCase() : defaults[k];
    outHex[k] = v;
    pal[k] = hexToRgb565(v);
  }
  return { pal, hex: outHex };
}

const D1_KEYS = ['bg', 'panel', 'cyan', 'label', 'text', 'dim'];
const D2_KEYS = ['bg', 'panel', 'pink', 'cyan', 'label', 'text', 'track'];

// 默认演示输入：与 CaseViewer CASE_DEMO_SCREEN 同负载（IP 192.168.1.6 / CPU 23% / MEM 41% / 22:36）
export function renderD1Pixels({ colors, state = {} } = {}) {
  const { pal, hex } = buildPal(D1_DEFAULTS, colors, D1_KEYS);
  const cpu = Math.trunc((Number(state.cpu ?? 23) || 0) + 0.5);
  const mem = Math.trunc((Number(state.mem ?? 41) || 0) + 0.5);
  const temp = state.cputemp === null ? null : Number(state.cputemp ?? 45);
  const tempText = temp === null ? '--' : `${Math.trunc(temp + 0.5)}°C`;
  const clock = state.clock !== undefined ? state.clock : formatClock(state.ts !== undefined ? state.ts : 52560);
  const g = new PixelCanvas();
  runD1Scene(g, pal, {
    ipText: state.ip ?? '192.168.1.6',
    clockText: clock,
    tempText,
    rxText: fmtRate(Math.trunc(Number(state.rx ?? Math.round(3.2 * 1024 * 1024)) || 0)),
    txText: fmtRate(Math.trunc(Number(state.tx ?? 480 * 1024) || 0)),
    cpuText: `${cpu}%`,
    memText: `${mem}%`,
    cpu,
    mem,
    nameText: state.name === undefined || state.name === null ? '--' : String(state.name),
  });
  return {
    pixels: g.buf, textBoxes: g._textBoxes, overlaps: findTextOverlaps(g._textBoxes),
    missingChars: [...g.missingChars], hex, pal,
    texts: g._textBoxes.map((b) => b.text),
  };
}

export function renderD2Pixels({ colors, state = {} } = {}) {
  const { pal, hex } = buildPal(D2_DEFAULTS, colors, D2_KEYS);
  const cpu = Math.trunc((Number(state.cpu ?? 23) || 0) + 0.5);
  const mem = Math.trunc((Number(state.mem ?? 41) || 0) + 0.5);
  const temp = state.cputemp === null ? null : Number(state.cputemp ?? 45);
  const tempText = temp === null ? '--' : `${Math.trunc(temp + 0.5)}°C`;
  const clock = state.clock !== undefined ? state.clock : formatClock(state.ts !== undefined ? state.ts : 52560);
  const g = new PixelCanvas();
  runD2Scene(g, pal, {
    ipText: state.ip ?? '192.168.1.6',
    clockText: clock,
    tempText,
    cpuText: `${cpu}%`,
    memText: `${mem}%`,
    cpu,
    mem,
    nameText: state.name === undefined || state.name === null ? '--' : String(state.name),
  });
  return {
    pixels: g.buf, textBoxes: g._textBoxes, overlaps: findTextOverlaps(g._textBoxes),
    missingChars: [...g.missingChars], hex, pal,
    texts: g._textBoxes.map((b) => b.text),
  };
}

let offCanvas = null;
let offCtx = null;
let offImg = null;

// 把 160×80 RGB565 帧缓冲最近邻画到任意尺寸目标画布（与官网 drawTftFrameToCanvas 同色值展开）
export function drawPixelsToCanvas(buf, target, letterboxHex = null) {
  if (typeof document === 'undefined' || !target) return;
  if (!offCanvas || !offCtx || !offImg) {
    offCanvas = document.createElement('canvas');
    offCanvas.width = W;
    offCanvas.height = H;
    offCtx = offCanvas.getContext('2d');
    offImg = offCtx.createImageData(W, H);
  }
  const data = offImg.data;
  for (let i = 0; i < buf.length; i++) {
    const v = buf[i];
    const r5 = (v >> 11) & 0x1f;
    const g6 = (v >> 5) & 0x3f;
    const b5 = v & 0x1f;
    const o = i * 4;
    data[o] = (r5 << 3) | (r5 >> 2);
    data[o + 1] = (g6 << 2) | (g6 >> 4);
    data[o + 2] = (b5 << 3) | (b5 >> 2);
    data[o + 3] = 255;
  }
  offCtx.putImageData(offImg, 0, 0);
  const ctx = target.getContext('2d');
  if (!ctx) return;
  ctx.imageSmoothingEnabled = false;
  if (letterboxHex) {
    // 保持像素纵横比：按目标高度或宽度中较小倍率完整放入并居中（背景填主题底色，不拉伸像素）
    const scale = Math.min(target.width / W, target.height / H);
    const dw = W * scale;
    const dh = H * scale;
    const dx = (target.width - dw) / 2;
    const dy = (target.height - dh) / 2;
    ctx.fillStyle = letterboxHex;
    ctx.fillRect(0, 0, target.width, target.height);
    ctx.drawImage(offCanvas, 0, 0, W, H, dx, dy, dw, dh);
  } else {
    ctx.drawImage(offCanvas, 0, 0, W, H, 0, 0, target.width, target.height);
  }
}
