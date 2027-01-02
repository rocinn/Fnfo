import { U8G2_FONT_B64 } from './u8g2Fonts'

/** 160×80 TFT 像素级仿真：使用与真机固件完全相同的 U8g2 原始字库点阵、
 * Arduino_GFX 文本度量规则（含 getTextBounds 初值行为）与 fnfo20 校准版绘制坐标。 */

export interface TftInput {
  ip: string
  name?: string
  uiType: string
  cpu: number
  mem: number
  cputemp: number | null
  uptime: number
  rx: number
  tx: number
  ts: number
  online?: boolean
}

const W = 160
const H = 80

export const col565 = (r: number, g: number, b: number) =>
  ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)

// 配色 DIY 支持：原 1–8 布局 + Ergo 专属界面 9–11（r1/r2/r3，7 槽各自独立）：const → let，每帧由 applyPalette 先写默认值再叠加覆盖
let COL_BG = col565(12, 12, 12)
let COL_HEADBG = col565(28, 84, 187)
let COL_FOOTBG = col565(46, 46, 46)
let COL_WHITE = col565(255, 255, 255)
let COL_GREY = col565(148, 148, 148)
let COL_CPU = col565(28, 152, 84)
let COL_MEM = col565(230, 120, 30)
let COL_LABEL = col565(102, 104, 108)
let COL_DIV = col565(216, 216, 216)
let COL_TRACK = col565(222, 222, 222)
let COL_MEM_BAR = col565(15, 108, 189)
let COL_DARKTXT = col565(48, 48, 48)
let COL_DASH_BG = col565(0, 0, 0)
let COL_DASH_ACC = col565(79, 140, 255)
let COL_DASH_TIM = col565(140, 142, 148)
let COL_DASH_WHT = col565(250, 250, 250)
// 2.3.6 card 专用：中区底色（中间）与顶栏/页脚文字各自独立槽位，互不影响
let COL_CARD_TXT = col565(255, 255, 255)
let COL_CARD_MID = col565(255, 255, 255)
// 2.3.7 bars 专用：中区底色 / 顶栏页脚文字 / 上传下载 各自独立槽位
let COL_BARS_TXT = col565(255, 255, 255)
let COL_BARS_MID = col565(255, 255, 255)
let COL_BARS_NET = col565(102, 104, 108)
// 2.3.8 dash 专用：百分比数值 / CPU内存文字 / 上传下载 各自独立槽位
let COL_DASH_VAL = col565(79, 140, 255)
let COL_DASH_LBL = col565(158, 160, 164)
let COL_DASH_NET = col565(158, 160, 164)
let COL_DASH_BARBG = col565(44, 46, 50)
// 2.3.9 eva 专用：与 ui_eva01_reference.h 的 EvaPal 七字段一一对应
let COL_EVA_BG = col565(27, 16, 40)
let COL_EVA_PANEL = col565(45, 26, 68)
let COL_EVA_PURPLE = col565(147, 89, 226)
let COL_EVA_LIME = col565(24, 201, 107)
let COL_EVA_ORANGE = col565(245, 146, 22)
let COL_EVA_TEXT = col565(255, 255, 255)
let COL_EVA_DIM = col565(66, 40, 99)
// 2.3.10 d1 / d2 专用：分别与 ui_d1_tv.h 的 D1Pal（6 字段）、ui_d2_tv.h 的 D2Pal（7 字段）一一对应
let COL_D1_BG = col565(7, 28, 41)
let COL_D1_PANEL = col565(14, 44, 64)
let COL_D1_CYAN = col565(35, 173, 229)
let COL_D1_LABEL = col565(124, 214, 247)
let COL_D1_TEXT = col565(247, 251, 255)
let COL_D1_DIM = col565(22, 67, 92)
let COL_D2_BG = col565(26, 13, 23)
let COL_D2_PANEL = col565(51, 23, 43)
let COL_D2_PINK = col565(251, 114, 153)
let COL_D2_CYAN = col565(35, 173, 229)
let COL_D2_LABEL = col565(243, 184, 203)
let COL_D2_TEXT = col565(255, 248, 250)
let COL_D2_TRACK = col565(61, 33, 56)
// 2.3.15 tiga 专用：与 ui_tiga.h 的 TigaPal（6 字段）一一对应
let COL_TIGA_BG = col565(11, 18, 32)
let COL_TIGA_PANEL = col565(23, 35, 56)
let COL_TIGA_RED = col565(229, 50, 62)
let COL_TIGA_PURPLE = col565(139, 107, 255)
let COL_TIGA_TEXT = col565(240, 244, 250)
let COL_TIGA_TRACK = col565(38, 51, 73)
// Ergo 专属屏专用颜色变量（r1/r2/r3 各自独立 7 槽，与 UI_COLOR_DEFAULTS 主表隔离，不影响现有 8 款与桥端配色配置）
let COL_R1_BG = col565(14, 17, 23)
let COL_R1_PANEL = col565(27, 32, 43)
let COL_R1_ACC = col565(91, 184, 255)
let COL_R1_MINT = col565(70, 214, 176)
let COL_R1_TEXT = col565(244, 246, 250)
let COL_R1_MUTED = col565(138, 148, 166)
let COL_R1_TRACK = col565(44, 52, 68)
let COL_R2_BG = col565(242, 239, 230)
let COL_R2_HEAD = col565(110, 123, 91)
let COL_R2_DOT = col565(207, 46, 32)
let COL_R2_TEXT = col565(35, 38, 43)
let COL_R2_METER = col565(79, 91, 67)
let COL_R2_TRACK = col565(218, 214, 202)
let COL_R2_MUTED = col565(107, 112, 100)
let COL_R3_PAPER = col565(244, 241, 233)
let COL_R3_INK = col565(37, 42, 40)
let COL_R3_AZURE = col565(94, 147, 140)
let COL_R3_SEAL = col565(194, 43, 31)
let COL_R3_MUTED = col565(120, 124, 118)
let COL_R3_TRACK = col565(222, 217, 205)
let COL_R3_LINE = col565(213, 217, 210)

/** 每布局配色默认表（唯一事实源；与固件 fnfo20.ino 的 UI_COLOR_KEYS 同构，
 * 由 source_data_app/fpk/tools/check_ui_colors.py 校验防漂移） */
export const UI_COLOR_DEFAULTS: Record<string, Record<string, string>> = {
  default: { bg: '#0C0C0C', text: '#FFFFFF', line: '#949494' },
  card: { head: '#1C54BB', foot: '#2E2E2E', text: '#FFFFFF', mid: '#FFFFFF', div: '#D8D8D8', label: '#66686C', cpu: '#1C9854', mem: '#E6781E' },
  bars: { head: '#1C54BB', foot: '#2E2E2E', text: '#FFFFFF', mid: '#FFFFFF', track: '#DEDEDE', label: '#66686C', cpu: '#1C9854', membar: '#0F6CBD', temp: '#303030', net: '#66686C' },
  dash: { bg: '#000000', accent: '#4F8CFF', value: '#4F8CFF', label: '#9EA0A4', net: '#9EA0A4', time: '#8C8E94', name: '#FAFAFA', track: '#2C2E32' },
  eva: { bg: '#1B1028', panel: '#2D1A44', purple: '#9359E2', lime: '#18C96B', orange: '#F59216', text: '#FFFFFF', dim: '#422863' },
  d1: { bg: '#071C29', panel: '#0E2C40', cyan: '#23ADE5', label: '#7CD6F7', text: '#F7FBFF', dim: '#16435C' },
  d2: { bg: '#1A0D17', panel: '#33172B', pink: '#FB7299', cyan: '#23ADE5', label: '#F3B8CB', text: '#FFF8FA', track: '#3D2138' },
  tiga: { bg: '#0B1220', panel: '#172338', red: '#E5323E', purple: '#8B6BFF', text: '#F0F4FA', track: '#263349' },
  r1: { bg: '#0E1117', panel: '#1B202B', accent: '#5BB8FF', mint: '#46D6B0', text: '#F4F6FA', muted: '#8A94A6', track: '#2C3444' },
  r2: { bg: '#F2EFE6', head: '#6E7B5B', dot: '#CF2E20', text: '#23262B', meter: '#4F5B43', track: '#DAD6CA', muted: '#6B7064' },
  r3: { paper: '#F4F1E9', ink: '#252A28', azure: '#5E938C', seal: '#C22B1F', muted: '#787C76', track: '#DED9CD', line: '#D5D9D2' },
}

export type TftColorsOverride = Record<string, string>

