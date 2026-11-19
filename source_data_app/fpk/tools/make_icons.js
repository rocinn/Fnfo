#!/usr/bin/env node
// -*- coding: utf-8 -*-
/*
 * 生成 fpk 应用图标 ICON_256.PNG / ICON.PNG（64x64），并同步 app/ui/images 副本。
 *
 * make_icons.py 的 Node 等价实现（本机无 Python 时使用），两者逻辑须保持一致。
 * 零第三方依赖（内置 zlib + 手写 PNG）。文字由 stamp_ip_text.ps1 用系统字体
 * （GDI+）渲染——不用手绘字形，保证是标准字。其余为 Fluent 风格设计
 * （256 坐标系，3x 超采样渲染）：
 *   - 圆角方形图标（四角透明），对角青蓝渐变底 #0E7C8C -> #106EBC，顶部高光
 *   - 白色面板（垂直渐变）带柔和投影 = 小屏正面，内嵌深色 OLED 屏（垂直渐变）
 *   - 面板下方 6 条竖向透气孔
 *   - 屏内「IP」（青色 #2ED3EE，系统字体实色文字，无辉光）
 *
 * 用法：node make_icons.js [输出目录]
 */

"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const zlib = require("zlib");
const { execFileSync } = require("child_process");

const SIZE = 256;
const SS = 3;
const S = SIZE * SS; // 768 超采样画布

const R_TILE = 57;                      // 图标圆角半径（256 空间）
const FRONT = [24, 24, 232, 232, 44];   // 白色面板（小屏正面）x0,y0,x1,y1,r
const SCREEN = [44, 44, 212, 162, 18];  // OLED 屏
const VENT_COLOR = [17, 45, 69];        // #112D45
const VENTS = [[64, 183, 72, 211, 4], [88, 183, 96, 211, 4], [112, 183, 120, 211, 4],
               [136, 183, 144, 211, 4], [160, 183, 168, 211, 4], [184, 183, 192, 211, 4]]; // 竖向透气孔（居中聚拢）

const TEAL0 = [14, 124, 140];
const TEAL1 = [16, 110, 188];
const CARD0 = [255, 255, 255];
const CARD1 = [221, 241, 250];
const SCR0 = [12, 26, 41];
const SCR1 = [18, 48, 73];
const SHADOW = [6, 42, 58];

const OUT_DIR = process.argv[2]
    || path.join(__dirname, "..", "esp32-oled-bridge");

const canvas = [];
for (let i = 0; i < S; i++) canvas.push(Buffer.alloc(4 * S));


function ss(v) {
    return Math.round(v * SS);
}


function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
}


function mix(c0, c1, t) {
    t = clamp(t, 0.0, 1.0);
    return [Math.floor(c0[0] + (c1[0] - c0[0]) * t),
            Math.floor(c0[1] + (c1[1] - c0[1]) * t),
            Math.floor(c0[2] + (c1[2] - c0[2]) * t)];
}


function rr_cov(px, py, box) {
    // 圆角矩形 SDF 覆盖率（SS 空间坐标，约 1SS 像素抗锯齿）。
    const x0 = box[0], y0 = box[1], x1 = box[2], y1 = box[3], r = box[4];
    const cxm = (x0 + x1) / 2.0;
    const cym = (y0 + y1) / 2.0;
    const hw = (x1 - x0) / 2.0 - r;
    const hh = (y1 - y0) / 2.0 - r;
    const qx = Math.max(Math.abs(px - cxm) - hw, 0.0);
    const qy = Math.max(Math.abs(py - cym) - hh, 0.0);
    const d = Math.sqrt(qx * qx + qy * qy) + Math.min(Math.max(qx, qy), 0.0) - r;
    return clamp(0.5 - d, 0.0, 1.0);
}


function blend_px(img, x, y, r, g, b, a) {
    // premultiplied over：src 先预乘再叠到 dst。
    const row = img[y];
    const i = 4 * x;
    const ia = 255 - a;
    row[i] = Math.min(255, Math.floor((r * a + 127) / 255) + Math.floor((row[i] * ia) / 255));
    row[i + 1] = Math.min(255, Math.floor((g * a + 127) / 255) + Math.floor((row[i + 1] * ia) / 255));
    row[i + 2] = Math.min(255, Math.floor((b * a + 127) / 255) + Math.floor((row[i + 2] * ia) / 255));
    row[i + 3] = Math.min(255, a + Math.floor((row[i + 3] * ia) / 255));
}


