// 由 eva_preview/concept/generate_screen_assets.py 从 ui_eva01_reference.h 自动生成，请勿手改。
// 与固件参考头文件共用同一份绘制源码；文本度量与 printInk* 公式同 fnfo20.ino / tftSim.ts。
import { TFT_FONTS } from './tft-fonts-data.js';

export const FONT_NAMES = ["u8g2_font_5x8_tf", "u8g2_font_6x10_tf", "u8g2_font_6x13_tf", "u8g2_font_6x13B_tf", "u8g2_font_7x13B_tf", "u8g2_font_9x15B_tf", "u8g2_font_10x20_tf", "u8g2_font_wqy12_t_gb2312a", "u8g2_font_wqy14_t_gb2312a"];
const F_5X8 = 0;
const F_6X10 = 1;
const F_6X13 = 2;
const F_6X13B = 3;
const F_7X13B = 4;
const F_9X15B = 5;
const F_10X20 = 6;
const F_WQY12 = 7;
const F_WQY14 = 8;

function divI(a, b) {
  return Math.trunc(a / b);
}

function measureInk(g, s) {
  if (!s) return { left: 0, top: 0, w: 0, h: 0, right: -1 };
  const [bx, by, bw, bh] = g.getTextBounds(s, 0, 35);
  if (bw === 0 || bh === 0) return { left: 0, top: 0, w: 0, h: 0, right: -1 };
  return { left: bx, top: by - 35, w: bw, h: bh, right: bx + bw - 1 };
}

export function ipFontFor(g, s) {
  g.setFontById(F_6X13B);
  const b = measureInk(g, s);
  return b.w <= 70 ? F_6X13B : F_5X8;
}

function measureW(g, s, fontId) {
  g.setFontById(fontId);
  return measureInk(g, s).w;
}
function textLFit(g, s, maxW, leftX, bandY, bandH, color, fontId) {
  if (!s || maxW <= 0) return;
  g.setFontById(fontId);
  let chars = Array.from(String(s)).slice(0, 63);
  while (chars.length > 0 && measureInk(g, chars.join('')).w > maxW) chars.pop();
  if (chars.length) textL(g, chars.join(''), leftX, bandY, bandH, color, fontId);
}

export function textL(g, s, leftX, bandY, bandH, color, fontId) {
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = leftX - b.left;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({ left: leftX, top: cy + b.top, right: leftX + b.w - 1, bottom: cy + b.top + b.h - 1, text: s });
}

export function textR(g, s, rightX, bandY, bandH, color, fontId) {
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = rightX - b.right;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s });
}

export function textC(g, s, x0, w, y0, h, color, fontId) {
  g.setFontById(fontId);
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left;
  if (x < x0) x = x0;
  const cy = y0 + Math.trunc((h - b.h) / 2) - b.top;
  g.setTextColor(color);
  g.setCursor(x, cy);
  g.print(s);
  g._textBoxes.push({ left: x + b.left, top: cy + b.top, right: x + b.left + b.w - 1, bottom: cy + b.top + b.h - 1, text: s });
}

function col565(r, g, b) {
  return ((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3));

}

function minI(a, b) { return a < b ? a : b; 
}

function maxI(a, b) { return a > b ? a : b; 
}

function box(g, x, y, w, h, c) {
  let x1 = minI(160, x + w);
  let y1 = minI(80, y + h);
  let bx = maxI(0, x);
  let by = maxI(0, y);
  if (x1 > bx && y1 > by) g.fillRect(bx, by, x1 - bx, y1 - by, c);

}

function drawEvaData(g, pal, d) {
  box(g, 0, 0, 160, 80, pal.bg);

  
  box(g, 0, 0, 160, 15, pal.purple);
  box(g, 0, 0, 3, 15, pal.lime);
  let clockW = measureW(g, d.clockText, F_6X13B);
  let clockLeft = clockW > 0 ? (154 - clockW + 1) : 155;
  let maxNameW = clockLeft - 8 - 6;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText ? d.nameText : "--", maxNameW, 6, 0, 15, pal.text, F_7X13B);
  textR(g, d.clockText, 154, 0, 15, pal.text, F_6X13B);

  
  textL(g, "CPU", 5, 17, 11, pal.lime, F_6X10);
  textR(g, d.cpuText, 75, 27, 21, pal.text, F_10X20);
  let segsC = minI(12, maxI(0, divI(d.cpu * 12 + 50, 100)));
  for (let i = 0; i < 12; i++) {
    let c = i < segsC ? (i >= 10 ? pal.orange : pal.lime) : pal.dim;
    box(g, 5 + i * 6, 51, 5, 5, c);
  }

  
  box(g, 80, 18, 1, 40, pal.dim);

  
  textL(g, "内存", 84, 17, 11, pal.orange, F_WQY12);
  textR(g, d.memText, 154, 27, 21, pal.text, F_10X20);
  let segsM = minI(12, maxI(0, divI(d.mem * 12 + 50, 100)));
  for (let i = 0; i < 12; i++) {
    let c = i < segsM ? (i >= 10 ? pal.lime : pal.orange) : pal.dim;
    box(g, 84 + i * 6, 51, 5, 5, c);
  }

  
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  let ipFont = ipFontFor(g, d.ipText);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFont);
  if (ipFont == F_6X13B) box(g, 78, 70, 4, 4, pal.orange);

}

export function runEvaScene(g, pal, d) {
  return drawEvaData(g, pal, d);
}