// 布局键名 → 模块颜色变量赋值器（与固件 UI_COLOR_KEYS 同构）
const PALETTE_APPLIERS: Record<string, Record<string, (v: number) => void>> = {
  default: { bg: v => { COL_BG = v }, text: v => { COL_WHITE = v }, line: v => { COL_GREY = v } },
  card: {
    head: v => { COL_HEADBG = v }, foot: v => { COL_FOOTBG = v },
    text: v => { COL_CARD_TXT = v }, mid: v => { COL_CARD_MID = v },
    div: v => { COL_DIV = v }, label: v => { COL_LABEL = v },
    cpu: v => { COL_CPU = v }, mem: v => { COL_MEM = v },
  },
  bars: {
    head: v => { COL_HEADBG = v }, foot: v => { COL_FOOTBG = v },
    text: v => { COL_BARS_TXT = v }, mid: v => { COL_BARS_MID = v },
    track: v => { COL_TRACK = v }, label: v => { COL_LABEL = v },
    cpu: v => { COL_CPU = v }, membar: v => { COL_MEM_BAR = v },
    temp: v => { COL_DARKTXT = v }, net: v => { COL_BARS_NET = v },
  },
  dash: {
    bg: v => { COL_DASH_BG = v }, accent: v => { COL_DASH_ACC = v },
    value: v => { COL_DASH_VAL = v }, label: v => { COL_DASH_LBL = v }, net: v => { COL_DASH_NET = v },
    time: v => { COL_DASH_TIM = v }, name: v => { COL_DASH_WHT = v }, track: v => { COL_DASH_BARBG = v },
  },
  eva: {
    bg: v => { COL_EVA_BG = v }, panel: v => { COL_EVA_PANEL = v }, purple: v => { COL_EVA_PURPLE = v },
    lime: v => { COL_EVA_LIME = v }, orange: v => { COL_EVA_ORANGE = v }, text: v => { COL_EVA_TEXT = v },
    dim: v => { COL_EVA_DIM = v },
  },
  d1: {
    bg: v => { COL_D1_BG = v }, panel: v => { COL_D1_PANEL = v }, cyan: v => { COL_D1_CYAN = v },
    label: v => { COL_D1_LABEL = v }, text: v => { COL_D1_TEXT = v }, dim: v => { COL_D1_DIM = v },
  },
  d2: {
    bg: v => { COL_D2_BG = v }, panel: v => { COL_D2_PANEL = v }, pink: v => { COL_D2_PINK = v },
    cyan: v => { COL_D2_CYAN = v }, label: v => { COL_D2_LABEL = v }, text: v => { COL_D2_TEXT = v },
    track: v => { COL_D2_TRACK = v },
  },
  tiga: {
    bg: v => { COL_TIGA_BG = v }, panel: v => { COL_TIGA_PANEL = v }, red: v => { COL_TIGA_RED = v },
    purple: v => { COL_TIGA_PURPLE = v }, text: v => { COL_TIGA_TEXT = v },
    track: v => { COL_TIGA_TRACK = v },
  },
  r1: {
    bg: v => { COL_R1_BG = v }, panel: v => { COL_R1_PANEL = v }, accent: v => { COL_R1_ACC = v },
    mint: v => { COL_R1_MINT = v }, text: v => { COL_R1_TEXT = v }, muted: v => { COL_R1_MUTED = v }, track: v => { COL_R1_TRACK = v },
  },
  r2: {
    bg: v => { COL_R2_BG = v }, head: v => { COL_R2_HEAD = v }, dot: v => { COL_R2_DOT = v },
    text: v => { COL_R2_TEXT = v }, meter: v => { COL_R2_METER = v }, track: v => { COL_R2_TRACK = v }, muted: v => { COL_R2_MUTED = v },
  },
  r3: {
    paper: v => { COL_R3_PAPER = v }, ink: v => { COL_R3_INK = v }, azure: v => { COL_R3_AZURE = v },
    seal: v => { COL_R3_SEAL = v }, muted: v => { COL_R3_MUTED = v }, track: v => { COL_R3_TRACK = v }, line: v => { COL_R3_LINE = v },
  },
}

// 每帧把当前布局的全部槽位写成 默认 ← colorsOverride（dash 的 accent 还接受旧 accentOverride），
// 未覆盖槽位天然回默认——与固件「先恢复默认再叠加」语义一致
function applyPalette(uiType: string, accentOverride?: string, colorsOverride?: TftColorsOverride): void {
  const defs = UI_COLOR_DEFAULTS[uiType]
  const appliers = PALETTE_APPLIERS[uiType]
  for (const key of Object.keys(appliers)) {
    let hex = defs[key]
    const override = colorsOverride?.[key]
    if (override !== undefined) hex = override
    else if (uiType === 'dash' && key === 'accent' && accentOverride) hex = accentOverride
    // 非法覆盖值回该槽默认色（与固件 applyUiColors 每帧先恢复默认语义一致，不残留上一帧颜色）
    const v = hexTo565orNull(hex) ?? hexTo565orNull(defs[key]) ?? 0
    appliers[key](v)
  }
}

function hexTo565orNull(hex: string): number | null {
  if (!/^#[0-9A-Fa-f]{6}$/.test(hex)) return null
  const v = parseInt(hex.slice(1), 16)
  return col565((v >> 16) & 0xff, (v >> 8) & 0xff, v & 0xff)
}

function b64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64)
  const out = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i)
  return out
}

interface GlyphHeader {
  gw: number
  gh: number
  ox: number
  oy: number
  dx: number
  bitPos: number
}

class U8g2Font {
  readonly data: Uint8Array
  readonly b0: number
  readonly b1: number
  readonly bw: number
  readonly bh: number
  readonly bx: number
  readonly by: number
  readonly bd: number
  readonly maxCharHeight: number
  readonly offsets = new Map<number, number>()

  constructor(b64: string) {
    const d = b64ToBytes(b64)
    this.data = d
    this.b0 = d[2]
    this.b1 = d[3]
    this.bw = d[4]
    this.bh = d[5]
    this.bx = d[6]
    this.by = d[7]
    this.bd = d[8]
    this.maxCharHeight = d[10]

    let p = 23
    while (p + 2 <= d.length && d[p + 1] !== 0) {
      this.offsets.set(d[p], p + 2)
      p += d[p + 1]
    }
    const startUnicode = (d[21] << 8) | d[22]
    p = 23 + startUnicode
    const lookupLen = (d[p] << 8) | d[p + 1]
    p += lookupLen
    while (p + 3 <= d.length) {
      const e = (d[p] << 8) | d[p + 1]
      if (e === 0) break
      this.offsets.set(e, p + 3)
      p += d[p + 2]
    }
  }

  private readBits(absByte: number, st: number[], cnt: number): number {
    const pos = st[0]
    let val = 0
    for (let i = 0; i < cnt; i++) {
      val |= ((this.data[absByte + ((pos + i) >> 3)] >> ((pos + i) & 7)) & 1) << i
    }
    st[0] = pos + cnt
    return val
  }

  private readSigned(absByte: number, st: number[], cnt: number): number {
    return this.readBits(absByte, st, cnt) - (1 << (cnt - 1))
  }

  header(e: number): { absByte: number; h: GlyphHeader } | null {
    const absByte = this.offsets.get(e)
    if (absByte === undefined) return null
    const st = [0]
    const gw = this.readBits(absByte, st, this.bw)
    const gh = this.readBits(absByte, st, this.bh)
    const ox = this.readSigned(absByte, st, this.bx)
    const oy = this.readSigned(absByte, st, this.by)
    const dx = this.readSigned(absByte, st, this.bd)
    return { absByte, h: { gw, gh, ox, oy, dx, bitPos: st[0] } }
  }

  drawGlyph(c: TftCanvas, e: number, cx: number, cy: number, color: number): number {
    const hd = this.header(e)
    if (!hd) return 0
    const { absByte, h } = hd
    const { gw, gh, ox, oy, dx } = h
    if (gw > 0) {
      const tx = cx + ox
      const ty = cy - (gh + oy)
      const st = [h.bitPos]
      let lx = 0
      let ly = 0
      const run = (cnt0: number, fg: boolean) => {
        let cnt = cnt0
        for (;;) {
          const rem = gw - lx
          const cur = cnt < rem ? cnt : rem
          if (fg) {
            for (let i = 0; i < cur; i++) c.put(tx + lx + i, ty + ly, color)
          }
          cnt -= cur
          lx += cur
          if (lx >= gw) {
            lx = 0
            ly++
          }
          if (cnt === 0) break
        }
      }
      while (ly < gh) {
        const a = this.readBits(absByte, st, this.b0)
        const b = this.readBits(absByte, st, this.b1)
        for (;;) {
          run(a, false)
          run(b, true)
          if (this.readBits(absByte, st, 1) === 0) break
        }
        if (ly >= gh) break
      }
    }
    return dx
  }
}

const fontCache = new Map<string, U8g2Font>()
function getFont(name: string): U8g2Font {
  let f = fontCache.get(name)
  if (!f) {
    const b64 = U8G2_FONT_B64[name]
    if (!b64) throw new Error('font not embedded: ' + name)
    f = new U8g2Font(b64)
    fontCache.set(name, f)
  }
  return f
}

/** 预加载仿真所需字库（同步就绪后 renderTftFrame 可反复同步调用） */
export function preloadTftFonts(): void {
  for (const k of Object.keys(U8G2_FONT_B64)) getFont(k)
}

class TftCanvas {
  buf = new Uint16Array(W * H)
  font: U8g2Font | null = null
  color = 0xffff
  cx = 0
  cy = 0
  wrap = true

  put(x: number, y: number, c: number): void {
    if (x >= 0 && x < W && y >= 0 && y < H) this.buf[y * W + x] = c
  }

  fillScreen(c: number): void {
    this.buf.fill(c)
  }

  fillRect(x: number, y: number, w: number, h: number, c: number): void {
    const x0 = Math.max(0, x)
    const y0 = Math.max(0, y)
    const x1 = Math.min(W, x + w)
    const y1 = Math.min(H, y + h)
    for (let yy = y0; yy < y1; yy++) {
      const base = yy * W
      for (let xx = x0; xx < x1; xx++) this.buf[base + xx] = c
    }
  }

