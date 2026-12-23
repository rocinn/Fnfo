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
  const b = measureInk(g, s);
  return b.w <= 64 ? F_6X13B : F_5X8;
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

function absI(a) { return a < 0 ? -a : a; 
}

function mx(x, m) { return m ? 160 - x : x; 
}

function box(g, x, y, w, h, c) {
  let x1 = minI(160, x + w);
  let y1 = minI(80, y + h);
  let bx = maxI(0, x);
  let by = maxI(0, y);
  if (x1 > bx && y1 > by) g.fillRect(bx, by, x1 - bx, y1 - by, c);

}

function fillTri(g, x0, y0, x1, y1, x2, y2, c) {
  let minX = maxI(0, minI(x0, minI(x1, x2)));
  let maxX = minI(159, maxI(x0, maxI(x1, x2)));
  let minY = maxI(0, minI(y0, minI(y1, y2)));
  let maxY = minI(79, maxI(y0, maxI(y1, y2)));
  for (let y = minY; y <= maxY; y++) {
    let runX = -1;
    for (let x = minX; x <= maxX + 1; x++) {
      let inside = false;
      if (x <= maxX) {
        let w0 = (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0);
        let w1 = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1);
        let w2 = (x0 - x2) * (y - y2) - (y0 - y2) * (x - x2);
        inside = (w0 >= 0 && w1 >= 0 && w2 >= 0) || (w0 <= 0 && w1 <= 0 && w2 <= 0);
      }
      if (inside && runX < 0) runX = x;
      if (!inside && runX >= 0) {
        box(g, runX, y, x - runX, 1, c);
        runX = -1;
      }
    }
  }

}

function isqrt(n) {
  if (n <= 0) return 0;
  let lo = 0;
  let hi = 256;
  while (lo < hi) {
    let mid = divI(lo + hi + 1, 2);
    if (mid * mid <= n) lo = mid;
    else hi = mid - 1;
  }
  return lo;

}

function disc(g, cx, cy, r, c) {
  for (let dy = -r; dy <= r; dy++) {
    let s = isqrt(r * r - dy * dy);
    box(g, cx - s, cy + dy, 2 * s + 1, 1, c);
  }

}

function seg(g, x0, y0, x1, y1, th, c) {
  let dx = absI(x1 - x0);
  let dy = -absI(y1 - y0);
  let sx = x0 < x1 ? 1 : -1;
  let sy = y0 < y1 ? 1 : -1;
  let err = dx + dy;
  let half = divI(th, 2);
  while (true) {
    box(g, x0 - half, y0 - half, th, th, c);
    if (x0 == x1 && y0 == y1) break;
    let e2 = 2 * err;
    if (e2 >= dy) { err += dy; x0 += sx; }
    if (e2 <= dx) { err += dx; y0 += sy; }
  }

}

function hexagon(g, cx, cy, rx, ry, c) {
  let hy = divI(ry, 2);
  let y0 = cy - ry;
  let y1 = cy - hy;
  let y2 = cy + hy;
  let y3 = cy + ry;
  fillTri(g, cx, cy, cx, y0, cx + rx, y1, c);
  fillTri(g, cx, cy, cx + rx, y1, cx + rx, y2, c);
  fillTri(g, cx, cy, cx + rx, y2, cx, y3, c);
  fillTri(g, cx, cy, cx, y3, cx - rx, y2, c);
  fillTri(g, cx, cy, cx - rx, y2, cx - rx, y1, c);
  fillTri(g, cx, cy, cx - rx, y1, cx, y0, c);

}

