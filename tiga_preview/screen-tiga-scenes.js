// 自动生成（tiga_preview/concept/generate_screen_assets.py 从正式固件头文件机械翻译），请勿手改。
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

function tinyArrow(g, x, y, down, c) {
  if (down) {
    box(g, x + 2, y, 1, 6, c);
    box(g, x, y + 5, 5, 1, c);
    box(g, x + 1, y + 6, 3, 1, c);
    box(g, x + 2, y + 7, 1, 1, c);
  } else {
    box(g, x + 2, y + 2, 1, 6, c);
    box(g, x, y + 2, 5, 1, c);
    box(g, x + 1, y + 1, 3, 1, c);
    box(g, x + 2, y, 1, 1, c);
  }

}

function heroIpFont(g, s) {
  g.setFont(fontPtr(F_10X20));
  if (measureInk(g, s).w <= 148) return F_10X20;
  g.setFont(fontPtr(F_6X13B));
  if (measureInk(g, s).w <= 140) return F_6X13B;
  return F_5X8;

}

function flatMeter(g, barY, segs, onColor, offColor) {
  for (let j = -9; j <= 9; j++) {
    let r = j < 0 ? -j : j;
    let c = r < segs ? onColor : offColor;
    box(g, 78 + j * 4, barY, 4, 3, c);
  }

}

function drawTigaData(g, pal, d) {
  g.setTextWrap(false);
  box(g, 0, 0, 160, 80, pal.bg);

  
  let clockW = measureW(g, d.clockText, F_6X13B);
  let clockLeft = clockW > 0 ? (152 - clockW + 1) : 153;
  let maxNameW = clockLeft - 8 - 8;
  if (maxNameW < 24) maxNameW = 24;
  textLFit(g, d.nameText, maxNameW, 8, 0, 13, pal.text, F_7X13B);
  textR(g, d.clockText, 152, 0, 13, pal.text, F_6X13B);
  box(g, 8, 13, 144, 1, pal.track);

  
  let cpu = minI(100, maxI(0, d.cpu));
  let mem = minI(100, maxI(0, d.mem));
  
  let segsC = cpu > 0 ? minI(10, maxI(1, divI(cpu * 10 + 50, 100))) : 0;
  let segsM = mem > 0 ? minI(10, maxI(1, divI(mem * 10 + 50, 100))) : 0;
  flatMeter(g, 21, segsC, pal.red, pal.track);
  textL(g, "CPU", 8, 17, 12, pal.red, F_7X13B);
  textR(g, d.cpuText, 152, 17, 12, pal.text, F_7X13B);

  
  flatMeter(g, 38, segsM, pal.purple, pal.track);
  textL(g, "MEM", 8, 34, 12, pal.purple, F_7X13B);
  textR(g, d.memText, 152, 34, 12, pal.text, F_7X13B);

  
  let ipFont = heroIpFont(g, d.ipText);
  textC(g, d.ipText, 0, 160, 47, 15, pal.text, ipFont);

  
  box(g, 0, 64, 160, 16, pal.panel);
  textL(g, d.tempText, 8, 64, 16, pal.text, F_6X10);
  g.setFont(fontPtr(F_5X8));
  let rb = measureInk(g, d.rxText);
  let tb = measureInk(g, d.txText);
  let netX = 152 - rb.w - tb.w - 19;
  let upX = netX + 8 + rb.w + 4;
  tinyArrow(g, netX, 68, true, pal.text);
  textL(g, d.rxText, netX + 8, 64, 16, pal.text, F_5X8);
  tinyArrow(g, upX, 68, false, pal.text);
  textL(g, d.txText, upX + 8, 64, 16, pal.text, F_5X8);

  g.setTextWrap(true);

}

export function runTigaScene(g, pal, d) {
  return drawTigaData(g, pal, d);
}
