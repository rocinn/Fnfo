#!/usr/bin/env node
/**
 * 将仓库 dist/bin-v<版本>/ 中的固件同步到官网 public/firmware/，并生成 manifest.json。
 * 这样网页刷机从同源 HTTPS 加载 bin，不依赖访客直连 GitHub（国内更稳、不受 Release CORS 影响）。
 *
 * 用法：
 *   node scripts/sync-firmware.mjs              # 仅同步最新一个版本（默认，避免静态包过大）
 *   node scripts/sync-firmware.mjs --version 2.3.16
 *   node scripts/sync-firmware.mjs --all
 */

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const APP_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const DIST_DIR = path.resolve(APP_DIR, '../dist')
const OUT_DIR = path.join(APP_DIR, 'public/firmware')

const args = process.argv.slice(2)
const all = args.includes('--all')
const vIdx = args.indexOf('--version')
const onlyVersion = vIdx >= 0 ? args[vIdx + 1] : null

function parseSemver(v) {
  const m = v.split('.').map(Number)
  return [m[0] || 0, m[1] || 0, m[2] || 0]
}

function compareSemverDesc(a, b) {
  const pa = parseSemver(a)
  const pb = parseSemver(b)
  for (let i = 0; i < 3; i++) {
    if (pa[i] !== pb[i]) return pb[i] - pa[i]
  }
  return 0
}

if (!fs.existsSync(DIST_DIR)) {
  console.error(`找不到固件产物目录：${DIST_DIR}`)
  process.exit(1)
}

const found = []
for (const entry of fs.readdirSync(DIST_DIR, { withFileTypes: true })) {
  if (!entry.isDirectory() || !entry.name.startsWith('bin-v')) continue
  const version = entry.name.slice('bin-v'.length)
  if (!/^\d+\.\d+\.\d+$/.test(version)) continue
  const dir = path.join(DIST_DIR, entry.name)
  const appName = `fnfo-esp32c3-v${version}.bin`
  const mergedName = `fnfo-esp32c3-v${version}-merged.bin`
  const sumName = `fnfo-esp32c3-v${version}-SHA256SUMS.txt`
  const appPath = path.join(dir, appName)
  const mergedPath = path.join(dir, mergedName)
  if (!fs.existsSync(appPath) || !fs.existsSync(mergedPath)) continue

  const hashes = {}
  const sumPath = path.join(dir, sumName)
  if (fs.existsSync(sumPath)) {
    for (const line of fs.readFileSync(sumPath, 'utf8').split(/\r?\n/)) {
      const m = line.trim().match(/^([0-9a-fA-F]{64})\s+\*?(.+)$/)
      if (m) hashes[m[2]] = m[1].toLowerCase()
    }
  }

  found.push({
    version,
    tag: entry.name,
    app: { name: appName, abs: appPath, size: fs.statSync(appPath).size, sha256: hashes[appName] || '' },
    merged: { name: mergedName, abs: mergedPath, size: fs.statSync(mergedPath).size, sha256: hashes[mergedName] || '' },
  })
}

found.sort((a, b) => compareSemverDesc(a.version, b.version))
let selected = all ? found : found.slice(0, 1)
if (onlyVersion) {
  selected = found.filter((f) => f.version === onlyVersion)
  if (selected.length === 0) {
    console.error(`未找到固件版本 ${onlyVersion}`)
    process.exit(1)
  }
}
if (selected.length === 0) {
  console.error('dist/ 下没有可用的 fnfo-esp32c3 bin 产物')
  process.exit(1)
}

fs.mkdirSync(OUT_DIR, { recursive: true })
const keepNames = new Set(['manifest.json'])
for (const item of selected) {
  for (const part of [item.app, item.merged]) {
    fs.copyFileSync(part.abs, path.join(OUT_DIR, part.name))
    keepNames.add(part.name)
  }
}
// 清理不再选中的旧固件 bin，避免 public 目录残留过期大文件
for (const f of fs.readdirSync(OUT_DIR)) {
  if (f.endsWith('.bin') && f.startsWith('fnfo-esp32c3-') && !keepNames.has(f)) {
    fs.unlinkSync(path.join(OUT_DIR, f))
  }
}

const manifest = {
  chipFamily: 'ESP32-C3',
  defaultVersion: selected[0].version,
  versions: selected.map((item) => ({
    version: item.version,
    tag: item.tag,
    app: { url: `/firmware/${item.app.name}`, size: item.app.size, sha256: item.app.sha256 },
    merged: { url: `/firmware/${item.merged.name}`, size: item.merged.size, sha256: item.merged.sha256 },
  })),
}
fs.writeFileSync(path.join(OUT_DIR, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n')
console.log(`已同步固件版本：${selected.map((s) => s.version).join(', ')} -> ${path.relative(process.cwd(), OUT_DIR)}`)
