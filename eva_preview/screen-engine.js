// 160×80 ST7735S RGB565 像素缓冲：与固件同源 U8g2 点阵 + 同源场景绘制调用。
import { TFT_FONTS } from './tft-fonts-data.js';
import { FONT_NAMES, runEvaScene } from './screen-scenes.js';

export const W = 160;
export const H = 80;

export function hexToRgb565(hex) {
  const n = parseInt(hex.replace('#', ''), 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return (((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)) & 0xffff;
}

export function rgb565ToRgb888(v) {
  const r5 = (v >> 11) & 0x1f;
  const g6 = (v >> 5) & 0x3f;
  const b5 = v & 0x1f;
  return [(r5 * 255 / 31) | 0, (g6 * 255 / 63) | 0, (b5 * 255 / 31) | 0];
}

// 与真机 IPS 屏接近的高识别度 EVA 主题屏色（十六进制输入，内部统一转 RGB565）
export const SCREEN_THEMES = {
  classic: { bg: '#130B1E', panel: '#28143F', purple: '#8E52DE', lime: '#B4F22A', orange: '#FF9626', red: '#F23B46', text: '#F4EEFF', dim: '#3D2460' },
  berserk: { bg: '#140B1E', panel: '#2C1238', purple: '#8447D6', lime: '#C8FA32', orange: '#FF7A24', red: '#FF2A3E', text: '#F8F0FF', dim: '#44265E' },
  metallic: { bg: '#12101F', panel: '#272245', purple: '#A27BF2', lime: '#C6FA45', orange: '#F6B73E', red: '#F04545', text: '#F6F2FF', dim: '#383058' },
  whiteShell: { bg: '#130B1E', panel: '#28143F', purple: '#8E52DE', lime: '#B4F22A', orange: '#FF9626', red: '#F23B46', text: '#F4EEFF', dim: '#3D2460' },
};

export function makeScreenPalette(themeKey = 'classic') {
  const t = SCREEN_THEMES[themeKey] || SCREEN_THEMES.classic;
  const out = {};
  for (const k of Object.keys(t)) out[k] = hexToRgb565(t[k]);
  return out;
}

export class PixelCanvas {
  constructor() {
    this.buf = new Uint16Array(W * H);
    this.fontName = FONT_NAMES[1];
    this.font = TFT_FONTS[this.fontName];
    this.color = 0xffff;
    this.cx = 0;
    this.cy = 0;
    this._textBoxes = [];
    this.missingChars = new Set();
  }

  reset() {
    this._textBoxes.length = 0;
    this.missingChars.clear();
  }

  put(x, y, c) {
    x |= 0; y |= 0;
    if (x >= 0 && x < W && y >= 0 && y < H) this.buf[y * W + x] = c & 0xffff;
  }

  fillRect(x, y, w, h, c) {
    x = Math.trunc(x); y = Math.trunc(y); w = Math.trunc(w); h = Math.trunc(h);
    const x0 = Math.max(0, x);
    const y0 = Math.max(0, y);
    const x1 = Math.min(W, x + w);
    const y1 = Math.min(H, y + h);
    for (let yy = y0; yy < y1; yy++) {
      const base = yy * W;
      for (let xx = x0; xx < x1; xx++) this.buf[base + xx] = c & 0xffff;
    }
  }

  setFontById(id) {
    this.fontName = FONT_NAMES[id] || FONT_NAMES[1];
    this.font = TFT_FONTS[this.fontName];
  }

  setTextColor(c) {
    this.color = c & 0xffff;
  }

  setCursor(x, y) {
    this.cx = Math.trunc(x);
    this.cy = Math.trunc(y);
  }

  // 与仓库 app/src/lib/tftSim.ts 完全一致的 U8g2 度量/逐像素绘制
  getTextBounds(s, x, y) {
    let x1Ret = x, y1Ret = y, wRet = 0, hRet = 0;
    let minx = W - 1, miny = H - 1, maxx = 0, maxy = 0;
    let cx = x;
    const cy = y;
    for (const ch of s) {
      const g = this.font.glyphs[ch];
      if (!g) { this.missingChars.add(ch); continue; }
      const [gw, gh, ox, oy, dx] = g;
      if (gw > 0) {
        if (cx + gw - 1 > W - 1) cx = 0;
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
    if (!g) { this.missingChars.add(ch); return 6; }
    const [gw, gh, ox, oy, dx, rows] = g;
    if (gw > 0) {
      const tx = cx + ox;
      const ty = cy - (gh + oy);
      for (let ry = 0; ry < gh; ry++) {
        const mask = rows[ry];
        if (!mask) continue;
        for (let rx = 0; rx < gw; rx++) {
          if ((mask >> (gw - 1 - rx)) & 1) this.put(tx + rx, ty + ry, this.color);
        }
      }
    }
    return dx;
  }

  print(s) {
    for (const ch of s) {
      if (ch === '\n') { this.cx = 0; this.cy += this.font.maxH; continue; }
      if (ch === '\r') continue;
      this.cx += this.drawGlyph(ch, this.cx, this.cy);
    }
  }

  toCanvas(canvas) {
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext('2d');
    const img = ctx.createImageData(W, H);
    const d = img.data;
    for (let i = 0; i < this.buf.length; i++) {
      const [r, g, b] = rgb565ToRgb888(this.buf[i]);
      const o = i * 4;
      d[o] = r; d[o + 1] = g; d[o + 2] = b; d[o + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    return canvas;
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

// page: 0=战术数据 1=初号机面甲 2=使徒警报
export function renderEvaPixels({ page = 0, theme = 'classic', state }) {
  const g = new PixelCanvas();
  const pal = makeScreenPalette(theme);
  const d = {
    cpuText: `${Math.round(state.cpu)}%`,
    memText: `${Math.round(state.mem)}%`,
    ipText: state.ip || '192.168.1.6',
    clockText: state.clock || '22:36',
    timerText: state.timerText || '04:59',
    cpu: Math.round(state.cpu ?? 23),
    mem: Math.round(state.mem ?? 41),
    remainSec: Math.round(state.remainSec ?? 299),
    blink: !!state.blink,
    berserk: !!state.berserk,
    beat: state.beat !== undefined ? !!state.beat : true,
  };
  runEvaScene(g, page, pal, d);
  const overlaps = findTextOverlaps(g._textBoxes);
  return { pixels: g.buf, textBoxes: g._textBoxes, overlaps, missingChars: [...g.missingChars], themeColors: SCREEN_THEMES[theme] || SCREEN_THEMES.classic };
}
