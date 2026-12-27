// 160×80 ST7735S RGB565 像素缓冲：
// 1. renderStockScreen：A 原版数据布局示意（仅用于 A 对照组与“原版示意”屏幕模式，不改固件）；
// 2. renderTigaPixels：F 专属主题界面 8（uiType="tiga"），直接调用由生产头文件 ui_tiga.h
//    机械生成的 screen-tiga-scenes.js，字库点阵与真机 U8g2 同源。
import { TFT_FONTS } from './tft-fonts-data.js';
import { FONT_NAMES, runTigaScene } from './screen-tiga-scenes.js';

const STOCK_FONT_NAMES = FONT_NAMES;
const W = 160, H = 80;
export { W, H };

export const F = { F_5X8: 0, F_6X10: 1, F_6X13: 2, F_6X13B: 3, F_7X13B: 4, F_WQY12: 7 };

export function hexToRgb565(hex) {
  const n = parseInt(String(hex).replace('#', ''), 16);
  return ((((n >> 16) & 255) >> 3) << 11) | ((((n >> 8) & 255) >> 2) << 5) | ((n & 255) >> 3);
}

export function isHexColor(v) {
  return typeof v === 'string' && /^#[0-9A-Fa-f]{6}$/.test(v);
}

export function rgb565ToRgb888(v) {
  const r = (v >> 11) & 31, g = (v >> 5) & 63, b = v & 31;
  return [(r * 255 / 31) | 0, (g * 255 / 63) | 0, (b * 255 / 31) | 0];
}

// F 界面 8（tiga）六槽默认配色（键顺序与 ui_tiga.h TigaPal / tftSim.ts UI_COLOR_DEFAULTS.tiga 一致）
export const TIGA_DEFAULTS = {
  bg: '#0B1220', panel: '#172338', red: '#E5323E', purple: '#8B6BFF',
  text: '#F0F4FA', track: '#263349',
};