  writeFillRect(x: number, y: number, w: number, h: number, c: number): void {
    this.fillRect(x, y, w, h, c)
  }

  drawFastHLine(x: number, y: number, w: number, c: number): void {
    this.fillRect(x, y, w, 1, c)
  }

  drawFastVLine(x: number, y: number, h: number, c: number): void {
    this.fillRect(x, y, 1, h, c)
  }

  fillCircle(x: number, y: number, r: number, color: number): void {
    this.fillEllipseHelper(x, y, r, r, 3, 0, color)
  }

  /** Exact port of Arduino_GFX::writeFillEllipseHelper */
  private fillEllipseHelper(x: number, y: number, rx: number, ry: number, corners: number, delta: number, color: number): void {
    if (rx < 0 || ry < 0 || (rx === 0 && ry === 0)) return
    if (ry === 0) {
      this.drawFastHLine(x - rx, y, (ry << 2) + 1, color)
      return
    }
    if (rx === 0) {
      this.drawFastVLine(x, y - ry, (rx << 2) + 1, color)
      return
    }
    const rx2 = rx * rx
    const ry2 = ry * ry
    let xt: number
    let yt: number
    let s: number
    this.drawFastHLine(x - rx, y, (rx << 1) + 1, color)
    let i = 0
    yt = 0
    xt = rx
    s = (rx2 << 1) + ry2 * (1 - (rx << 1))
    for (;;) {
      while (s < 0) {
        yt++
        s += rx2 * ((yt << 2) + 2)
      }
      if (corners & 1) this.writeFillRect(x - xt, y - yt, (xt << 1) + 1 + delta, yt - i, color)
      if (corners & 2) this.writeFillRect(x - xt, y + i + 1, (xt << 1) + 1 + delta, yt - i, color)
      i = yt
      xt--
      s -= (xt * ry2) << 2
      if (!(rx2 * yt <= ry2 * xt)) break
    }

    xt = 0
    yt = ry
    s = (ry2 << 1) + rx2 * (1 - (ry << 1))
    for (;;) {
      while (s < 0) {
        xt++
        s += ry2 * ((xt << 2) + 2)
      }
      if (corners & 1) this.drawFastHLine(x - xt, y - yt, (xt << 1) + 1 + delta, color)
      if (corners & 2) this.drawFastHLine(x - xt, y + yt, (xt << 1) + 1 + delta, color)
      yt--
      s -= (yt * rx2) << 2
      if (!(ry2 * xt <= rx2 * yt)) break
    }
  }

  setFont(name: string): void {
    this.font = getFont(name)
  }

  setTextColor(c: number): void {
    this.color = c
  }

  setTextWrap(w: boolean): void {
    this.wrap = w
  }

  setCursor(x: number, y: number): void {
    this.cx = x
    this.cy = y
  }

  print(s: string): void {
    if (!this.font) return
    for (const ch of s) {
      const e = ch.codePointAt(0) as number
      if (e === 10) {
        this.cx = 0
        this.cy += this.font.maxCharHeight
        continue
      }
      if (e === 13) continue
      const hd = this.font.header(e)
      if (!hd) continue
      const { gw, dx } = hd.h
      if (gw > 0 && this.wrap && this.cx + gw - 1 > W - 1) {
        this.cx = 0
        this.cy += this.font.maxCharHeight
      }
      this.font.drawGlyph(this, e, this.cx, this.cy, this.color)
      this.cx += dx
    }
  }

  /** Exact port of Arduino_GFX::getTextBounds + charBounds for U8g2 (textsize=1). */
  getTextBounds(s: string, x: number, y: number): [number, number, number, number] {
    if (!this.font) return [x, y, 0, 0]
    let x1Ret = x
    let y1Ret = y
    let wRet = 0
    let hRet = 0
    let minx = W - 1
    let miny = H - 1
    let maxx = 0
    let maxy = 0
    let cx = x
    const cy = y
    for (const ch of s) {
      const hd = this.font.header(ch.codePointAt(0) as number)
      if (!hd) continue
      const { gw, gh, ox, oy, dx } = hd.h
      if (gw > 0) {
        if (this.wrap && cx + gw - 1 > W - 1) {
          cx = 0
        }
        const bx1 = cx + ox
        const by1 = cy - (gh + oy)
        const bx2 = bx1 + gw - 1
        const by2 = by1 + gh - 1
        if (bx1 < minx) minx = bx1
        if (by1 < miny) miny = by1
        if (bx2 > maxx) maxx = bx2
        if (by2 > maxy) maxy = by2
      }
      cx += dx
    }
    if (maxx >= minx) {
      x1Ret = minx
      wRet = maxx - minx + 1
    }
    if (maxy >= miny) {
      y1Ret = miny
      hRet = maxy - miny + 1
    }
    return [x1Ret, y1Ret, wRet, hRet]
  }
}

interface InkBox {
  left: number
  top: number
  w: number
  h: number
  right: number
}

function measureInk(c: TftCanvas, s: string): InkBox {
  if (!s) return { left: 0, top: 0, w: 0, h: 0, right: -1 }
  const [bx, by, bw, bh] = c.getTextBounds(s, 0, 35)
  if (bw === 0 || bh === 0) return { left: 0, top: 0, w: 0, h: 0, right: -1 }
  return { left: bx, top: by - 35, w: bw, h: bh, right: bx + bw - 1 }
}

function fitInkW(c: TftCanvas, s: string, maxW: number): string {
  if (maxW <= 0) return ''
  if (measureInk(c, s).w <= maxW) return s
  let chars = Array.from(s)
  while (chars.length > 1) {
    chars = chars.slice(0, -1)
    if (measureInk(c, chars.join('')).w <= maxW) break
  }
  return chars.join('')
}

function printInkLeft(c: TftCanvas, s: string, leftX: number, bandY: number, bandH: number, color: number): InkBox {
  const b = measureInk(c, s)
  if (b.w <= 0) return b
  c.setTextColor(color)
  c.setCursor(leftX - b.left, bandY + Math.trunc((bandH - b.h) / 2) - b.top)
  c.print(s)
  return b
}

function printInkRight(c: TftCanvas, s: string, rightX: number, bandY: number, bandH: number, color: number): InkBox {
  const b = measureInk(c, s)
  if (b.w <= 0) return b
  c.setTextColor(color)
  c.setCursor(rightX - b.right, bandY + Math.trunc((bandH - b.h) / 2) - b.top)
  c.print(s)
  return b
}

function printInkCenter(c: TftCanvas, s: string, x0: number, w: number, y0: number, h: number, color: number): InkBox {
  const b = measureInk(c, s)
  if (b.w <= 0) return b
  c.setTextColor(color)
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left
  if (x < x0) x = x0
  c.setCursor(x, y0 + Math.trunc((h - b.h) / 2) - b.top)
  c.print(s)
  return b
}

function drawFooterSplit(c: TftCanvas, name: string, up: string, y0: number, h: number, leftX: number, rightX: number, color: number): void {
  const ub = measureInk(c, up)
  const upLeftInk = ub.w > 0 ? rightX - ub.w + 1 : rightX
  let maxNameW = upLeftInk - 8 - leftX
  if (maxNameW > 72) maxNameW = 72
  const n = fitInkW(c, name, maxNameW)
  printInkLeft(c, n, leftX, y0, h, color)
  printInkRight(c, up, rightX, y0, h, color)
}

function drawArrow(c: TftCanvas, x: number, yTop: number, down: boolean, color: number): void {
  if (down) {
    c.fillRect(x + 2, yTop, 1, 6, color)
    c.drawFastHLine(x, yTop + 5, 5, color)
    c.drawFastHLine(x + 1, yTop + 6, 3, color)
    c.drawFastHLine(x + 2, yTop + 7, 1, color)
  } else {
    c.fillRect(x + 2, yTop + 2, 1, 6, color)
    c.drawFastHLine(x, yTop + 2, 5, color)
    c.drawFastHLine(x + 1, yTop + 1, 3, color)
    c.drawFastHLine(x + 2, yTop, 1, color)
  }
}

function fmtRate1(v: number, unit: string): string {
  const scaled = Math.trunc(v * 10 + 0.5) / 10
  return scaled.toFixed(1) + unit
}

export function fmtRate(bps: number): string {
  if (bps < 0) bps = 0
  if (bps < 1024) return Math.trunc(bps) + 'B'
  const kb = bps / 1024
  if (kb < 10) return fmtRate1(kb, 'K')
  if (kb < 1024) {
    const v = Math.trunc(kb + 0.5)
    if (v < 1024) return v + 'K'
  }
  const mb = kb / 1024
  if (mb < 10) return fmtRate1(mb, 'M')
  return Math.trunc(mb + 0.5) + 'M'
}

interface SimState {
  ip: string
  upStr: string
  cpuS: string
  memS: string
  devName: string
  cpuVal: number
  memVal: number
  cpuTemp: number
  hasTemp: boolean
  rxBps: number
  txBps: number
  tsSec: number
}

