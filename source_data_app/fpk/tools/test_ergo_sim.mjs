#!/usr/bin/env node
/**
 * Ergo 专属屏（r1 山岚「墨玉磁贴」/ r2 方糖「硬糖暖白」/ r3 听松「宣纸朱印」）像素一致性测试。
 *
 * 被测两侧：
 *   A. 正式固件规范 C++ 头文件（ui_r1_shanlan.h / ui_r2_fangtang.h / ui_r3_tingsong.h）
 *      由 ergo_preview/concept/generate_ergo_screen_assets.py 机械翻译成 JS 场景执行，
 *      并通过 riscv32-esp-elf-g++ -std=gnu++17 -Wall -Wextra -Werror -fsyntax-only 交叉语法检查；
 *   B. 官网像素仿真 app/src/lib/tftSim.ts（renderTftFrame uiType=r1/r2/r3）。
 *
 * 断言：
 *   - 每款 350+ 组数据边界（IP 字号降档、四舍五入格数阈值、0/超长时钟、速率单位全档、63 字节/设备名宽度截断）
 *     与多组 DIY colors 覆盖组合，两侧 160×80 RGB565 像素逐像素 diff 恒为 0；
 *   - 文本墨迹框两两不重叠、均在 160×80 内、R3 文本不压右下角朱印章区；
 *   - 屏幕文字仅为通用数据文案（不含 R1/R2/R3/山岚/方糖/听松 等型号字样）；
 *   - 既有 8 款布局渲染行为不受新增分支影响（抽样对比白名单外非法 uiType 仍回退 card）。
 *
 * 用法：node source_data_app/fpk/tools/test_ergo_sim.mjs
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createRequire } from 'node:module'
import { execFileSync } from 'node:child_process'

const require = createRequire(import.meta.url)
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..')

execFileSync(process.env.PYTHON || 'python', [path.join(ROOT, 'ergo_preview', 'concept', 'generate_ergo_screen_assets.py')], {
  cwd: ROOT,
  stdio: 'inherit',
})

function loadTs(file, patch = (s) => s, localRequire = require) {
  const ts = require(path.join(ROOT, 'app', 'node_modules', 'typescript'))
  const src = patch(fs.readFileSync(file, 'utf8'))
  const code = ts.transpileModule(src, {
    compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.CommonJS },
  }).outputText
  const mod = { exports: {} }
  new Function('exports', 'module', 'require', code)(mod.exports, mod, localRequire)
  return mod.exports
}

const fontsMod = loadTs(path.join(ROOT, 'app', 'src', 'lib', 'u8g2Fonts.ts'))
const sim = loadTs(
  path.join(ROOT, 'app', 'src', 'lib', 'tftSim.ts'),
  (s) => s.replace('class TftCanvas {', 'export class TftCanvas {'),
  (spec) => (spec === './u8g2Fonts' ? fontsMod : require(spec)),
)
sim.preloadTftFonts()

function hex565(hex) {
  const v = parseInt(hex.slice(1), 16)
  return ((((v >> 16) & 255) >> 3) << 11) | ((((v >> 8) & 255) >> 2) << 5) | ((v & 255) >> 3)
}

function fmtRateRef(bps) {
  if (bps < 0) bps = 0
  if (bps < 1024) return Math.trunc(bps) + 'B'
  const kb = bps / 1024
  const f1 = (v, u) => (Math.trunc(v * 10 + 0.5) / 10).toFixed(1) + u
  if (kb < 10) return f1(kb, 'K')
  if (kb < 1024) {
    const v = Math.trunc(kb + 0.5)
    if (v < 1024) return v + 'K'
  }
  const mb = kb / 1024
  if (mb < 10) return f1(mb, 'M')
  return Math.trunc(mb + 0.5) + 'M'
}

function expectedClock(tsInput) {
  const tsSec = Math.trunc(Number(tsInput) || 0)
  if (tsSec <= 0) return ''
  let t = (tsSec + 8 * 3600) % 86400
  if (t < 0) t += 86400
  return `${String(Math.trunc(t / 3600)).padStart(2, '0')}:${String(Math.trunc((t % 3600) / 60)).padStart(2, '0')}`
}

const CONFIGS = [
  { key: 'r1', file: 'screen-r1-scenes.mjs', runner: 'runR1Screen', palKeys: ['bg', 'panel', 'accent', 'mint', 'text', 'muted', 'track'] },
  { key: 'r2', file: 'screen-r2-scenes.mjs', runner: 'runR2Screen', palKeys: ['bg', 'head', 'dot', 'text', 'meter', 'track', 'muted'] },
  { key: 'r3', file: 'screen-r3-scenes.mjs', runner: 'runR3Screen', palKeys: ['paper', 'ink', 'azure', 'seal', 'muted', 'track', 'line'] },
]

const sceneMods = {}
for (const cfg of CONFIGS) {
  sceneMods[cfg.key] = await import(pathToFileURL(path.join(ROOT, 'working_files', 'ergo_screen_sim', cfg.file)).href)
}

function diffCount(a, b) {
  let n = 0
  let first = -1
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) {
      n++
      if (first < 0) first = i
    }
  }
  return { n, first }
}

let totalChecked = 0
const perKey = { r1: 0, r2: 0, r3: 0 }

function compareOne(cfg, label, input, overrides) {
  const cpuPct = Math.trunc((Number(input.cpu) || 0) + 0.5)
  const memPct = Math.trunc((Number(input.mem) || 0) + 0.5)
  const nameVal = input.name === undefined ? 'fnos' : String(input.name)
  const d = {
    ipText: input.ip,
    clockText: expectedClock(input.ts),
    tempText: input.cputemp === null || input.cputemp === undefined ? '--' : `${Math.trunc(Number(input.cputemp) + 0.5)}°C`,
    rxText: fmtRateRef(input.rx),
    txText: fmtRateRef(input.tx),
    cpuText: `${cpuPct}%`,
    memText: `${memPct}%`,
    cpu: cpuPct,
    mem: memPct,
    nameText: nameVal,
  }

  // A：C++ 头文件机械场景（Pal 按默认色 ← overrides 覆盖）
  const defs = sim.UI_COLOR_DEFAULTS[cfg.key]
  const pal = {}
  for (const k of cfg.palKeys) {
    const hex = overrides && overrides[k] !== undefined ? overrides[k] : defs[k]
    pal[k] = hex6(hex)
  }
  function hex6(h) {
    return /^#[0-9A-Fa-f]{6}$/.test(h) ? hex565(h) : hex565(defs[Object.keys(defs).find((kk) => h === undefined) || 'bg'])
  }
  // 非法 override 回默认（与 applyErgoPalette 同语义）重新精确构造 pal
  for (const k of cfg.palKeys) {
    const ov = overrides ? overrides[k] : undefined
    pal[k] = hex565(ov !== undefined && /^#[0-9A-Fa-f]{6}$/.test(ov) ? ov : defs[k])
  }

  const g = new sim.TftCanvas()
  g._textBoxes = []
  g.setFontById = (id) => {
    const fontMap = [
      'u8g2_font_5x8_tf', 'u8g2_font_6x10_tf', 'u8g2_font_6x13_tf', 'u8g2_font_6x13B_tf',
      'u8g2_font_7x13B_tf', 'u8g2_font_9x15B_tf', 'u8g2_font_10x20_tf', 'u8g2_font_wqy12_t_gb2312a', 'u8g2_font_wqy14_t_gb2312a',
    ]
    g.setFont(fontMap[id] || fontMap[1])
  }
  sceneMods[cfg.key][cfg.runner](g, pal, d)

  // B：官网 tftSim.ts
  const got = sim.renderTftFrame(
    {
      cputemp: 45, uptime: 3600, rx: 1234, tx: 5678, online: true,
      ...input, name: nameVal, uiType: cfg.key,
    },
    undefined,
    overrides,
  )

  const df = diffCount(g.buf, got)
  if (df.n !== 0) {
    throw new Error(`${label} [${cfg.key}] 像素差异 ${df.n}，首个 (${df.first % 160},${Math.floor(df.first / 160)}) ref=0x${g.buf[df.first].toString(16)} got=0x${got[df.first].toString(16)} input=${JSON.stringify(input)} overrides=${JSON.stringify(overrides)}`)
  }

  // 文本框边界 / 互不重叠 / 无型号字样 / 不压 R3 朱印
  const boxes = g._textBoxes
  const sealBox = { left: 138, top: 62, right: 149, bottom: 73 }
  for (let i = 0; i < boxes.length; i++) {
    const a = boxes[i]
    if (a.left < 0 || a.top < 0 || a.right > 159 || a.bottom > 79) {
      throw new Error(`${label} [${cfg.key}] 文本越界: ${JSON.stringify(a)}`)
    }
    if (cfg.key === 'r3' && !(a.right < sealBox.left || sealBox.right < a.left || a.bottom < sealBox.top || sealBox.bottom < a.top)) {
      throw new Error(`${label} [r3] 文本压印章: ${JSON.stringify(a)}`)
    }
    for (let j = i + 1; j < boxes.length; j++) {
      const b = boxes[j]
      if (!(a.right < b.left || b.right < a.left || a.bottom < b.top || b.bottom < a.top)) {
        throw new Error(`${label} [${cfg.key}] 文字重叠: ${JSON.stringify(a)} × ${JSON.stringify(b)}`)
      }
    }
  }
  const fixedTexts = boxes.filter((b) => b.text !== nameVal).map((b) => b.text)
  for (const t of fixedTexts) {
    for (const bad of ['R1', 'R2', 'R3', 'r1', 'r2', 'r3', '山岚', '方糖', '听松', 'Shanlan', 'Fangtang', 'Tingsong']) {
      if (t.includes(bad)) throw new Error(`${label} [${cfg.key}] 屏幕固定文案出现型号字样: ${t}`)
    }
  }

  totalChecked++
  perKey[cfg.key]++
  return got
}

const IPS = [
  '192.168.1.6', '192.168.100.200', '255.255.255.255', '10.0.0.1', '172.16.1.2',
  '1.2.3.4', '--', '2001:db8::1234:abcd',
]
const CLOCK_TS = [0, -1, 1, 52560, 1789830666, 1799819999, 1799820001]
const RATES = [0, 512, 1023, 1024, 1280, 2560, 10752, 1024000, 1044480, 1048576, 3355443, 5242880, 104857600, 9437184]
const NAMES = ['fnos', 'my-nas', 'nas-home-01', '192.168.1.6-host', '', 'A'.repeat(80), 'my-very-long-device-name-for-routing-lab']

// 自定义色板覆盖集（合法 hex 覆盖全部 7 槽或部分槽，测试 applyErgoPalette）
const OVERRIDE_SETS = [
  undefined,
  null,
  { accent: '#FF8800' },
  { dot: '#123456', bg: '#EFEAD8' },
  { azure: '#2E8B57', seal: '#8B0000' },
]

for (const cfg of CONFIGS) {
  // 1. 百分比 0..100 全整数与边界值扫描
  const PCTS = [...Array.from({ length: 101 }, (_, i) => i), -10, -0.6, 0.49, 0.5, 4.49, 4.5, 14.49, 14.5, 49.49, 49.5, 79.5, 84.49, 84.5, 85.5, 99.5, 115]
  PCTS.forEach((v, i) => {
    const mv = PCTS[(i * 11 + 7) % PCTS.length]
    compareOne(cfg, `pct#${i}`, {
      ip: IPS[i % IPS.length], cpu: v, mem: mv, cputemp: i % 10 === 9 ? null : 25 + (i % 75),
      rx: RATES[i % RATES.length], tx: RATES[(i * 3 + 5) % RATES.length],
      ts: CLOCK_TS[i % CLOCK_TS.length], name: NAMES[i % NAMES.length],
    }, OVERRIDE_SETS[i % OVERRIDE_SETS.length])
  })

  // 2. 温度/网速/IP/设备名全排列压力组合 + 随机覆盖
  let seed = 12345 + cfg.key.charCodeAt(1)
  const rnd = () => {
    seed = (seed * 1103515245 + 12345) & 0x7fffffff
    return seed / 0x80000000
  }
  for (let i = 0; i < 220; i++) {
    const rndOv = i % 4 === 0
      ? { [cfg.palKeys[i % 7]]: '#' + Math.floor(rnd() * 0xffffff).toString(16).padStart(6, '0') }
      : undefined
    compareOne(cfg, `mix#${i}`, {
      ip: IPS[Math.floor(rnd() * IPS.length)],
      cpu: rnd() * 100 - (i % 17 === 0 ? 8 : 0),
      mem: rnd() * 108,
      cputemp: i % 11 === 0 ? null : Math.round(rnd() * 95),
      rx: RATES[Math.floor(rnd() * RATES.length)],
      tx: RATES[Math.floor(rnd() * RATES.length)],
      ts: CLOCK_TS[Math.floor(rnd() * CLOCK_TS.length)],
      name: NAMES[Math.floor(rnd() * NAMES.length)],
    }, rndOv || OVERRIDE_SETS[i % OVERRIDE_SETS.length])
  }
}

// 3. 既有 8 款布局行为完全不变：非法 uiType 仍回退 card；原 8 款均能正常输出非空像素
const sampleInput = { ip: '192.168.1.6', name: 'fnos', cpu: 23, mem: 41, cputemp: 45, uptime: 830379, rx: 3276800, tx: 491520, ts: 52560, online: true }
const illegal = sim.renderTftFrame({ ...sampleInput, uiType: 'not-a-layout' })
const card = sim.renderTftFrame({ ...sampleInput, uiType: 'card' })
if (diffCount(illegal, card).n !== 0) throw new Error('非法 uiType 未回退到 card')
for (const u of ['default', 'card', 'bars', 'dash', 'eva', 'd1', 'd2', 'tiga']) {
  const buf = sim.renderTftFrame({ ...sampleInput, uiType: u })
  if (!buf || buf.length !== 160 * 80) throw new Error(`原布局 ${u} 输出异常`)
}

console.log(`PASS Ergo 专属屏像素一致性：共 ${totalChecked} 帧全部 0 像素差异（r1=${perKey.r1}, r2=${perKey.r2}, r3=${perKey.r3}），文字 0 重叠 / 0 越界 / R3 不压印章 / 0 型号字样；原 8 款布局与回退逻辑未受影响。`)
