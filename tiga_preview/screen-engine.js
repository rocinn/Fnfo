// 仅用于在 3D 外壳上显示 A 原版数据布局示意：不做自定义主题、不改固件界面。
// 字库点阵来自仓库同源 U8g2 子集（只取 ASCII 与「内存」等 A 原屏已有字符）。
import { TFT_FONTS } from './tft-fonts-data.js';

const FONT_NAMES = [
  'u8g2_font_5x8_tf', 'u8g2_font_6x10_tf', 'u8g2_font_6x13_tf', 'u8g2_font_6x13B_tf',
  'u8g2_font_7x13B_tf', 'u8g2_font_9x15B_tf', 'u8g2_font_10x20_tf',
  'u8g2_font_wqy12_t_gb2312a', 'u8g2_font_wqy14_t_gb2312a',
];
export const F = { F_5X8: 0, F_6X10: 1, F_6X13: 2, F_6X13B: 3, F_7X13B: 4, F_WQY12: 7 };
const W = 160, H = 80;

export function hexToRgb565(hex) {
  const n = parseInt(hex.replace('#', ''), 16);
  return ((((n >> 16) & 255) >> 3) << 11) | ((((n >> 8) & 255) >> 2) << 5) | ((n & 255) >> 3);
}

export function rgb565ToRgb888(v) {
  const r = (v >> 11) & 31, g = (v >> 5) & 63, b = v & 31;
  return [(r * 255 / 31) | 0, (g * 255 / 63) | 0, (b * 255 / 31) | 0];
}

class StockPixels {
  constructor() {
    this.buf = new Uint16Array(W * H);
    this.font = TFT_FONTS[FONT_NAMES[3]];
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

  setFont(id) { this.font = TFT_FONTS[FONT_NAMES[id]] || TFT_FONTS[FONT_NAMES[3]]; }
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