function buildState(input: TftInput): SimState {
  const cpu = Number(input.cpu) || 0
  const mem = Number(input.mem) || 0
  const cpuVal = cpu
  const memVal = mem
  const hasTemp = input.cputemp !== null && input.cputemp !== undefined
  const cpuTemp = hasTemp ? Number(input.cputemp) : 0
  const up = Math.trunc(Number(input.uptime) || 0)
  const d = Math.trunc(up / 86400)
  const h = Math.trunc((up % 86400) / 3600)
  const m = Math.trunc((up % 3600) / 60)
  return {
    ip: input.ip ?? '--',
    upStr: d > 0 ? `${d}天${h}时` : `${h}时${m}分`,
    cpuS: `${Math.trunc(cpu + 0.5)}%`,
    memS: `${Math.trunc(mem + 0.5)}%`,
    devName: input.name === undefined || input.name === null ? '--' : String(input.name),
    cpuVal,
    memVal,
    cpuTemp,
    hasTemp,
    rxBps: Math.trunc(Number(input.rx) || 0),
    txBps: Math.trunc(Number(input.tx) || 0),
    tsSec: Math.trunc(Number(input.ts) || 0),
  }
}

function drawCardData(c: TftCanvas, st: SimState): void {
  c.fillScreen(COL_BG)
  c.fillRect(0, 0, 160, 24, COL_HEADBG)
  c.setFont('u8g2_font_10x20_tf')
  printInkCenter(c, st.ip, 0, 160, 0, 24, COL_CARD_TXT)

  c.fillRect(0, 24, 160, 35, COL_CARD_MID)
  c.drawFastVLine(80, 29, 25, COL_DIV)
  c.setFont('u8g2_font_wqy14_t_gb2312a')
  printInkLeft(c, 'CPU', 8, 24, 35, COL_LABEL)
  printInkLeft(c, '内存', 88, 24, 35, COL_LABEL)
  c.setFont('u8g2_font_9x18B_tf')
  printInkRight(c, st.cpuS, 72, 24, 35, COL_CPU)
  printInkRight(c, st.memS, 152, 24, 35, COL_MEM)

  c.fillRect(0, 59, 160, 21, COL_FOOTBG)
  c.setFont('u8g2_font_wqy14_t_gb2312a')
  drawFooterSplit(c, st.devName, st.upStr, 59, 21, 6, 153, COL_CARD_TXT)
}

function drawClassicData(c: TftCanvas, st: SimState): void {
  c.fillScreen(COL_BG)
  c.setFont('u8g2_font_wqy14_t_gb2312a')
  printInkLeft(c, 'CPU ' + st.cpuS, 6, 0, 20, COL_WHITE)
  printInkRight(c, '内存 ' + st.memS, 153, 0, 20, COL_WHITE)

  c.drawFastHLine(6, 21, 148, COL_GREY)
  c.setFont('u8g2_font_10x20_tf')
  printInkCenter(c, st.ip, 0, 160, 22, 34, COL_WHITE)
  c.drawFastHLine(6, 56, 148, COL_GREY)

  c.setFont('u8g2_font_wqy14_t_gb2312a')
  drawFooterSplit(c, st.devName, st.upStr, 57, 23, 6, 153, COL_WHITE)
}

function drawBarsData(c: TftCanvas, st: SimState): void {
  const BAR_X = 30
  const BAR_W = 92
  c.fillScreen(COL_BG)

  c.fillRect(0, 0, 160, 16, COL_HEADBG)
  c.setFont('u8g2_font_9x15B_tf')
  printInkCenter(c, st.ip, 0, 160, 0, 16, COL_BARS_TXT)

  c.fillRect(0, 16, 160, 49, COL_BARS_MID)

  c.setFont('u8g2_font_wqy12_t_gb2312a')
  printInkLeft(c, 'CPU', 4, 16, 16, COL_LABEL)
  c.fillRect(BAR_X, 20, BAR_W, 7, COL_TRACK)
  const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))
  let w = clamp(Math.trunc((BAR_W * st.cpuVal) / 100 + 0.5), 0, BAR_W)
  if (w > 0) c.fillRect(BAR_X, 20, w, 7, COL_CPU)
  c.setFont('u8g2_font_7x13B_tf')
  printInkRight(c, st.cpuS, 155, 16, 16, COL_CPU)

  c.setFont('u8g2_font_wqy12_t_gb2312a')
  printInkLeft(c, '内存', 4, 32, 16, COL_LABEL)
  c.fillRect(BAR_X, 36, BAR_W, 7, COL_TRACK)
  w = clamp(Math.trunc((BAR_W * st.memVal) / 100 + 0.5), 0, BAR_W)
  if (w > 0) c.fillRect(BAR_X, 36, w, 7, COL_MEM_BAR)
  c.setFont('u8g2_font_7x13B_tf')
  printInkRight(c, st.memS, 155, 32, 16, COL_MEM_BAR)

  c.setFont('u8g2_font_wqy12_t_gb2312a')
  const lblB = printInkLeft(c, '温度', 4, 48, 17, COL_LABEL)
  const tempVal = st.hasTemp ? `${Math.trunc(st.cpuTemp + 0.5)}°C` : '--'
  printInkLeft(c, tempVal, 4 + lblB.right + 5, 48, 17, COL_DARKTXT)

  c.setFont('u8g2_font_6x10_tf')
  const rxS = fmtRate(st.rxBps)
  const txS = fmtRate(st.txBps)
  const rxB = measureInk(c, rxS)
  const txB = measureInk(c, txS)
  const gA = 3
  const gB = 5
  const gC = 3
  const totalW = 5 + gA + rxB.w + gB + 5 + gC + txB.w
  let x = 155 - totalW + 1
  drawArrow(c, x, 52, true, COL_BARS_NET)
  x += 5 + gA
  printInkLeft(c, rxS, x, 48, 17, COL_BARS_NET)
  x += rxB.w + gB
  drawArrow(c, x, 52, false, COL_BARS_NET)
  x += 5 + gC
  printInkLeft(c, txS, x, 48, 17, COL_BARS_NET)

  c.fillRect(0, 65, 160, 15, COL_FOOTBG)
  c.setFont('u8g2_font_wqy12_t_gb2312a')
  drawFooterSplit(c, st.devName, st.upStr, 65, 15, 6, 153, COL_BARS_TXT)
}

function formatClock(tsSec: number): string {
  if (tsSec <= 0) return ''
  let t = (tsSec + 8 * 3600) % 86400
  if (t < 0) t += 86400
  return `${String(Math.trunc(t / 3600)).padStart(2, '0')}:${String(Math.trunc((t % 3600) / 60)).padStart(2, '0')}`
}

function drawDashData(c: TftCanvas, st: SimState): void {
  c.fillScreen(COL_DASH_BG)
  const timeStr = formatClock(st.tsSec)
  c.setFont('u8g2_font_6x13_tf')
  const timeW = timeStr ? measureInk(c, timeStr).w : 0
  const timeLeftInk = timeStr ? 155 - timeW + 1 : 160
  let maxNameW = timeLeftInk - 8 - 4
  if (maxNameW < 24) maxNameW = 24
  const n = fitInkW(c, st.devName, maxNameW)
  printInkLeft(c, n, 4, 0, 14, COL_DASH_WHT)
  if (timeStr) printInkRight(c, timeStr, 155, 0, 14, COL_DASH_TIM)

  c.setFont('u8g2_font_wqy12_t_gb2312a')
  printInkLeft(c, 'CPU', 4, 17, 14, COL_DASH_LBL)
  c.setFont('u8g2_font_7x13B_tf')
  printInkRight(c, st.cpuS, 155, 17, 14, COL_DASH_VAL)
  c.fillRect(4, 32, 152, 6, COL_DASH_BARBG)
  let w = Math.max(0, Math.min(152, Math.trunc((152 * st.cpuVal) / 100 + 0.5)))
  if (w > 0) c.fillRect(4, 32, w, 6, COL_DASH_ACC)

  c.setFont('u8g2_font_wqy12_t_gb2312a')
  printInkLeft(c, '内存', 4, 41, 14, COL_DASH_LBL)
  c.setFont('u8g2_font_7x13B_tf')
  printInkRight(c, st.memS, 155, 41, 14, COL_DASH_VAL)
  c.fillRect(4, 56, 152, 6, COL_DASH_BARBG)
  w = Math.max(0, Math.min(152, Math.trunc((152 * st.memVal) / 100 + 0.5)))
  if (w > 0) c.fillRect(4, 56, w, 6, COL_DASH_ACC)

  c.setFont('u8g2_font_6x13B_tf')
  const rxS = fmtRate(st.rxBps)
  const txS = fmtRate(st.txBps)
  const rxB = measureInk(c, rxS)
  const txB = measureInk(c, txS)
  const gA = 3
  const gB = 4
  const gC = 3
  const totalW = 5 + gA + rxB.w + gB + 5 + gC + txB.w
  let ipB = measureInk(c, st.ip)
  let ipLeftInk = 155 - ipB.w + 1
  let ipFont = 'u8g2_font_6x13B_tf'
  if (4 + totalW - 1 > ipLeftInk - 6) {
    ipFont = 'u8g2_font_5x8_tf'
    c.setFont(ipFont)
    ipB = measureInk(c, st.ip)
    ipLeftInk = 155 - ipB.w + 1
  }
  c.setTextColor(COL_DASH_NET)
  let x = 4
  drawArrow(c, x, 66, true, COL_DASH_NET)
  x += 5 + gA
  c.setFont('u8g2_font_6x13B_tf')
  printInkLeft(c, rxS, x, 64, 12, COL_DASH_NET)
  x += rxB.w + gB
  drawArrow(c, x, 66, false, COL_DASH_NET)
  x += 5 + gC
  printInkLeft(c, txS, x, 64, 12, COL_DASH_NET)
  c.setFont(ipFont)
  printInkRight(c, st.ip, 155, 64, 12, COL_DASH_WHT)
}