function paint(img, x0, y0, x1, y1, shader) {
    // shader(px, py) -> [r, g, b, a]（直色 + alpha）或 null，按覆盖率混合。
    for (let y = Math.max(0, y0); y < Math.min(S, y1); y++) {
        for (let x = Math.max(0, x0); x < Math.min(S, x1); x++) {
            const c = shader(x + 0.5, y + 0.5);
            if (c === null) continue;
            blend_px(img, x, y, c[0], c[1], c[2], c[3]);
        }
    }
}


function make_layer() {
    const layer = [];
    for (let i = 0; i < S; i++) layer.push(Buffer.alloc(4 * S));
    return layer;
}


function composite(img, layer, x0, y0, x1, y1) {
    for (let y = Math.max(0, y0); y < Math.min(S, y1); y++) {
        const drow = img[y];
        const srow = layer[y];
        for (let x = Math.max(0, x0); x < Math.min(S, x1); x++) {
            const i = 4 * x;
            const sa = srow[i + 3];
            if (sa === 0) continue;
            const ia = 255 - sa;
            drow[i] = Math.min(255, srow[i] + Math.floor((drow[i] * ia) / 255));
            drow[i + 1] = Math.min(255, srow[i + 1] + Math.floor((drow[i + 1] * ia) / 255));
            drow[i + 2] = Math.min(255, srow[i + 2] + Math.floor((drow[i + 2] * ia) / 255));
            drow[i + 3] = Math.min(255, sa + Math.floor((drow[i + 3] * ia) / 255));
        }
    }
}


function blur(img, x0, y0, x1, y1, r, passes = 2) {
    // 区域盒式模糊（滑动窗口，可迭代多次近似高斯）。
    x0 = Math.max(0, x0);
    y0 = Math.max(0, y0);
    x1 = Math.min(S, x1);
    y1 = Math.min(S, y1);
    const w = 2 * r + 1;
    for (let p = 0; p < passes; p++) {
        // 水平
        const tmp = [];
        for (let yi = 0; yi < y1 - y0; yi++) tmp.push(Buffer.alloc(4 * (x1 - x0)));
        for (let yi = 0; yi < y1 - y0; yi++) {
            const row = img[y0 + yi];
            const trow = tmp[yi];
            let s0 = 0, s1 = 0, s2 = 0, s3 = 0;
            for (let i = x0; i < Math.min(x0 + w, x1); i++) {
                s0 += row[4 * i];
                s1 += row[4 * i + 1];
                s2 += row[4 * i + 2];
                s3 += row[4 * i + 3];
            }
            for (let x = x0; x < x1; x++) {
                const j = 4 * (x - x0);
                trow[j] = Math.floor(s0 / w);
                trow[j + 1] = Math.floor(s1 / w);
                trow[j + 2] = Math.floor(s2 / w);
                trow[j + 3] = Math.floor(s3 / w);
                const out_i = x - r;
                const in_i = x + r + 1;
                if (x0 <= out_i && out_i < x1) {
                    s0 -= row[4 * out_i];
                    s1 -= row[4 * out_i + 1];
                    s2 -= row[4 * out_i + 2];
                    s3 -= row[4 * out_i + 3];
                }
                if (x0 <= in_i && in_i < x1) {
                    s0 += row[4 * in_i];
                    s1 += row[4 * in_i + 1];
                    s2 += row[4 * in_i + 2];
                    s3 += row[4 * in_i + 3];
                }
            }
        }
        for (let yi = 0; yi < y1 - y0; yi++) {
            img[y0 + yi].set(tmp[yi], 4 * x0);
        }
        // 垂直
        const tmpv = [];
        for (let xi = 0; xi < x1 - x0; xi++) tmpv.push(Buffer.alloc(4 * (y1 - y0)));
        for (let xi = 0; xi < x1 - x0; xi++) {
            const x = x0 + xi;
            const tcol = tmpv[xi];
            let s0 = 0, s1 = 0, s2 = 0, s3 = 0;
            for (let y = y0; y < Math.min(y0 + w, y1); y++) {
                s0 += img[y][4 * x];
                s1 += img[y][4 * x + 1];
                s2 += img[y][4 * x + 2];
                s3 += img[y][4 * x + 3];
            }
            for (let y = y0; y < y1; y++) {
                const j = 4 * (y - y0);
                tcol[j] = Math.floor(s0 / w);
                tcol[j + 1] = Math.floor(s1 / w);
                tcol[j + 2] = Math.floor(s2 / w);
                tcol[j + 3] = Math.floor(s3 / w);
                const out_y = y - r;
                const in_y = y + r + 1;
                if (y0 <= out_y && out_y < y1) {
                    s0 -= img[out_y][4 * x];
                    s1 -= img[out_y][4 * x + 1];
                    s2 -= img[out_y][4 * x + 2];
                    s3 -= img[out_y][4 * x + 3];
                }
                if (y0 <= in_y && in_y < y1) {
                    s0 += img[in_y][4 * x];
                    s1 += img[in_y][4 * x + 1];
                    s2 += img[in_y][4 * x + 2];
                    s3 += img[in_y][4 * x + 3];
                }
            }
        }
        for (let xi = 0; xi < x1 - x0; xi++) {
            const x = x0 + xi;
            const tcol = tmpv[xi];
            for (let yi = 0; yi < y1 - y0; yi++) {
                img[y0 + yi].set(tcol.subarray(4 * yi, 4 * yi + 4), 4 * x);
            }
        }
    }
}


