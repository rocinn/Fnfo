// 自动生成（d_tv_preview/concept/generate_screen_assets.py 从正式固件头文件机械翻译），请勿手改。
// 与固件共用同一份绘制源码；文本度量与 textL/R/C 公式同 fnfo20.ino / tftSim.ts。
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

function fontPtr(id) {
  return FONT_NAMES[id] || FONT_NAMES[1];
}
function divI(a, b) {
  return Math.trunc(a / b);
}
function minI(a, b) {
  return a < b ? a : b;
}
function maxI(a, b) {
  return a > b ? a : b;
}
function measureInk(g, s) {
  if (!s) return { left: 0, top: 0, w: 0, h: 0, right: -1 };
  const [bx, by, bw, bh] = g.getTextBounds(s, 0, 35);
  if (bw === 0 || bh === 0) return { left: 0, top: 0, w: 0, h: 0, right: -1 };
  return { left: bx, top: by - 35, w: bw, h: bh, right: bx + bw - 1 };
}
function textL(g, s, leftX, bandY, bandH, color, fontId) {
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = leftX - b.left;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s });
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
function textR(g, s, rightX, bandY, bandH, color, fontId) {
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  g.setTextColor(color);
  const cx = rightX - b.right;
  const cy = bandY + Math.trunc((bandH - b.h) / 2) - b.top;
  g.setCursor(cx, cy);
  g.print(s);
  g._textBoxes.push({ left: cx + b.left, top: cy + b.top, right: cx + b.right, bottom: cy + b.top + b.h - 1, text: s });
}
function textC(g, s, x0, w, y0, h, color, fontId) {
  g.setFont(fontPtr(fontId));
  const b = measureInk(g, s);
  if (b.w <= 0) return;
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left;
  if (x < x0) x = x0;
  g.setTextColor(color);
  const cy = y0 + Math.trunc((h - b.h) / 2) - b.top;
  g.setCursor(x, cy);
  g.print(s);
  g._textBoxes.push({ left: x + b.left, top: cy + b.top, right: x + b.left + b.w - 1, bottom: cy + b.top + b.h - 1, text: s });
}

function box(g, x, y, w, h, c) {
  let x1 = minI(160, x + w);
  let y1 = minI(80, y + h);
  let bx = maxI(0, x);
  let by = maxI(0, y);
  if (x1 > bx && y1 > by) g.fillRect(bx, by, x1 - bx, y1 - by, c);

}

function vuColumn(g, x, segs, onColor, offColor) {
  for (let i = 0; i < 25; i++) {
    let fromBottom = 24 - i;
    let c = fromBottom < segs ? onColor : offColor;
    box(g, x, 16 + i * 2, 13, 1, c);
  }

}

function drawD2Data(g, pal, d) {
  g.setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  
  textC(g, "CPU", 0, 30, 4, 11, pal.label, F_6X10);
  textC(g, "MEM", 22, 30, 4, 11, pal.label, F_6X10);
  let cpu = minI(100, maxI(0, d.cpu));
  let mem = minI(100, maxI(0, d.mem));
  
  let segsC = minI(25, maxI(0, divI(cpu * 25 + 99, 100)));
  let segsM = minI(25, maxI(0, divI(mem * 25 + 99, 100)));
  vuColumn(g, 9, segsC, pal.pink, pal.track);
  vuColumn(g, 31, segsM, pal.cyan, pal.track);

  textC(g, d.tempText, 0, 52, 67, 11, pal.text, F_6X10);
  box(g, 53, 5, 1, 71, pal.track);

  
  let clockW = measureW(g, d.clockText, F_6X13B);
  let clockLeft = clockW > 0 ? (156 - clockW + 1) : 157;
  let maxNameW = clockLeft - 8 - 60;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText ? d.nameText : "--", maxNameW, 60, 4, 12, pal.pink, F_7X13B);
  textR(g, d.clockText, 156, 4, 12, pal.text, F_6X13B);
  box(g, 60, 18, 97, 1, pal.track);

  
  textL(g, d.cpuText, 60, 22, 20, pal.pink, F_10X20);
  textL(g, d.memText, 60, 43, 20, pal.cyan, F_10X20);

  
  box(g, 58, 65, 100, 14, pal.panel);
  box(g, 58, 65, 3, 14, pal.pink);
  g.setFont(fontPtr(F_6X13B));
  let ipFont = F_6X13B;
  if (measureInk(g, d.ipText).w > 90) ipFont = F_5X8;
  textL(g, d.ipText, 64, 65, 14, pal.text, ipFont);

  g.setTextWrap(true);

}

export function runD2Scene(g, pal, d) {
  return drawD2Data(g, pal, d);
}