export const TIGA_SLOT_LABELS = {
  bg: '深空背景', panel: '底部信息条', red: '赤红 CPU 光条', purple: '蓝紫 MEM 光条',
  text: '银白文字', track: '暗轨道/分隔线',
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

// ---------- 1. A 原版示意渲染（保持原有 StockPixels 行为不变） ----------
class StockPixels {
  constructor() {
    this.buf = new Uint16Array(W * H);
    this.font = TFT_FONTS[STOCK_FONT_NAMES[3]];
    this.color = 0xffff;
    this.cx = 0; this.cy = 0;
    this.boxes = [];
    this.missing = new Set();
  }

  fillRect(x, y, w, h, c) {
    x = Math.trunc(x); y = Math.trunc(y); w = Math.trunc(w); h = Math.trunc(h);
    for (let yy = Math.max(0, y); yy < Math.min(H, y + h); yy++) {
      for (let xx = Math.max(0, x); xx < Math.min(W, x + w); xx++) this.buf[yy * W + xx] = c;
    }
  }

  setFont(id) { this.font = TFT_FONTS[STOCK_FONT_NAMES[id]] || TFT_FONTS[STOCK_FONT_NAMES[3]]; }
  setColor(c) { this.color = c; }
  setCursor(x, y) { this.cx = Math.trunc(x); this.cy = Math.trunc(y); }

  bounds(s) {
    let minx = W - 1, miny = H - 1, maxx = 0, maxy = 0, cx = 0;
    for (const ch of s) {
      const g = this.font.glyphs[ch];
      if (!g) { this.missing.add(ch); continue; }
      const [gw, gh, ox, oy, dx] = g;
      if (gw > 0) {
        if (cx + gw - 1 > W - 1) cx = 0;
        minx = Math.min(minx, cx + ox); maxx = Math.max(maxx, cx + ox + gw - 1);
        miny = Math.min(miny, -gh - oy); maxy = Math.max(maxy, -oy - 1);
      }
      cx += dx;
    }
    return maxx >= minx ? { left: minx, top: miny, right: maxx, w: maxx - minx + 1, h: maxy - miny + 1 } : { left: 0, top: 0, right: -1, w: 0, h: 0 };
  }

  print(s) {
    for (const ch of s) {
      const g = this.font.glyphs[ch];
      if (!g) { this.missing.add(ch); this.cx += 6; continue; }
      const [gw, gh, ox, oy, dx, rows] = g;
      const tx = this.cx + ox, ty = this.cy - (gh + oy);
      for (let ry = 0; ry < gh; ry++) {
        const mask = rows[ry] || 0;
        for (let rx = 0; rx < gw; rx++) {
          if ((mask >> (gw - 1 - rx)) & 1) {
            const x = tx + rx, y = ty + ry;
            if (x >= 0 && x < W && y >= 0 && y < H) this.buf[y * W + x] = this.color;
          }
        }
      }
      this.cx += dx;
    }
  }

  textL(s, left, bandY, bandH, color, fontId) {
    this.setFont(fontId);
    const b = this.bounds(s);
    if (b.w <= 0) return;
    const cx = left - b.left, cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
    this.setColor(color); this.setCursor(cx, cy); this.print(s);
    this.boxes.push({ text: s, left, top: cy + b.top, right: left + b.w - 1, bottom: cy + b.top + b.h - 1 });
  }

  textR(s, right, bandY, bandH, color, fontId) {
    this.setFont(fontId);
    const b = this.bounds(s);
    if (b.w <= 0) return;
    const cx = right - b.right, cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
    this.setColor(color); this.setCursor(cx, cy); this.print(s);
    this.boxes.push({ text: s, left: cx + b.left, top: cy + b.top, right, bottom: cy + b.top + b.h - 1 });
  }
}

export function renderStockScreen({ cpu = 23, mem = 41, ip = '192.168.1.6', clock = '14:27' } = {}) {
  const g = new StockPixels();
  const bg = hexToRgb565('#0D0D10'), white = hexToRgb565('#FAFAFA'), grey = hexToRgb565('#A4A7AD');
  const blue = hexToRgb565('#4F8CFF'), track = hexToRgb565('#2C2E32');
  g.fillRect(0, 0, W, H, bg);
  g.textL('fnos', 4, 0, 14, white, F.F_WQY12);
  g.textR(clock, 155, 0, 14, grey, F.F_6X13);
  g.textL('CPU', 4, 17, 14, grey, F.F_5X8);
  g.textR(`${cpu}%`, 155, 17, 14, blue, F.F_7X13B);
  g.fillRect(4, 32, 152, 6, track); g.fillRect(4, 32, Math.round(152 * cpu / 100), 6, blue);
  g.textL('内存', 4, 40, 14, grey, F.F_WQY12);
  g.textR(`${mem}%`, 155, 40, 14, blue, F.F_7X13B);
  g.fillRect(4, 55, 152, 6, track); g.fillRect(4, 55, Math.round(152 * mem / 100), 6, blue);
  g.textL('3.2M', 4, 63, 14, grey, F.F_6X13B);
  g.textR(ip, 155, 63, 14, white, ip.length <= 12 ? F.F_6X13B : F.F_5X8);
  const overlaps = [];
  for (let i = 0; i < g.boxes.length; i++) for (let j = i + 1; j < g.boxes.length; j++) {
    const a = g.boxes[i], b = g.boxes[j];
    if (Math.min(a.right, b.right) >= Math.max(a.left, b.left) && Math.min(a.bottom, b.bottom) >= Math.max(a.top, b.top)) overlaps.push([a.text, b.text]);
  }
  return { pixels: g.buf, overlaps, missingChars: [...g.missing], boxes: g.boxes };
}

// ---------- 2. F 主题界面 8 同源像素渲染 ----------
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
    this.setFont(FONT_NAMES[id] || FONT_NAMES[1]);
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

const TIGA_KEYS = ['bg', 'panel', 'red', 'purple', 'text', 'track'];

export function renderTigaPixels({ colors, state = {} } = {}) {
  const { pal, hex } = buildPal(TIGA_DEFAULTS, colors, TIGA_KEYS);
  const cpu = Math.trunc((Number(state.cpu ?? 23) || 0) + 0.5);
  const mem = Math.trunc((Number(state.mem ?? 41) || 0) + 0.5);
  const temp = state.cputemp === null ? null : Number(state.cputemp ?? 45);
  const tempText = temp === null ? '--' : `${Math.trunc(temp + 0.5)}°C`;
  const clock = state.clock !== undefined ? state.clock : formatClock(state.ts !== undefined ? state.ts : 52560);
  const g = new PixelCanvas();
  runTigaScene(g, pal, {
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