function tile_shader(px, py) {
    const cov = rr_cov(px, py, [0, 0, ss(256), ss(256), ss(R_TILE)]);
    if (cov <= 0) return null;
    const t = (px + py) / (2.0 * S);
    const c = mix(TEAL0, TEAL1, t);
    return [c[0], c[1], c[2], Math.floor(255 * cov)];
}


function sheen_shader(py) {
    if (py >= ss(84)) return null;
    const a = Math.floor(255 * 0.3 * (1.0 - py / ss(84)));
    if (a <= 0) return null;
    return [255, 255, 255, a];
}


function vgrad_shader(box, c0, c1) {
    const x0 = box[0], y0 = box[1], x1 = box[2], y1 = box[3], r = box[4];
    const ys = ss(y0), ye = ss(y1);
    const xs = ss(x0), xe = ss(x1);

    return function shader(px, py) {
        const cov = rr_cov(px, py, [xs, ys, xe, ye, ss(r)]);
        if (cov <= 0) return null;
        const t = (py - ys) / (ye - ys);
        const c = mix(c0, c1, t);
        return [c[0], c[1], c[2], Math.floor(255 * cov)];
    };
}


// 文字交给 GDI+（stamp_ip_text.ps1）用系统字体渲染，避免手绘字形。
// 超采样画布以 BGRA 原始位图文件与 PowerShell 交换，写回后继续降采样。
function stamp_text_with_font() {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "icon-stamp-"));
    const raw = path.join(dir, "canvas.bgra");
    try {
        const buf = Buffer.alloc(4 * S * S);
        let o = 0;
        for (let y = 0; y < S; y++) {
            const row = canvas[y];
            for (let x = 0; x < S; x++) {
                const i = 4 * x;
                buf[o++] = row[i + 2]; // B
                buf[o++] = row[i + 1]; // G
                buf[o++] = row[i];     // R
                buf[o++] = row[i + 3]; // A
            }
        }
        fs.writeFileSync(raw, buf);
        const ps1 = path.join(__dirname, "stamp_ip_text.ps1");
        execFileSync("powershell.exe",
                     ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, "-Raw", raw],
                     { stdio: "inherit" });
        const out = fs.readFileSync(raw);
        o = 0;
        for (let y = 0; y < S; y++) {
            const row = canvas[y];
            for (let x = 0; x < S; x++) {
                const i = 4 * x;
                row[i] = out[o + 2];     // R
                row[i + 1] = out[o + 1]; // G
                row[i + 2] = out[o];     // B
                row[i + 3] = out[o + 3]; // A
                o += 4;
            }
        }
    } finally {
        fs.rmSync(dir, { recursive: true, force: true });
    }
}


function render() {
    const ss_tile = [0, 0, ss(256), ss(256), ss(R_TILE)];
    // 1. 青蓝渐变圆角底
    paint(canvas, 0, 0, S, S, tile_shader);
    // 2. 顶部高光（裁剪进圆角）
    paint(canvas, 0, 0, S, ss(84),
          (px, py) => (rr_cov(px, py, ss_tile) > 0.5 ? sheen_shader(py) : null));
    // 3. 白色面板投影（偏移 + 模糊）
    const layer = make_layer();
    const fx = FRONT[0], fy = FRONT[1], fx2 = FRONT[2], fy2 = FRONT[3], fr = FRONT[4];
    const shadow_box = [ss(fx), ss(fy) + ss(14), ss(fx2), ss(fy2) + ss(14), ss(fr)];
    paint(layer, shadow_box[0], shadow_box[1], shadow_box[2], shadow_box[3],
          (px, py) => {
              const cov = rr_cov(px, py, shadow_box);
              if (cov <= 0) return null;
              return [SHADOW[0], SHADOW[1], SHADOW[2], Math.floor(89 * cov)];
          });
    blur(layer, ss(fx) - ss(40), ss(fy) - ss(20), ss(fx2) + ss(40), ss(fy2) + ss(56), ss(12), 2);
    composite(canvas, layer, 0, 0, S, S);
    // 4. 白色面板（白色渐变）
    paint(canvas, ss(fx), ss(fy), ss(fx2), ss(fy2), vgrad_shader(FRONT, CARD0, CARD1));
    // 6. OLED 屏（深色渐变）
    const sx = SCREEN[0], sy = SCREEN[1], sx2 = SCREEN[2], sy2 = SCREEN[3];
    paint(canvas, ss(sx), ss(sy), ss(sx2), ss(sy2), vgrad_shader(SCREEN, SCR0, SCR1));
    // 6.5 竖向透气孔
    for (const vbox of VENTS) {
        paint(canvas, ss(vbox[0]), ss(vbox[1]), ss(vbox[2]), ss(vbox[3]),
              (px, py) => {
                  const cov = rr_cov(px, py, [ss(vbox[0]), ss(vbox[1]), ss(vbox[2]), ss(vbox[3]), ss(vbox[4])]);
                  if (cov <= 0) return null;
                  return [VENT_COLOR[0], VENT_COLOR[1], VENT_COLOR[2], Math.floor(255 * cov)];
              });
    }
}