// uiType=eva：E 型号唯一参考数据屏（坐标/字库/分段阈值与 ui_eva01_reference.h 一致；
// 由 test_eva_sim.mjs 与从该头文件机械生成的场景逐像素比对）
function drawEvaData(c: TftCanvas, st: SimState): void {
  c.fillRect(0, 0, 160, 80, COL_EVA_BG)

  c.fillRect(0, 0, 160, 15, COL_EVA_PURPLE)
  c.fillRect(0, 0, 3, 15, COL_EVA_LIME)
  const evaClock = formatClock(st.tsSec)
  c.setFont('u8g2_font_6x13B_tf')
  const evaClockW = evaClock ? measureInk(c, evaClock).w : 0
  const evaClockLeft = evaClockW > 0 ? 154 - evaClockW + 1 : 155
  let maxEvaNameW = evaClockLeft - 8 - 6
  if (maxEvaNameW < 24) maxEvaNameW = 24
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, fitInkW(c, st.devName, maxEvaNameW), 6, 0, 15, COL_EVA_TEXT)
  c.setFont('u8g2_font_6x13B_tf')
  printInkRight(c, evaClock, 154, 0, 15, COL_EVA_TEXT)

  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, 'CPU', 5, 16, 12, COL_EVA_LIME)
  c.setFont('u8g2_font_10x20_tf')
  printInkRight(c, st.cpuS, 75, 28, 12, COL_EVA_TEXT)
  const cpuPct = Math.trunc(st.cpuVal + 0.5)
  const segsC = Math.min(18, Math.max(0, Math.trunc((cpuPct * 18 + 50) / 100)))
  for (let i = 0; i < 18; i++) {
    const col = i < segsC ? (i >= 16 ? COL_EVA_ORANGE : COL_EVA_LIME) : COL_EVA_DIM
    c.fillRect(5 + i * 4, 44, 3, 7, col)
  }

  c.fillRect(80, 16, 1, 35, COL_EVA_DIM)

  c.setFont('u8g2_font_wqy14_t_gb2312a')
  printInkLeft(c, '内存', 84, 16, 12, COL_EVA_ORANGE)
  c.setFont('u8g2_font_10x20_tf')
  printInkRight(c, st.memS, 154, 28, 12, COL_EVA_TEXT)
  const memPct = Math.trunc(st.memVal + 0.5)
  const segsM = Math.min(18, Math.max(0, Math.trunc((memPct * 18 + 50) / 100)))
  for (let i = 0; i < 18; i++) {
    const col = i < segsM ? (i >= 16 ? COL_EVA_LIME : COL_EVA_ORANGE) : COL_EVA_DIM
    c.fillRect(84 + i * 4, 44, 3, 7, col)
  }

  c.fillRect(0, 56, 160, 24, COL_EVA_PANEL)
  c.fillRect(0, 56, 160, 1, COL_EVA_PURPLE)
  c.setTextWrap(false)
  c.setFont('u8g2_font_9x15B_tf')
  let ipFont = 'u8g2_font_5x8_tf'
  if (measureInk(c, st.ip).w <= 138) {
    ipFont = 'u8g2_font_9x15B_tf'
  } else {
    c.setFont('u8g2_font_6x13B_tf')
    if (measureInk(c, st.ip).w <= 146) ipFont = 'u8g2_font_6x13B_tf'
  }
  c.setTextWrap(true)
  c.setFont(ipFont)
  printInkLeft(c, st.ip, 6, 58, 23, COL_EVA_TEXT)
}

// uiType=d1：D1 内嵌小电视「蓝青复古电视 OSD」布局（坐标/字库与 ui_d1_tv.h 一致，
// 由 test_d_sim.mjs 与从该头文件机械生成的 screen-d1-scenes.js 逐像素比对）
function d1InnerFrame(c: TftCanvas, col: number): void {
  c.fillRect(2, 1, 156, 1, col)
  c.fillRect(2, 78, 156, 1, col)
  c.fillRect(1, 2, 1, 76, col)
  c.fillRect(158, 2, 1, 76, col)
  c.fillRect(2, 2, 1, 1, col)
  c.fillRect(157, 2, 1, 1, col)
  c.fillRect(2, 77, 1, 1, col)
  c.fillRect(157, 77, 1, 1, col)
}

function d1TinyArrow(c: TftCanvas, x: number, y: number, down: boolean, col: number): void {
  if (down) {
    c.fillRect(x + 2, y, 1, 6, col)
    c.fillRect(x, y + 5, 5, 1, col)
    c.fillRect(x + 1, y + 6, 3, 1, col)
    c.fillRect(x + 2, y + 7, 1, 1, col)
  } else {
    c.fillRect(x + 2, y + 2, 1, 6, col)
    c.fillRect(x, y + 2, 5, 1, col)
    c.fillRect(x + 1, y + 1, 3, 1, col)
    c.fillRect(x + 2, y, 1, 1, col)
  }
}

function d1HeroIpFont(c: TftCanvas, s: string): string {
  c.setFont('u8g2_font_10x20_tf')
  if (measureInk(c, s).w <= 148) return 'u8g2_font_10x20_tf'
  c.setFont('u8g2_font_6x13B_tf')
  if (measureInk(c, s).w <= 140) return 'u8g2_font_6x13B_tf'
  return 'u8g2_font_5x8_tf'
}

function d1OsdMeterRow(c: TftCanvas, label: string, valText: string, pct: number, yBand: number, barY: number): void {
  c.setFont('u8g2_font_6x10_tf')
  printInkLeft(c, label, 10, yBand, 10, COL_D1_LABEL)
  c.setFont('u8g2_font_6x13B_tf')
  printInkRight(c, valText, 150, yBand, 10, COL_D1_TEXT)
  const pc = Math.min(100, Math.max(0, pct))
  const w = Math.trunc((86 * pc + 50) / 100)
  c.fillRect(34, barY, 86, 6, COL_D1_DIM)
  if (w > 0) c.fillRect(34, barY, w, 6, COL_D1_CYAN)
  c.fillRect(56, barY, 1, 6, COL_D1_BG)
  c.fillRect(77, barY, 1, 6, COL_D1_BG)
  c.fillRect(98, barY, 1, 6, COL_D1_BG)
}

function drawD1Data(c: TftCanvas, st: SimState): void {
  c.setTextWrap(false)
  c.fillRect(0, 0, 160, 80, COL_D1_BG)
  d1InnerFrame(c, COL_D1_CYAN)

  const d1Clock = formatClock(st.tsSec)
  c.setFont('u8g2_font_6x13B_tf')
  const d1ClockW = d1Clock ? measureInk(c, d1Clock).w : 0
  const d1ClockLeft = d1ClockW > 0 ? 150 - d1ClockW + 1 : 151
  let maxD1NameW = d1ClockLeft - 8 - 10
  if (maxD1NameW < 24) maxD1NameW = 24
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, fitInkW(c, st.devName, maxD1NameW), 10, 4, 11, COL_D1_TEXT)
  c.setFont('u8g2_font_6x13B_tf')
  printInkRight(c, d1Clock, 150, 4, 11, COL_D1_TEXT)
  c.fillRect(10, 17, 140, 1, COL_D1_DIM)
  c.fillRect(10, 17, 24, 1, COL_D1_CYAN)

  const ipFont = d1HeroIpFont(c, st.ip)
  c.setFont(ipFont)
  printInkCenter(c, st.ip, 0, 160, 20, 21, COL_D1_TEXT)

  d1OsdMeterRow(c, 'CPU', st.cpuS, Math.trunc(st.cpuVal + 0.5), 43, 45)
  d1OsdMeterRow(c, 'MEM', st.memS, Math.trunc(st.memVal + 0.5), 55, 57)

  c.fillRect(4, 66, 152, 11, COL_D1_PANEL)
  const tempText = st.hasTemp ? `${Math.trunc(st.cpuTemp + 0.5)}°C` : '--'
  c.setFont('u8g2_font_6x10_tf')
  printInkLeft(c, tempText, 10, 66, 11, COL_D1_TEXT)
  const rxS = fmtRate(st.rxBps)
  const txS = fmtRate(st.txBps)
  c.setFont('u8g2_font_5x8_tf')
  const rb = measureInk(c, rxS)
  const tb = measureInk(c, txS)
  const netX = 150 - rb.w - tb.w - 19
  const upX = netX + 8 + rb.w + 4
  d1TinyArrow(c, netX, 67, true, COL_D1_TEXT)
  c.setFont('u8g2_font_5x8_tf')
  printInkLeft(c, rxS, netX + 8, 66, 11, COL_D1_TEXT)
  d1TinyArrow(c, upX, 67, false, COL_D1_TEXT)
  c.setFont('u8g2_font_5x8_tf')
  printInkLeft(c, txS, upX + 8, 66, 11, COL_D1_TEXT)

  c.setTextWrap(true)
}