function drawSync(g, pal, d) {
  box(g, 0, 0, 160, 80, pal.bg);
  box(g, 0, 0, 160, 15, pal.panel);
  box(g, 0, 0, 3, 15, d.berserk ? pal.red : pal.lime);
  textL(g, "EVA-01", 6, 0, 15, d.berserk ? pal.red : pal.lime, F_7X13B);
  textC(g, d.berserk ? "BERSERK" : "fnOS SYNC", 46, 70, 0, 15, pal.orange, F_5X8);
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
    let c = i < segsM ? (i >= 10 ? pal.red : pal.orange) : pal.dim;
    box(g, 84 + i * 6, 51, 5, 5, c);
  }

  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFontFor(g, d.ipText));
  textC(g, "A.T.", 76, 34, 65, 14, pal.purple, F_5X8);
  textR(g, d.berserk ? "B-09" : "SYNC OK", 155, 65, 14, d.berserk ? pal.red : pal.lime, F_5X8);

}

function drawFaceSide(g, pal, m, blink, eyeCol) {
  
  fillTri(g, mx(80, m), 42, mx(80, m), 24, mx(65, m), 24, pal.purple);
  fillTri(g, mx(80, m), 42, mx(65, m), 24, mx(46, m), 32, pal.purple);
  fillTri(g, mx(80, m), 42, mx(46, m), 32, mx(38, m), 43, pal.purple);
  fillTri(g, mx(80, m), 42, mx(38, m), 43, mx(50, m), 57, pal.purple);
  fillTri(g, mx(80, m), 42, mx(50, m), 57, mx(80, m), 62, pal.purple);

  
  seg(g, mx(46, m), 32, mx(63, m), 30, 1, pal.dim);
  seg(g, mx(50, m), 57, mx(72, m), 55, 1, pal.dim);

  
  fillTri(g, mx(80, m), 33, mx(60, m), 32, mx(50, m), 37, pal.bg);
  fillTri(g, mx(80, m), 33, mx(50, m), 37, mx(54, m), 45, pal.bg);
  fillTri(g, mx(80, m), 33, mx(54, m), 45, mx(80, m), 45, pal.bg);

  if (blink) {
    seg(g, mx(55, m), 41, mx(70, m), 40, 3, eyeCol);
  } else {
    fillTri(g, mx(50, m), 37, mx(71, m), 38, mx(54, m), 44, eyeCol);
    fillTri(g, mx(71, m), 38, mx(68, m), 45, mx(54, m), 44, eyeCol);
    box(g, mx(63, m), 39, 2, 4, pal.bg);
    
    box(g, mx(57, m), 47, 2, 2, eyeCol);
  }

  
  seg(g, mx(43, m), 46, mx(51, m), 55, 3, pal.lime);

  
  fillTri(g, mx(33, m), 55, mx(44, m), 56, mx(38, m), 62, pal.orange);

}

function drawShoulderHint(g, pal, m) {
  fillTri(g, mx(10, m), 62, mx(15, m), 21, mx(25, m), 23, pal.dim);
  fillTri(g, mx(13, m), 58, mx(17, m), 27, mx(21, m), 28, pal.lime);

}

function drawFace(g, pal, d) {
  box(g, 0, 0, 160, 80, pal.bg);
  for (let i = 0; i < 4; i++) {
    box(g, 0, 21 + i * 12, 160, 1, pal.panel);
  }

  box(g, 0, 0, 160, 15, pal.panel);
  box(g, 0, 0, 3, 15, d.berserk ? pal.red : pal.purple);
  textL(g, "初号机", 6, 0, 15, d.berserk ? pal.red : pal.lime, F_WQY12);
  textC(g, "TEST TYPE", 50, 62, 0, 15, pal.text, F_5X8);
  textR(g, d.berserk ? "B-09" : "STANDBY", 154, 0, 15, d.berserk ? pal.red : pal.orange, F_5X8);

  drawShoulderHint(g, pal, 0);
  drawShoulderHint(g, pal, 1);

  let eyeCol = d.berserk ? pal.red : pal.lime;
  drawFaceSide(g, pal, 0, d.blink, eyeCol);
  drawFaceSide(g, pal, 1, d.blink, eyeCol);

  
  fillTri(g, 73, 28, 80, 3, 80, 28, pal.purple);
  fillTri(g, 80, 28, 80, 3, 87, 28, pal.purple);
  seg(g, 80, 8, 77, 25, 1, pal.text);
  
  fillTri(g, 72, 28, 80, 24, 80, 28, pal.lime);
  fillTri(g, 80, 28, 80, 24, 88, 28, pal.lime);

  
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.purple);
  let ipFont = ipFontFor(g, d.ipText);
  textL(g, d.ipText, 5, 65, 14, pal.text, ipFont);
  if (ipFont == F_6X13B) disc(g, 80, 72, 2, d.beat ? (d.berserk ? pal.red : pal.lime) : pal.dim);
  textR(g, d.berserk ? "暴走" : "LINK OK", 155, 65, 14, d.berserk ? pal.red : pal.lime, d.berserk ? F_WQY12 : F_5X8);

}