function downsample(src, factor) {
    // alpha 预乘的 box 降采样，圆角边缘干净。
    const n = src.length / factor;
    const out = [];
    for (let i = 0; i < n; i++) out.push(Buffer.alloc(4 * n));
    for (let y = 0; y < n; y++) {
        for (let x = 0; x < n; x++) {
            let r = 0, g = 0, b = 0, a = 0;
            for (let dy = 0; dy < factor; dy++) {
                const row = src[y * factor + dy];
                const base = 4 * x * factor;
                for (let dx = 0; dx < factor; dx++) {
                    const i = base + 4 * dx;
                    const pa = row[i + 3];
                    r += row[i] * pa;
                    g += row[i + 1] * pa;
                    b += row[i + 2] * pa;
                    a += pa;
                }
            }
            const o = 4 * x;
            if (a === 0) {
                out[y][o + 3] = 0;
            } else {
                out[y][o] = Math.min(255, Math.floor(r / a));
                out[y][o + 1] = Math.min(255, Math.floor(g / a));
                out[y][o + 2] = Math.min(255, Math.floor(b / a));
                out[y][o + 3] = Math.min(255, Math.floor(a / (factor * factor)));
            }
        }
    }
    return out;
}


const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
        let c = n;
        for (let k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
        t[n] = c >>> 0;
    }
    return t;
})();


function crc32(buf) {
    let c = 0xFFFFFFFF;
    for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
}


function write_png(file, w, h, rows) {
    const raw_parts = [];
    for (const r of rows) raw_parts.push(Buffer.from([0]), r);
    const raw = Buffer.concat(raw_parts);

    function chunk(tag, data) {
        const head = Buffer.alloc(4);
        head.writeUInt32BE(data.length, 0);
        const crc = Buffer.alloc(4);
        crc.writeUInt32BE(crc32(Buffer.concat([tag, data])), 0);
        return Buffer.concat([head, tag, data, crc]);
    }
    const ihdr = Buffer.alloc(13);
    ihdr.writeUInt32BE(w, 0);
    ihdr.writeUInt32BE(h, 4);
    ihdr[8] = 8;   // bit depth
    ihdr[9] = 6;   // color type RGBA
    const png = Buffer.concat([
        Buffer.from([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]),
        chunk(Buffer.from("IHDR", "ascii"), ihdr),
        chunk(Buffer.from("IDAT", "ascii"), zlib.deflateSync(raw, { level: 9 })),
        chunk(Buffer.from("IEND", "ascii"), Buffer.alloc(0)),
    ]);
    fs.writeFileSync(file, png);
}


function main() {
    render();
    stamp_text_with_font();
    fs.mkdirSync(OUT_DIR, { recursive: true });
    const img256 = downsample(canvas, SS);
    const img64 = downsample(img256, 4);
    write_png(path.join(OUT_DIR, "ICON_256.PNG"), SIZE, SIZE, img256);
    write_png(path.join(OUT_DIR, "ICON.PNG"), 64, 64, img64);
    const ui_img = path.join(OUT_DIR, "app", "ui", "images");
    fs.mkdirSync(ui_img, { recursive: true });
    write_png(path.join(ui_img, "icon_64.png"), 64, 64, img64);
    write_png(path.join(ui_img, "icon_256.png"), SIZE, SIZE, img256);
    console.log("icons written to %s (含 app/ui/images/)", path.normalize(OUT_DIR));
}

main();