// uiType=d2：D2 外伸小电视「品牌粉信号电平台」布局（坐标/字库与 ui_d2_tv.h 一致，
// 由 test_d_sim.mjs 与从该头文件机械生成的 screen-d2-scenes.js 逐像素比对）
function d2VuColumn(c: TftCanvas, x: number, segs: number, onCol: number, offCol: number): void {
  for (let i = 0; i < 25; i++) {
    const fromBottom = 24 - i
    c.fillRect(x, 16 + i * 2, 13, 1, fromBottom < segs ? onCol : offCol)
  }
}

function drawD2Data(c: TftCanvas, st: SimState): void {
  c.setTextWrap(false)
  c.fillRect(0, 0, 160, 80, COL_D2_BG)

  c.setFont('u8g2_font_6x10_tf')
  printInkCenter(c, 'CPU', 0, 30, 4, 11, COL_D2_LABEL)
  printInkCenter(c, 'MEM', 22, 30, 4, 11, COL_D2_LABEL)
  const cpu = Math.min(100, Math.max(0, Math.trunc(st.cpuVal + 0.5)))
  const mem = Math.min(100, Math.max(0, Math.trunc(st.memVal + 0.5)))
  const segsC = Math.min(25, Math.max(0, Math.trunc((cpu * 25 + 99) / 100)))
  const segsM = Math.min(25, Math.max(0, Math.trunc((mem * 25 + 99) / 100)))
  d2VuColumn(c, 9, segsC, COL_D2_PINK, COL_D2_TRACK)
  d2VuColumn(c, 31, segsM, COL_D2_CYAN, COL_D2_TRACK)

  const tempText = st.hasTemp ? `${Math.trunc(st.cpuTemp + 0.5)}°C` : '--'
  c.setFont('u8g2_font_6x10_tf')
  printInkCenter(c, tempText, 0, 52, 67, 11, COL_D2_TEXT)
  c.fillRect(53, 5, 1, 71, COL_D2_TRACK)

  const d2Clock = formatClock(st.tsSec)
  c.setFont('u8g2_font_6x13B_tf')
  const d2ClockW = d2Clock ? measureInk(c, d2Clock).w : 0
  const d2ClockLeft = d2ClockW > 0 ? 156 - d2ClockW + 1 : 157
  let maxD2NameW = d2ClockLeft - 8 - 60
  if (maxD2NameW < 24) maxD2NameW = 24
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, fitInkW(c, st.devName, maxD2NameW), 60, 4, 12, COL_D2_PINK)
  c.setFont('u8g2_font_6x13B_tf')
  printInkRight(c, d2Clock, 156, 4, 12, COL_D2_TEXT)
  c.fillRect(60, 18, 97, 1, COL_D2_TRACK)

  c.setFont('u8g2_font_10x20_tf')
  printInkLeft(c, st.cpuS, 60, 22, 20, COL_D2_PINK)
  printInkLeft(c, st.memS, 60, 43, 20, COL_D2_CYAN)

  c.fillRect(58, 65, 100, 14, COL_D2_PANEL)
  c.fillRect(58, 65, 3, 14, COL_D2_PINK)
  c.setFont('u8g2_font_6x13B_tf')
  const ipFont = measureInk(c, st.ip).w > 90 ? 'u8g2_font_5x8_tf' : 'u8g2_font_6x13B_tf'
  c.setFont(ipFont)
  printInkLeft(c, st.ip, 64, 65, 14, COL_D2_TEXT)

  c.setTextWrap(true)
}

// uiType=tiga：F 光之色带「赤红/蓝紫双平直光条」布局（坐标/字库与 ui_tiga.h 一致，
// 原 19 段 4×3 V 光带直接拉平（x 不变），从中心向两侧对称点亮、无蓝点；由 test_tiga_sim.mjs 与机械生成场景逐像素比对）
function tigaTinyArrow(c: TftCanvas, x: number, y: number, down: boolean, col: number): void {
  if (down) {
    c.fillRect(x + 2, y, 1, 6, col)
    c.fillRect(x, y + 5, 5, 1, col)
    c.fillRect(x + 1, y + 6, 3, 1, col)
    c.fillRect(x + 2, y + 7, 1, 1, col)
  } else {
    c.fillRect(x + 2, y + 2, 1, 6, col)
    c.fillRect(x, y + 2, 5, 1, col)
    c.fillRect(x + 1, y + 1, 3, 1, col)
    c.fillRect(x + 2, y, 1, 1, col)
  }
}

function tigaHeroIpFont(c: TftCanvas, s: string): string {
  c.setFont('u8g2_font_10x20_tf')
  if (measureInk(c, s).w <= 148) return 'u8g2_font_10x20_tf'
  c.setFont('u8g2_font_6x13B_tf')
  if (measureInk(c, s).w <= 140) return 'u8g2_font_6x13B_tf'
  return 'u8g2_font_5x8_tf'
}

function tigaFlatMeter(c: TftCanvas, barY: number, segs: number, onCol: number, offCol: number): void {
  for (let j = -9; j <= 9; j++) {
    const r = j < 0 ? -j : j
    c.fillRect(78 + j * 4, barY, 4, 3, r < segs ? onCol : offCol)
  }
}

function drawTigaData(c: TftCanvas, st: SimState): void {
  c.setTextWrap(false)
  c.fillRect(0, 0, 160, 80, COL_TIGA_BG)

  const tigaClock = formatClock(st.tsSec)
  c.setFont('u8g2_font_6x13B_tf')
  const tigaClockW = tigaClock ? measureInk(c, tigaClock).w : 0
  const tigaClockLeft = tigaClockW > 0 ? 152 - tigaClockW + 1 : 153
  let maxTigaNameW = tigaClockLeft - 8 - 8
  if (maxTigaNameW < 24) maxTigaNameW = 24
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, fitInkW(c, st.devName, maxTigaNameW), 8, 0, 13, COL_TIGA_TEXT)
  c.setFont('u8g2_font_6x13B_tf')
  printInkRight(c, tigaClock, 152, 0, 13, COL_TIGA_TEXT)
  c.fillRect(8, 13, 144, 1, COL_TIGA_TRACK)

  const cpu = Math.min(100, Math.max(0, Math.trunc(st.cpuVal + 0.5)))
  const mem = Math.min(100, Math.max(0, Math.trunc(st.memVal + 0.5)))
  const segsC = cpu > 0 ? Math.min(10, Math.max(1, Math.trunc((cpu * 10 + 50) / 100))) : 0
  const segsM = mem > 0 ? Math.min(10, Math.max(1, Math.trunc((mem * 10 + 50) / 100))) : 0
  tigaFlatMeter(c, 21, segsC, COL_TIGA_RED, COL_TIGA_TRACK)
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, 'CPU', 8, 17, 12, COL_TIGA_RED)
  printInkRight(c, st.cpuS, 152, 17, 12, COL_TIGA_TEXT)

  tigaFlatMeter(c, 38, segsM, COL_TIGA_PURPLE, COL_TIGA_TRACK)
  c.setFont('u8g2_font_7x13B_tf')
  printInkLeft(c, 'MEM', 8, 34, 12, COL_TIGA_PURPLE)
  printInkRight(c, st.memS, 152, 34, 12, COL_TIGA_TEXT)

  const ipFont = tigaHeroIpFont(c, st.ip)
  c.setFont(ipFont)
  printInkCenter(c, st.ip, 0, 160, 47, 15, COL_TIGA_TEXT)

  c.fillRect(0, 64, 160, 16, COL_TIGA_PANEL)
  const tempText = st.hasTemp ? `${Math.trunc(st.cpuTemp + 0.5)}°C` : '--'
  c.setFont('u8g2_font_6x10_tf')
  printInkLeft(c, tempText, 8, 64, 16, COL_TIGA_TEXT)
  const rxS = fmtRate(st.rxBps)
  const txS = fmtRate(st.txBps)
  c.setFont('u8g2_font_5x8_tf')
  const rb = measureInk(c, rxS)
  const tb = measureInk(c, txS)
  const netX = 152 - rb.w - tb.w - 19
  const upX = netX + 8 + rb.w + 4
  tigaTinyArrow(c, netX, 68, true, COL_TIGA_TEXT)
  c.setFont('u8g2_font_5x8_tf')
  printInkLeft(c, rxS, netX + 8, 64, 16, COL_TIGA_TEXT)
  tigaTinyArrow(c, upX, 68, false, COL_TIGA_TEXT)
  c.setFont('u8g2_font_5x8_tf')
  printInkLeft(c, txS, upX + 8, 64, 16, COL_TIGA_TEXT)

  c.setTextWrap(true)
}

// ================= Ergo 专属屏（r1 / r2 / r3） =================
// 与 firmware/fnfo20/ui_r1_shanlan.h、ui_r2_fangtang.h、ui_r3_tingsong.h 同坐标实现，
// 由 source_data_app/fpk/tools/test_ergo_sim.mjs 对 C++ 头文件机械翻译场景逐像素比对（diff = 0）。
// 注意：本区块所有常量与函数均内联在本文件，不依赖额外 import，保证 sync_tft_sim.js 无差打包。

export type ErgoUiType = 'r1' | 'r2' | 'r3'