function drawAlert(g, pal, d) {
  box(g, 0, 0, 160, 80, pal.bg);
  
  box(g, 0, 0, 160, 6, pal.orange);
  for (let i = -1; i < 22; i++) {
    seg(g, i * 8, 5, i * 8 + 5, 0, 2, pal.panel);
  }

  
  box(g, 0, 7, 160, 17, pal.panel);
  box(g, 0, 7, 42, 17, pal.red);
  textC(g, "警报", 0, 42, 7, 17, pal.text, F_WQY14);
  textL(g, "使徒警报", 48, 7, 17, pal.orange, F_WQY14);
  textR(g, "BLUE", 155, 7, 17, pal.lime, F_6X13B);

  
  let ringCol = d.beat ? pal.orange : pal.red;
  hexagon(g, 35, 44, 23, 20, ringCol);
  hexagon(g, 35, 44, 17, 15, pal.bg);
  hexagon(g, 35, 44, 10, 9, pal.orange);
  disc(g, 35, 44, 4, pal.lime);
  seg(g, 7, 44, 14, 44, 1, pal.lime);
  seg(g, 56, 44, 61, 44, 1, pal.lime);

  
  textL(g, "内部电源", 66, 26, 13, pal.orange, F_WQY12);
  textR(g, "BAT", 154, 26, 13, pal.dim, F_5X8);
  textL(g, d.timerText, 65, 39, 22, d.berserk ? pal.red : pal.lime, F_10X20);

  
  let batH = minI(18, maxI(0, divI(d.remainSec * 18, 300)));
  box(g, 139, 40, 11, 20, pal.dim);
  box(g, 140, 41, 9, 18, pal.bg);
  let fillH = minI(18, maxI(0, divI(d.remainSec * 18, 300)));
  box(g, 140, 59 - fillH, 9, fillH, batH <= 5 ? pal.red : pal.lime);
  box(g, 142, 38, 5, 2, pal.dim);

  
  box(g, 0, 64, 160, 16, pal.panel);
  box(g, 0, 64, 160, 1, pal.red);
  textL(g, "MAGI 3/3", 5, 65, 14, pal.lime, F_6X13B);
  textC(g, "AT.F", 70, 32, 65, 14, pal.orange, F_5X8);
  textR(g, d.berserk ? "B-09" : "CODE 801", 155, 65, 14, d.berserk ? pal.red : pal.orange, F_5X8);

}

function drawEvaFrame(g, page, pal, d) {
  if (page == 1) drawFace(g, pal, d);
  else if (page == 2) drawAlert(g, pal, d);
  else drawSync(g, pal, d);

  if (d.berserk) {
    let bc = d.beat ? pal.red : pal.orange;
    box(g, 0, 0, 160, 2, bc);
    box(g, 0, 78, 160, 2, bc);
    box(g, 0, 0, 2, 80, bc);
    box(g, 158, 0, 2, 80, bc);
  }

}

export function runEvaScene(g, page, pal, d) {
  return drawEvaFrame(g, page, pal, d);
}
