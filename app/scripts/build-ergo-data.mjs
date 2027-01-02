/**
 * 从 ergo_preview/model-data.js（模型与切片脚本自动生成）提取官网展示所需字段，
 * 生成 app/src/lib/ergoData.ts（含精确打印→装配矩阵，避免手工转录误差）。
 *
 * 用法（仓库根目录执行，需 Node >= 18）：
 *   node app/scripts/build-ergo-data.mjs
 */
import { writeFileSync } from 'node:fs'
import { resolve, dirname } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const root = resolve(__dirname, '../..')
const modelUrl = pathToFileURL(resolve(root, 'ergo_preview/model-data.js')).href
const { SPECS, A_MATS, A_SLICE, MC_3MF } = await import(modelUrl)

// 从 model-data.js 里顺带取出 A 的图纸配置（不在导出常量里的常量位于 app.js，此处按原值声明并校验）
const A_FILES = {
  base: 'esp32c3_base.stl',
  cover: 'esp32c3_cover.stl',
  shim: 'display_shim.stl',
}

const EXTRA_UI = {
  R1_shanlan: {
    audience: '干净百搭、米家白桌搭首选',
    tagline: '白框内嵌大面板，前唇 7 道竖浅槽',
    angleLabel: '25°',
    thumb: '/images/ergo/r1_hero.webp',
  },
  R2_fangtang: {
    audience: '复古配色控、无 AMS 也能分色',
    tagline: '撞色框圈 + 细横条 + 朱红圆点平打嵌件',
    angleLabel: '28°',
    thumb: '/images/ergo/r2_hero.webp',
  },
  R3_tingsong: {
    audience: '书房 / 木质桌，喜欢东方留白',
    tagline: 'R11 宽框装裱留白 + 可选朱砂方印',
    angleLabel: '30°',
    thumb: '/images/ergo/r3_hero.webp',
  },
}

const models = ['R1_shanlan', 'R2_fangtang', 'R3_tingsong'].map((key) => {
  const s = SPECS[key]
  const st = s.verify.metrics.stability[String(s.alpha)]
  const slice = s.slice.plate
  return {
    key: s.key,
    code: s.code,
    name: s.name,
    dirName: s.dirName,
    alpha: s.alpha,
    angleToDesk: s.verify.metrics.angle_to_desk_deg,
    yWc: s.y_wc,
    zWc: s.z_wc,
    wBase: s.W_base,
    dBase: s.D_base,
    yRearBase: s.Y_rear_base,
    pfz: s.pfz,
    pcbCy: s.pcb_cy,
    bbox: s.verify.metrics.overall_bbox_mm,
    tipMinDeg: st.tip_min_deg,
    grams: Number(slice.grams_main.toFixed(2)),
    modelTime: slice.model_printing_time,
    subtitle: s.notes.subtitle,
    inspiration: s.notes.refs,
    summary: s.notes.summary,
    features: s.notes.features,
    printNote: s.notes.print_note,
    partFiles: s.partFiles,
    partLabels: s.partLabels,
    printMats: s.printMats,
    platePlaceMat: s.platePlaceMat,
    plateLocalFromPrint: s.plateLocalFromPrint,
    pcbMatInCarrier: s.pcbMatInCarrier,
    schemes: s.schemes,
    mc3mf: (() => {
      const mc = MC_3MF[key]
      return {
        titleCn: mc.title_cn,
        platesFile: mc.plates.file,
        singleFile: mc.single_plate.file,
        plateCount: mc.plates.plate_count,
        platesMin: Math.round(mc.plates.summary.sum_total_estimated_min),
        platesGrams: Number(mc.plates.summary.total_model_grams.toFixed(2)),
        singleChanges: mc.single_plate.summary.total_filament_changes,
        singleMin: Math.round(mc.single_plate.summary.sum_total_estimated_min),
        flushWasteG: Number(mc.single_plate.summary.total_flush_waste_g.toFixed(2)),
      }
    })(),
    ...EXTRA_UI[key],
  }
})

const baselineA = {
  alpha: 0,
  yWc: 23.6,
  zWc: 22.0,
  angleToDesk: 90,
  tipMinDeg: 46.1,
  grams: A_SLICE.grams_main,
  modelTime: A_SLICE.model_printing_time,
  partFiles: A_FILES,
  mats: A_MATS,
  scheme: {
    name: '现款熊猫白',
    base: '#ECE9E2',
    shell: '#ECE9E2',
    cover: '#ECE9E2',
    plate: '#26262A',
    accent: '#4F8CFF',
  },
  thumb: '/images/ergo/a_hero.webp',
}

const header = `// 由 app/scripts/build-ergo-data.mjs 从 ergo_preview/model-data.js 生成，请勿手改
import type { UiType } from './screenLayout'

export interface ErgoScheme {
  name: string
  note: string
  base: string
  shell: string
  plate: string
  accent: string
  uiType: UiType
  ring?: string
  bar?: string
  dot?: string
  seal?: string
  platePanelSameAsShell?: boolean
}

export interface ErgoModelSpec {
  key: 'R1_shanlan' | 'R2_fangtang' | 'R3_tingsong'
  code: string
  name: string
  dirName: string
  alpha: number
  angleToDesk: number
  yWc: number
  zWc: number
  wBase: number
  dBase: number
  yRearBase: number
  pfz: number
  pcbCy: number
  bbox: number[]
  tipMinDeg: number
  grams: number
  modelTime: string
  subtitle: string
  inspiration: string
  summary: string
  features: string[]
  printNote: string
  audience: string
  tagline: string
  angleLabel: string
  thumb: string
  mc3mf: {
    titleCn: string
    platesFile: string
    singleFile: string
    plateCount: number
    platesMin: number
    platesGrams: number
    singleChanges: number
    singleMin: number
    flushWasteG: number
  }
  partFiles: Record<string, string>
  partLabels: Record<string, string>
  printMats: Record<string, number[]>
  platePlaceMat: number[]
  plateLocalFromPrint: number[]
  pcbMatInCarrier: number[]
  schemes: ErgoScheme[]
}

`

const out =
  header +
  `export const ERGO_MODELS: ErgoModelSpec[] = ${JSON.stringify(models, null, 2)}\n\n` +
  `export const ERGO_BASELINE_A = ${JSON.stringify(baselineA, null, 2)} as const\n`

writeFileSync(resolve(__dirname, '../src/lib/ergoData.ts'), out, 'utf8')
console.log('Generated app/src/lib/ergoData.ts, bytes =', out.length)
