/**
 * Ergo 三款专属屏幕界面展示配置（uiType = r1 / r2 / r3）。
 *
 * - 像素绘制实现在 app/src/lib/tftSim.ts，与固件规范头文件 ui_r1_shanlan.h / ui_r2_fangtang.h /
 *   ui_r3_tingsong.h 通过 test_ergo_sim.mjs 逐像素比对一致（1011 帧 0 差异）。
 * - 每款 7 个配色槽位，palettes 与 ergoData.ts 中对应外壳模型的 schemes（CMF 配色卡）按索引一一搭配。
 * - 当前作为官网专属界面预览与展示联动使用；不占用首屏 8 款通用布局编号与全局 screenLayout 状态。
 */

export type ErgoScreenId = 'r1' | 'r2' | 'r3'
export type ErgoModelKey = 'R1_shanlan' | 'R2_fangtang' | 'R3_tingsong'

export interface ErgoScreenMeta {
  uiType: ErgoScreenId
  modelKey: ErgoModelKey
  badge: string
  name: string
  shortDesc: string
  desc: string
  colorKeys: string[]
  palettes: Record<string, string>[]
}

export const ERGO_SCREEN_META: Record<ErgoModelKey, ErgoScreenMeta> = {
  R1_shanlan: {
    uiType: 'r1',
    modelKey: 'R1_shanlan',
    badge: 'R1 专属',
    name: '墨玉磁贴',
    shortDesc: '深墨双圆角磁贴 · 冰蓝/薄荷胶囊光条',
    desc: '深墨底圆角磁贴融入内嵌大黑面板，CPU 胶囊主色随外壳点缀色联动，中部大 IP 悬浮于黑玻璃留白中。',
    colorKeys: ['bg', 'panel', 'accent', 'mint', 'text', 'muted', 'track'],
    palettes: [
      { bg: '#0E1117', panel: '#1B202B', accent: '#5BB8FF', mint: '#46D6B0', text: '#F4F6FA', muted: '#8A94A6', track: '#2C3444' },
      { bg: '#121012', panel: '#232025', accent: '#E8A255', mint: '#67CBB4', text: '#FAF4EC', muted: '#9E948A', track: '#383238' },
      { bg: '#0C131C', panel: '#172333', accent: '#56B6F7', mint: '#4AD8C8', text: '#EEF6FF', muted: '#8598AE', track: '#26374C' },
      { bg: '#141518', panel: '#25272C', accent: '#4A9EFF', mint: '#55D6B0', text: '#FFFFFF', muted: '#969CA8', track: '#383B44' },
    ],
  },
  R2_fangtang: {
    uiType: 'r2',
    modelKey: 'R2_fangtang',
    badge: 'R2 专属',
    name: '硬糖暖白',
    shortDesc: '橄榄顶栏朱红点 · 10 格硬糖条超载亮红',
    desc: '少见的浅底复古仪表：橄榄绿顶栏内嵌朱红圆点呼应下巴红点嵌件，10 格硬糖分格在第 9–10 格高负载区点亮朱红。',
    colorKeys: ['bg', 'head', 'dot', 'text', 'meter', 'track', 'muted'],
    palettes: [
      { bg: '#F2EFE6', head: '#6E7B5B', dot: '#CF2E20', text: '#23262B', meter: '#4F5B43', track: '#DAD6CA', muted: '#6B7064' },
      { bg: '#F0E8D6', head: '#9A7438', dot: '#E07A2F', text: '#2B2620', meter: '#7D5D2E', track: '#DCD0B8', muted: '#7A6E5A' },
      { bg: '#F2EFE7', head: '#4E879B', dot: '#DE4B3E', text: '#1F2930', meter: '#3D7185', track: '#D6DEDC', muted: '#62757D' },
      { bg: '#EFECE4', head: '#3A3B3F', dot: '#CF2E20', text: '#1B1D21', meter: '#3A3B3F', track: '#D8D4CA', muted: '#6E7075' },
    ],
  },
  R3_tingsong: {
    uiType: 'r3',
    modelKey: 'R3_tingsong',
    badge: 'R3 专属',
    name: '宣纸朱印',
    shortDesc: '装裱细内框 · 天青细尺 · 白文山纹印章',
    desc: '宣纸底配装裱细内框与顶边天青起笔，墨字 IP 作画芯、天青细格作尺，右下角落一枚白文「山」字朱砂章，与外壳方印内外成对。',
    colorKeys: ['paper', 'ink', 'azure', 'seal', 'muted', 'track', 'line'],
    palettes: [
      { paper: '#F4F1E9', ink: '#252A28', azure: '#5E938C', seal: '#C22B1F', muted: '#787C76', track: '#DED9CD', line: '#D5D9D2' },
      { paper: '#EDF3EF', ink: '#1F2E2B', azure: '#4B857C', seal: '#C22B1F', muted: '#697D78', track: '#D5E3DD', line: '#C4D8D1' },
      { paper: '#F2E8D8', ink: '#2E2620', azure: '#5A7D73', seal: '#B0281D', muted: '#847664', track: '#E1D4C0', line: '#D8CAB4' },
    ],
  },
}

export function isErgoScreenId(v: string): v is ErgoScreenId {
  return v === 'r1' || v === 'r2' || v === 'r3'
}

export function getErgoScreenColors(modelKey: ErgoModelKey, schemeIdx: number): Record<string, string> {
  const m = ERGO_SCREEN_META[modelKey]
  return m.palettes[schemeIdx] ?? m.palettes[0]
}