function ergoFontName(id: number): string {
  switch (id) {
    case 0: return 'u8g2_font_5x8_tf'
    case 1: return 'u8g2_font_6x10_tf'
    case 2: return 'u8g2_font_6x13_tf'
    case 3: return 'u8g2_font_6x13B_tf'
    case 4: return 'u8g2_font_7x13B_tf'
    case 5: return 'u8g2_font_9x15B_tf'
    case 6: return 'u8g2_font_10x20_tf'
    case 7: return 'u8g2_font_wqy12_t_gb2312a'
    case 8: return 'u8g2_font_wqy14_t_gb2312a'
    default: return 'u8g2_font_6x10_tf'
  }
}

function ergoMin(a: number, b: number): number { return a < b ? a : b }
function ergoMax(a: number, b: number): number { return a > b ? a : b }

function ergoBox(c: TftCanvas, x: number, y: number, w: number, h: number, col: number): void {
  const x1 = ergoMin(160, x + w)
  const y1 = ergoMin(80, y + h)
  const bx = ergoMax(0, x)
  const by = ergoMax(0, y)
  if (x1 > bx && y1 > by) c.fillRect(bx, by, x1 - bx, y1 - by, col)
}

function ergoRbox(c: TftCanvas, x: number, y: number, w: number, h: number, col: number): void {
  if (w < 3 || h < 3) {
    ergoBox(c, x, y, w, h, col)
    return
  }
  ergoBox(c, x + 1, y, w - 2, h, col)
  ergoBox(c, x, y + 1, w, h - 2, col)
}

function ergoDot4(c: TftCanvas, x: number, y: number, col: number): void {
  ergoBox(c, x + 1, y, 2, 4, col)
  ergoBox(c, x, y + 1, 4, 2, col)
}

function ergoTinyArrow(c: TftCanvas, x: number, y: number, down: boolean, col: number): void {
  if (down) {
    ergoBox(c, x + 2, y, 1, 6, col)
    ergoBox(c, x, y + 5, 5, 1, col)
    ergoBox(c, x + 1, y + 6, 3, 1, col)
    ergoBox(c, x + 2, y + 7, 1, 1, col)
  } else {
    ergoBox(c, x + 2, y + 2, 1, 6, col)
    ergoBox(c, x, y + 2, 5, 1, col)
    ergoBox(c, x + 1, y + 1, 3, 1, col)
    ergoBox(c, x + 2, y, 1, 1, col)
  }
}

function ergoMeasureW(c: TftCanvas, s: string, fontId: number): number {
  c.setFont(ergoFontName(fontId))
  return measureInk(c, s).w
}

function ergoTextL(c: TftCanvas, s: string, leftX: number, bandY: number, bandH: number, color: number, fontId: number): void {
  c.setFont(ergoFontName(fontId))
  const b = measureInk(c, s)
  if (b.w <= 0) return
  c.setTextColor(color)
  c.setCursor(leftX - b.left, bandY + Math.trunc((bandH - b.h) / 2) - b.top)
  c.print(s)
}

function ergoTextR(c: TftCanvas, s: string, rightX: number, bandY: number, bandH: number, color: number, fontId: number): void {
  c.setFont(ergoFontName(fontId))
  const b = measureInk(c, s)
  if (b.w <= 0) return
  c.setTextColor(color)
  c.setCursor(rightX - b.right, bandY + Math.trunc((bandH - b.h) / 2) - b.top)
  c.print(s)
}

function ergoTextC(c: TftCanvas, s: string, x0: number, w: number, y0: number, h: number, color: number, fontId: number): void {
  c.setFont(ergoFontName(fontId))
  const b = measureInk(c, s)
  if (b.w <= 0) return
  let x = x0 + Math.trunc((w - b.w) / 2) - b.left
  if (x < x0) x = x0
  c.setTextColor(color)
  c.setCursor(x, y0 + Math.trunc((h - b.h) / 2) - b.top)
  c.print(s)
}

// 与机械翻译 preamble 的 textLFit 逐字一致（用于比对测试时严格等价；UI 约定 maxW >= 24）
function ergoTextLFit(c: TftCanvas, s: string, maxW: number, leftX: number, bandY: number, bandH: number, color: number, fontId: number): void {
  if (!s || maxW <= 0) return
  c.setFont(ergoFontName(fontId))
  const chars = Array.from(String(s)).slice(0, 63)
  while (chars.length > 0 && measureInk(c, chars.join('')).w > maxW) chars.pop()
  if (chars.length) ergoTextL(c, chars.join(''), leftX, bandY, bandH, color, fontId)
}

function ergoHeroIpFont(c: TftCanvas, s: string, t10: number, t13: number): number {
  if (ergoMeasureW(c, s, 6) <= t10) return 6
  if (ergoMeasureW(c, s, 3) <= t13) return 3
  return 0
}

interface ErgoDataPayload {
  ipText: string
  clockText: string
  tempText: string
  rxText: string
  txText: string
  cpuText: string
  memText: string
  cpu: number
  mem: number
  nameText: string
}

function buildErgoPayload(st: SimState): ErgoDataPayload {
  return {
    ipText: st.ip,
    clockText: formatClock(st.tsSec),
    tempText: st.hasTemp ? `${Math.trunc(st.cpuTemp + 0.5)}°C` : '--',
    rxText: fmtRate(st.rxBps),
    txText: fmtRate(st.txBps),
    cpuText: st.cpuS,
    memText: st.memS,
    cpu: Math.trunc(st.cpuVal + 0.5),
    mem: Math.trunc(st.memVal + 0.5),
    nameText: st.devName,
  }
}

// ---- R1 山岚专属：墨玉磁贴（ui_r1_shanlan.h） ----
function r1CapsuleMeter(c: TftCanvas, barY: number, pct: number, onColor: number, trackColor: number): void {
  const p = ergoMin(100, ergoMax(0, pct))
  let fw = Math.trunc((p * 72 + 50) / 100)
  if (p > 0 && fw < 2) fw = 2
  if (fw > 72) fw = 72
  ergoRbox(c, 34, barY, 72, 6, trackColor)
  if (fw > 0) ergoRbox(c, 34, barY, fw, 6, onColor)
}

function drawR1Data(c: TftCanvas, st: SimState): void {
  const d = buildErgoPayload(st)
  c.setTextWrap(false)
  ergoBox(c, 0, 0, 160, 80, COL_R1_BG)

  ergoRbox(c, 7, 5, 4, 4, COL_R1_ACC)
  const clockW = ergoMeasureW(c, d.clockText, 3)
  const clockLeft = clockW > 0 ? (153 - clockW + 1) : 154
  let maxNameW = clockLeft - 13 - 6
  if (maxNameW < 24) maxNameW = 24
  ergoTextLFit(c, d.nameText, maxNameW, 13, 0, 14, COL_R1_TEXT, 4)
  ergoTextR(c, d.clockText, 153, 0, 14, COL_R1_MUTED, 3)

  ergoRbox(c, 6, 15, 148, 15, COL_R1_PANEL)
  ergoTextL(c, 'CPU', 11, 15, 15, COL_R1_MUTED, 1)
  r1CapsuleMeter(c, 19, d.cpu, COL_R1_ACC, COL_R1_TRACK)
  ergoTextR(c, d.cpuText, 149, 15, 15, COL_R1_TEXT, 5)

  ergoRbox(c, 6, 32, 148, 15, COL_R1_PANEL)
  ergoTextL(c, 'MEM', 11, 32, 15, COL_R1_MUTED, 1)
  r1CapsuleMeter(c, 36, d.mem, COL_R1_MINT, COL_R1_TRACK)
  ergoTextR(c, d.memText, 149, 32, 15, COL_R1_TEXT, 5)

  const ipFont = ergoHeroIpFont(c, d.ipText, 136, 134)
  ergoTextC(c, d.ipText, 4, 152, 48, 20, COL_R1_TEXT, ipFont)

  ergoRbox(c, 4, 69, 152, 10, COL_R1_PANEL)
  ergoTextL(c, d.tempText, 10, 69, 10, COL_R1_MUTED, 1)
  const rb = ergoMeasureW(c, d.rxText, 0)
  const tb = ergoMeasureW(c, d.txText, 0)
  const netX = 150 - rb - tb - 19
  const upX = netX + 8 + rb + 4
  ergoTinyArrow(c, netX, 70, true, COL_R1_MUTED)
  ergoTextL(c, d.rxText, netX + 8, 69, 10, COL_R1_MUTED, 0)
  ergoTinyArrow(c, upX, 70, false, COL_R1_MUTED)
  ergoTextL(c, d.txText, upX + 8, 69, 10, COL_R1_MUTED, 0)

  c.setTextWrap(true)
}

// ---- R2 方糖专属：硬糖暖白（ui_r2_fangtang.h） ----
function r2CandyRow(c: TftCanvas, barY: number, pct: number, meterColor: number, overColor: number, trackColor: number): void {
  const p = ergoMin(100, ergoMax(0, pct))
  const segs = p > 0 ? ergoMin(10, ergoMax(1, Math.trunc((p * 10 + 50) / 100))) : 0
  for (let i = 0; i < 10; i++) {
    let cc = trackColor
    if (i < segs) cc = i >= 8 ? overColor : meterColor
    ergoRbox(c, 35 + i * 8, barY, 6, 7, cc)
  }
}

