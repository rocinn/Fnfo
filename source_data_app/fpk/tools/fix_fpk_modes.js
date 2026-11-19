#!/usr/bin/env node
/**
 * 修正 fnpack 在 Windows 上打包丢失的可执行位（Node 版，与 fix_fpk_modes.py 等价，
 * 供没有 Python 的环境使用）。
 *
 * fnpack 在 Windows 上生成的 .fpk 内所有文件均为 666 / 目录 777，cmd/ 下的
 * 生命周期脚本没有可执行位，可能导致应用在 fnOS 上无法启动。本脚本把
 * .fpk（外层 tar.gz）以及其中 app.tgz（内层 tar.gz）的权限规范化：
 *   - cmd/ 下脚本、*.sh、*.py  -> 755
 *   - 其余文件                 -> 644
 *   - 目录                     -> 755
 *
 * 采用原位改写 tar 头的方式：只重写 mode/uid/gid/size/chksum 字段并同步成员数据，
 * 其余字节（名称、mtime、ustar 标记等）保持 fnpack 原样。
 *
 * 用法：node fix_fpk_modes.js [xxx.fpk]    # 缺省取当前目录唯一的 *.fpk
 */
const fs = require("fs");
const zlib = require("zlib");

// w 字节数字字段：(w-1) 位八进制数字 + NUL 结尾
const octField = (n, w) => n.toString(8).padStart(w - 1, "0") + "\0";

function parseOct(buf, off, len) {
  const s = buf.toString("ascii", off, off + len).replace(/\0.*$/, "").trim();
  return s ? parseInt(s, 8) : 0;
}

function fixTar(buf) {
  const out = [];
  let pos = 0;
  for (;;) {
    const hdr = buf.slice(pos, pos + 512);
    if (hdr.length < 512 || hdr.every(b => b === 0)) break;   // 到零块即结束
    // 校验原始头 chksum；无效块（fnpack 会在 tar 里掺入非成员数据块）直接丢弃，
    // 与 Python tarfile 重写的行为一致（后者对坏块静默跳过）
    let stored = parseOct(hdr, 148, 8), sum = 0;
    for (let i = 0; i < 512; i++) sum += i >= 148 && i < 156 ? 0x20 : hdr[i];
    if (sum !== stored) { pos += 512; continue; }
    const name0 = hdr.toString("utf8", 0, 100).replace(/\0.*$/, "");
    const prefix = hdr.toString("utf8", 345, 500).replace(/\0.*$/, "");
    const name = prefix ? prefix + "/" + name0 : name0;   // ustar prefix 拼接
    if (!name0) { pos += 512; continue; }
    const typeflag = String.fromCharCode(hdr[156]);
    const isDir = typeflag === "5";
    const isFile = typeflag === "0" || typeflag === "\0";
    let size = parseOct(hdr, 124, 12);
    let content = buf.slice(pos + 512, pos + 512 + size);
    if (content.length < size) throw new Error("tar 数据截断: " + name);

    const base = name.split("/").pop();
    let mode;
    if (isDir) mode = 0o755;
    else if (isFile && (name.startsWith("cmd/") || base.endsWith(".sh") || base.endsWith(".py"))) mode = 0o755;
    else if (isFile) mode = 0o644;
    else mode = parseOct(hdr, 100, 8);   // 符号链接等其余类型保持原权限

    if (isFile && name === "app.tgz") {  // 内层包递归修正
      const inner = fixTar(zlib.gunzipSync(content));
      content = zlib.gzipSync(inner, { level: 6 });
      size = content.length;
    }

    const nh = Buffer.from(hdr);         // 复制头部，原位改写
    if (isFile || isDir) {
      nh.write(octField(mode, 8), 100, "ascii");   // mode
      nh.write(octField(0, 8), 108, "ascii");      // uid
      nh.write(octField(0, 8), 116, "ascii");      // gid
    }
    if (isFile) nh.write(octField(size, 12), 124, "ascii");
    nh.fill(0x20, 148, 156);                     // chksum 字段先填空格
    sum = 0;
    for (const b of nh) sum += b;
    nh.write(sum.toString(8).padStart(6, "0") + "\0 ", 148, "ascii");
    out.push(nh, content);
    const pad = (512 - (size % 512)) % 512;
    if (pad) out.push(Buffer.alloc(pad));
    pos += 512 + Math.ceil(size / 512) * 512;
  }
  out.push(Buffer.alloc(1024));          // 标准结束：两个零块
  return Buffer.concat(out);
}

function main() {
  let fpk = process.argv[2];
  if (!fpk) {
    const cands = fs.readdirSync(".").filter(f => f.endsWith(".fpk"));
    if (cands.length !== 1) {
      console.error(`错误：当前目录下 *.fpk 数量不是 1 个（${cands}），请显式指定文件`);
      process.exit(1);
    }
    fpk = cands[0];
  }
  let data = fs.readFileSync(fpk);
  if (data[0] === 0x1f && data[1] === 0x8b) data = zlib.gunzipSync(data);
  const fixed = fixTar(data);
  const tmp = fpk + ".tmp";
  fs.writeFileSync(tmp, zlib.gzipSync(fixed, { level: 6 }));
  fs.renameSync(tmp, fpk);
  console.log(`OK: 已修正可执行位 -> ${fpk}`);
}

main();