function drawR2Data(c: TftCanvas, st: SimState): void {
  const d = buildErgoPayload(st)
  c.setTextWrap(false)
  ergoBox(c, 0, 0, 160, 80, COL_R2_BG)

  ergoBox(c, 0, 0, 160, 16, COL_R2_HEAD)
  ergoDot4(c, 7, 6, COL_R2_DOT)
  const clockW = ergoMeasureW(c, d.clockText, 3)
  const clockLeft = clockW > 0 ? (152 - clockW + 1) : 153
  let maxNameW = clockLeft - 15 - 6
  if (maxNameW < 24) maxNameW = 24
  ergoTextLFit(c, d.nameText, maxNameW, 15, 0, 16, COL_R2_BG, 4)
  ergoTextR(c, d.clockText, 152, 0, 16, COL_R2_BG, 3)

  ergoTextL(c, 'CPU', 8, 20, 14, COL_R2_TEXT, 4)
  r2CandyRow(c, 23, d.cpu, COL_R2_METER, COL_R2_DOT, COL_R2_TRACK)
  ergoTextR(c, d.cpuText, 152, 20, 14, COL_R2_TEXT, 5)
  ergoBox(c, 8, 36, 144, 1, COL_R2_TRACK)

  ergoTextL(c, 'MEM', 8, 38, 14, COL_R2_TEXT, 4)
  r2CandyRow(c, 41, d.mem, COL_R2_METER, COL_R2_DOT, COL_R2_TRACK)
  ergoTextR(c, d.memText, 152, 38, 14, COL_R2_TEXT, 5)

  const ipFont = ergoHeroIpFont(c, d.ipText, 140, 136)
  ergoTextC(c, d.ipText, 4, 152, 52, 17, COL_R2_TEXT, ipFont)

  ergoTextL(c, d.tempText, 8, 70, 10, COL_R2_MUTED, 1)
  const rb = ergoMeasureW(c, d.rxText, 0)
  const tb = ergoMeasureW(c, d.txText, 0)
  const netX = 141 - rb - tb - 19
  const upX = netX + 8 + rb + 4
  ergoTinyArrow(c, netX, 71, true, COL_R2_MUTED)
  ergoTextL(c, d.rxText, netX + 8, 70, 10, COL_R2_MUTED, 0)
  ergoTinyArrow(c, upX, 71, false, COL_R2_MUTED)
  ergoTextL(c, d.txText, upX + 8, 70, 10, COL_R2_MUTED, 0)
  ergoRbox(c, 146, 72, 6, 6, COL_R2_DOT)

  c.setTextWrap(true)
}

// ---- R3 听松专属：宣纸朱印（ui_r3_tingsong.h） ----
function r3AzureScaleRow(c: TftCanvas, barY: number, pct: number, onColor: number, trackColor: number): void {
  const p = ergoMin(100, ergoMax(0, pct))
  const segs = p > 0 ? ergoMin(12, ergoMax(1, Math.trunc((p * 12 + 50) / 100))) : 0
  for (let i = 0; i < 12; i++) {
    ergoBox(c, 33 + i * 7, barY, 5, 4, i < segs ? onColor : trackColor)
  }
}

function r3SealStamp(c: TftCanvas, x: number, y: number, redColor: number, paperColor: number): void {
  ergoRbox(c, x, y, 12, 12, redColor)
  ergoBox(c, x + 2, y + 4, 1, 5, paperColor)
  ergoBox(c, x + 5, y + 2, 2, 7, paperColor)
  ergoBox(c, x + 9, y + 4, 1, 5, paperColor)
  ergoBox(c, x + 2, y + 8, 8, 1, paperColor)
}

function drawR3Data(c: TftCanvas, st: SimState): void {
  const d = buildErgoPayload(st)
  c.setTextWrap(false)
  ergoBox(c, 0, 0, 160, 80, COL_R3_PAPER)

  ergoBox(c, 2, 2, 156, 1, COL_R3_LINE)
  ergoBox(c, 2, 77, 156, 1, COL_R3_LINE)
  ergoBox(c, 2, 3, 1, 74, COL_R3_LINE)
  ergoBox(c, 157, 3, 1, 74, COL_R3_LINE)
  ergoBox(c, 3, 2, 64, 1, COL_R3_AZURE)

  const clockW = ergoMeasureW(c, d.clockText, 3)
  const clockLeft = clockW > 0 ? (149 - clockW + 1) : 150
  let maxNameW = clockLeft - 11 - 6
  if (maxNameW < 24) maxNameW = 24
  ergoTextLFit(c, d.nameText, maxNameW, 11, 4, 11, COL_R3_INK, 4)
  ergoTextR(c, d.clockText, 149, 4, 11, COL_R3_MUTED, 3)

  const ipFont = ergoHeroIpFont(c, d.ipText, 134, 132)
  ergoTextC(c, d.ipText, 8, 144, 16, 18, COL_R3_INK, ipFont)

  ergoTextL(c, 'CPU', 11, 36, 11, COL_R3_MUTED, 1)
  r3AzureScaleRow(c, 40, d.cpu, COL_R3_AZURE, COL_R3_TRACK)
  ergoTextR(c, d.cpuText, 149, 36, 11, COL_R3_AZURE, 3)

  ergoTextL(c, 'MEM', 11, 49, 11, COL_R3_MUTED, 1)
  r3AzureScaleRow(c, 53, d.mem, COL_R3_AZURE, COL_R3_TRACK)
  ergoTextR(c, d.memText, 149, 49, 11, COL_R3_AZURE, 3)

  ergoTextL(c, d.tempText, 11, 63, 11, COL_R3_MUTED, 1)
  const rb = ergoMeasureW(c, d.rxText, 0)
  const tb = ergoMeasureW(c, d.txText, 0)
  const netX = 126 - rb - tb - 19
  const upX = netX + 8 + rb + 4
  ergoTinyArrow(c, netX, 64, true, COL_R3_MUTED)
  ergoTextL(c, d.rxText, netX + 8, 63, 11, COL_R3_MUTED, 0)
  ergoTinyArrow(c, upX, 64, false, COL_R3_MUTED)
  ergoTextL(c, d.txText, upX + 8, 63, 11, COL_R3_MUTED, 0)

  r3SealStamp(c, 138, 62, COL_R3_SEAL, COL_R3_PAPER)

  c.setTextWrap(true)
}

/** 计算当前输入在真机上应显示的 160×80 RGB565 像素帧 */
export function renderTftFrame(input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): Uint16Array {
  preloadTftFonts()
  const st = buildState(input)
  const c = new TftCanvas()
  const u = input.uiType
  const uiType =
    u === 'default' || u === 'bars' || u === 'dash' || u === 'eva' || u === 'd1' || u === 'd2' || u === 'tiga' ||
    u === 'r1' || u === 'r2' || u === 'r3'
      ? u
      : 'card'
  applyPalette(uiType, accentOverride, colorsOverride)
  if (uiType === 'default') drawClassicData(c, st)
  else if (uiType === 'bars') drawBarsData(c, st)
  else if (uiType === 'dash') drawDashData(c, st)
  else if (uiType === 'eva') drawEvaData(c, st)
  else if (uiType === 'd1') drawD1Data(c, st)
  else if (uiType === 'd2') drawD2Data(c, st)
  else if (uiType === 'tiga') drawTigaData(c, st)
  else if (uiType === 'r1') drawR1Data(c, st)
  else if (uiType === 'r2') drawR2Data(c, st)
  else if (uiType === 'r3') drawR3Data(c, st)
  else drawCardData(c, st)
  return c.buf
}

let offscreenCanvas: HTMLCanvasElement | null = null
let offscreenCtx: CanvasRenderingContext2D | null = null
let offscreenImg: ImageData | null = null

/** 将像素帧画到目标 canvas（最近邻无插值放大，浏览器显示的就是这 160×80 像素本身） */
export function drawTftFrameToCanvas(target: HTMLCanvasElement, input: TftInput, accentOverride?: string, colorsOverride?: TftColorsOverride): void {
  if (!offscreenCanvas || !offscreenCtx || !offscreenImg) {
    offscreenCanvas = document.createElement('canvas')
    offscreenCanvas.width = W
    offscreenCanvas.height = H
    offscreenCtx = offscreenCanvas.getContext('2d')
    offscreenImg = new ImageData(W, H)
  }
  if (!offscreenCtx || !offscreenImg || !offscreenCanvas) return
  const buf = renderTftFrame(input, accentOverride, colorsOverride)
  const data = offscreenImg.data
  for (let i = 0; i < buf.length; i++) {
    const v = buf[i]
    const r5 = (v >> 11) & 0x1f
    const g6 = (v >> 5) & 0x3f
    const b5 = v & 0x1f
    const o = i * 4
    data[o] = (r5 << 3) | (r5 >> 2)
    data[o + 1] = (g6 << 2) | (g6 >> 4)
    data[o + 2] = (b5 << 3) | (b5 >> 2)
    data[o + 3] = 255
  }
  offscreenCtx.putImageData(offscreenImg, 0, 0)
  const ctx = target.getContext('2d')
  if (!ctx) return
  ctx.imageSmoothingEnabled = false
  ctx.drawImage(offscreenCanvas, 0, 0, target.width, target.height)
}
