// 由 app/scripts/build-ergo-data.mjs 从 ergo_preview/model-data.js 生成，请勿手改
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

export const ERGO_MODELS: ErgoModelSpec[] = [
  {
    "key": "R1_shanlan",
    "code": "R1",
    "name": "山岚",
    "dirName": "R1_shanlan",
    "alpha": 25,
    "angleToDesk": 65,
    "yWc": 9.5,
    "zWc": 30.091149752376538,
    "wBase": 50,
    "dBase": 46.516764,
    "yRearBase": -25,
    "pfz": 2.4,
    "pcbCy": -11.8,
    "bbox": [
      50,
      46.52,
      51.54
    ],
    "tipMinDeg": 49.6,
    "grams": 32.84,
    "modelTime": "1h 14m 5s",
    "subtitle": "米家风圆润楔形 · 大面板内嵌",
    "inspiration": "小米智能家庭屏 Mini",
    "summary": "把 40×45×42 的竖直方盒子改成后倾 25° 的圆润楔形：白壳里嵌一整块深色圆角面板，屏幕像从黑玻璃里浮出来。底座前唇改为 7 道竖直浅装饰槽（深 1.2mm），主板散热走底部散热孔与后壁竖槽。",
    "features": [
      "25° 后倾（与桌面 65°），屏心离地约 30.1mm（现款 A 为 22mm）",
      "正面 0 螺丝：取消 A 前面板 4 颗 ⌀3.5 大沉孔，底部 4×M2×8 深井藏头锁付",
      "屏托板正面直接作为深色大面板，前唇与导槽压住边缘，无双重框线",
      "一体化平齐底板：接缝处与上盖外轮廓等大（四边 0 外挑），四角弧度与上盖完全重合；前唇 7 道竖直浅装饰槽；板坑底 1 根居中筋两格通孔",
      "Super Mini 实测板身 22.6mm 紧配坑（长 22.8 宽 18.4）直装免补片且板坑位置不动；后壁 Type-C 小圆角口 10.8×4.8（底 Z=2.0 低于坑底，板坑不动、后壁走廊 1.8mm）"
    ],
    "printNote": "三件主体 + 屏幕内托板（三款通用同一屏幕孔位界面）。全部平底/背面贴床免支撑；框体导槽顶为缓角，内槽无需支撑。",
    "partFiles": {
      "base": "base.stl",
      "shell": "shell.stl",
      "plate": "plate.stl"
    },
    "partLabels": {
      "base": "底座（前唇竖直浅槽装饰）",
      "shell": "圆润楔形斜壳（侧导槽）",
      "plate": "屏幕内托板（A 同源孔位）"
    },
    "printMats": {
      "base": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1
      ],
      "shell": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        10,
        0,
        0,
        0,
        1
      ],
      "plate": [
        1,
        0,
        0,
        -20,
        0,
        0.4226183,
        0.9063078,
        15.8974168,
        0,
        -0.9063078,
        0.4226183,
        8.8,
        0,
        0,
        0,
        1
      ]
    },
    "platePlaceMat": [
      1,
      0,
      0,
      -20,
      0,
      -0.4226183,
      -0.9063078,
      18.7976018,
      0,
      0.9063078,
      -0.4226183,
      10.1523784,
      0,
      0,
      0,
      1
    ],
    "plateLocalFromPrint": [
      1,
      0,
      0,
      0,
      0,
      -1,
      0,
      0,
      0,
      0,
      -1,
      3.2,
      0,
      0,
      0,
      1
    ],
    "pcbMatInCarrier": [
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      -11.8,
      0,
      0,
      1,
      2.4,
      0,
      0,
      0,
      1
    ],
    "schemes": [
      {
        "name": "米家暖白",
        "note": "参考小米家庭屏 Mini：暖白机身 + 深黑内嵌大面板，屏幕最聚焦，百搭书桌/床头",
        "base": "#E4E1D8",
        "shell": "#F2F0EA",
        "plate": "#181A1F",
        "accent": "#4F8CFF",
        "uiType": "dash"
      },
      {
        "name": "燕麦奶杏",
        "note": "低饱和奶杏壳配浅砂底座与深咖面板，柔和奶油桌搭风",
        "base": "#D8CAB6",
        "shell": "#EFE5D7",
        "plate": "#25201C",
        "accent": "#E59A4C",
        "uiType": "card"
      },
      {
        "name": "玄青暗夜",
        "note": "深藏青灰壳体一体，低调融进深色显示器与桌面设备",
        "base": "#232B36",
        "shell": "#2E3A48",
        "plate": "#14181E",
        "accent": "#56B6F7",
        "uiType": "dash"
      },
      {
        "name": "全白素瓷",
        "note": "通体暖白统一色调，只靠面板与光影分层，极简干净",
        "base": "#E6E3DB",
        "shell": "#F3F1EB",
        "plate": "#F3F1EB",
        "accent": "#3B82C4",
        "uiType": "card",
        "platePanelSameAsShell": true
      }
    ],
    "mc3mf": {
      "titleCn": "R1 山岚 · 米家暖白",
      "platesFile": "R1_shanlan_mijia_plates_3slot.3mf",
      "singleFile": "R1_shanlan_mijia_single_plate_3slot.3mf",
      "plateCount": 3,
      "platesMin": 76,
      "platesGrams": 32.79,
      "singleChanges": 65,
      "singleMin": 195,
      "flushWasteG": 24.26
    },
    "audience": "干净百搭、米家白桌搭首选",
    "tagline": "白框内嵌大面板，前唇 7 道竖浅槽",
    "angleLabel": "25°",
    "thumb": "/images/ergo/r1_hero.webp"
  },
  {
    "key": "R2_fangtang",
    "code": "R2",
    "name": "方糖",
    "dirName": "R2_fangtang",
    "alpha": 28,
    "angleToDesk": 62,
    "yWc": 9,
    "zWc": 29.72715604381125,
    "wBase": 50,
    "dBase": 46.527741,
    "yRearBase": -25,
    "pfz": 2.4,
    "pcbCy": -11.8,
    "bbox": [
      50,
      46.53,
      50.42
    ],
    "tipMinDeg": 50.1,
    "grams": 33.96,
    "modelTime": "1h 20m 3s",
    "subtitle": "制糖工厂×闪极暖白 · 硬糖复古",
    "inspiration": "制糖工厂硬糖 35W · 闪极 Retro 暖白与细竖槽",
    "summary": "挺括小 R 方糖楔形体，屏幕后倾 28°。复古米白壳配一圈独立撞色圆角框圈，下巴一条细横条平片嵌件与一颗朱红圆点，侧翼藏三组细竖槽节奏。",
    "features": [
      "框圈 ring、细横条 bar、圆点 dot 都是 0.8mm 平片（4 层），平放异色打印后嵌入盲槽即齐平，无 AMS 也能玩分色",
      "细横条 bar.stl 与朱红圆点 dot.stl 同为 0.8mm 平片嵌入盲槽：斜面图案全靠平打件保证锐利，不受层纹锯齿影响",
      "左右侧壁后翼各 3 条 1.4mm 细竖槽：全部位于导槽后方与螺丝柱之外的实心区，不伤导槽强度",
      "28° 后倾比 R1 更直立一点，细横条嵌件与红点形成博朗式不对称平衡",
      "底座前立面一条 0.8mm 细水平腰线凹槽；底板与上盖接缝等大平齐（0 外挑）、四角弧度完全重合"
    ],
    "printNote": "base / shell / plate 三件主体 + ring / bar / dot 三个 4 层平片嵌件。外圈单边留 0.08mm、圆点留 0.06mm 间隙，嵌入后点一点白胶或双面胶即牢。ring/bar 同色、dot 朱红，只需两卷料。",
    "partFiles": {
      "base": "base.stl",
      "shell": "shell.stl",
      "plate": "plate.stl",
      "ring": "ring.stl",
      "bar": "bar.stl",
      "dot": "dot.stl"
    },
    "partLabels": {
      "base": "复古小方底座",
      "shell": "小 R 方糖斜壳（侧翼 3 竖槽）",
      "plate": "屏幕内托板",
      "ring": "撞色圆角框圈（独立 0.8mm 平片）",
      "bar": "细横条嵌件（0.8mm 平片）",
      "dot": "朱红圆点嵌件（⌀4.2）"
    },
    "printMats": {
      "base": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1
      ],
      "shell": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        10,
        0,
        0,
        0,
        1
      ],
      "plate": [
        1,
        0,
        0,
        -20,
        0,
        0.4694716,
        0.8829476,
        16.5029421,
        0,
        -0.8829476,
        0.4694716,
        8.8,
        0,
        0,
        0,
        1
      ],
      "ring": [
        1,
        0,
        0,
        0,
        0,
        -0.4694716,
        -0.8829476,
        10.5893057,
        0,
        0.8829476,
        -0.4694716,
        30.5722049,
        0,
        0,
        0,
        1
      ],
      "bar": [
        1,
        0,
        0,
        -4,
        0,
        -0.4694716,
        -0.8829476,
        18.4764279,
        0,
        0.8829476,
        -0.4694716,
        15.7386853,
        0,
        0,
        0,
        1
      ],
      "dot": [
        1,
        0,
        0,
        10,
        0,
        -0.4694716,
        -0.8829476,
        18.4764279,
        0,
        0.8829476,
        -0.4694716,
        15.7386853,
        0,
        0,
        0,
        1
      ]
    },
    "platePlaceMat": [
      1,
      0,
      0,
      -20,
      0,
      -0.4694716,
      -0.8829476,
      19.3283744,
      0,
      0.8829476,
      -0.4694716,
      10.302309,
      0,
      0,
      0,
      1
    ],
    "plateLocalFromPrint": [
      1,
      0,
      0,
      0,
      0,
      -1,
      0,
      0,
      0,
      0,
      -1,
      3.2,
      0,
      0,
      0,
      1
    ],
    "pcbMatInCarrier": [
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      -11.8,
      0,
      0,
      1,
      2.4,
      0,
      0,
      0,
      1
    ],
    "schemes": [
      {
        "name": "硬糖橄榄",
        "note": "制糖工厂硬糖 35W 配色关系：复古米白壳 + 橄榄绿底座与框圈 + 一颗朱红圆点",
        "base": "#6E7B5B",
        "shell": "#EFECE2",
        "plate": "#23262B",
        "ring": "#6E7B5B",
        "bar": "#6E7B5B",
        "dot": "#CF2E20",
        "accent": "#E07A2F",
        "uiType": "bars"
      },
      {
        "name": "4239C 暖麦",
        "note": "闪极 Retro 同款暖麦米白 CMF（Pantone 4239C 意象）+ 焦糖框圈与暖橙点",
        "base": "#D6C9AC",
        "shell": "#E7DDC5",
        "plate": "#2B2620",
        "ring": "#C9B690",
        "bar": "#B99655",
        "dot": "#E07A2F",
        "accent": "#F0A03C",
        "uiType": "default"
      },
      {
        "name": "天青奶白",
        "note": "雪漫天式的低饱和天青框圈与底座，配奶白壳与一点朱红，清爽复古",
        "base": "#8FB2BE",
        "shell": "#F2EFE7",
        "plate": "#1F2930",
        "ring": "#8FB2BE",
        "bar": "#8FB2BE",
        "dot": "#DE4B3E",
        "accent": "#23A7E0",
        "uiType": "d1"
      },
      {
        "name": "芝麻奶糖",
        "note": "暖白壳 + 深炭底座/框圈 + 红点，博朗式黑白灰加一点红",
        "base": "#3A3B3F",
        "shell": "#EFECE4",
        "plate": "#1B1D21",
        "ring": "#3A3B3F",
        "bar": "#3A3B3F",
        "dot": "#CF2E20",
        "accent": "#E0483E",
        "uiType": "dash"
      }
    ],
    "mc3mf": {
      "titleCn": "R2 方糖 · 硬糖橄榄",
      "platesFile": "R2_fangtang_olive_plates_4slot.3mf",
      "singleFile": "R2_fangtang_olive_single_plate_4slot.3mf",
      "plateCount": 4,
      "platesMin": 82,
      "platesGrams": 34.05,
      "singleChanges": 69,
      "singleMin": 219,
      "flushWasteG": 32.01
    },
    "audience": "复古配色控、无 AMS 也能分色",
    "tagline": "撞色框圈 + 细横条 + 朱红圆点平打嵌件",
    "angleLabel": "28°",
    "thumb": "/images/ergo/r2_hero.webp"
  },
  {
    "key": "R3_tingsong",
    "code": "R3",
    "name": "听松",
    "dirName": "R3_tingsong",
    "alpha": 30,
    "angleToDesk": 60,
    "yWc": 8,
    "zWc": 28.652558883257655,
    "wBase": 50,
    "dBase": 45.155811,
    "yRearBase": -23.5,
    "pfz": 2.4,
    "pcbCy": -10.3,
    "bbox": [
      50,
      45.16,
      48.51
    ],
    "tipMinDeg": 50.8,
    "grams": 30.8,
    "modelTime": "1h 11m 8s",
    "subtitle": "中式留白装裱 · 宋瓷小画框",
    "inspiration": "中式宽框装裱留白 · 宋瓷天青 · 猫王式温润圆角",
    "summary": "把 0.96 寸小屏当作一枚微缩画芯，用 R11 大圆角宽边画框裱起来：外框再套一圈内凹装裱卡纸台阶（mat step），27.6×16.6 小视窗藏在内层，下巴右下一枚细方章底款，立在鹅卵石托盘上。",
    "features": [
      "30° 后倾（与桌面 60°），三款固定角里最斜，适合放在键盘前沿最近距离读屏",
      "三层框景：R11 大圆角外框 → 0.7mm 深内凹装裱卡纸圈 → 小画芯视窗，正面 0 字标 0 螺丝",
      "下巴右下一枚可换色朱砂方印 seal.stl（0.8mm 平片嵌入齐平）；不打嵌件时壳面自留 4.2mm 小方框暗款，一样雅致",
      "一体化平齐底座：与上盖接缝等大、四角弧度与 R11 外框完全重合（0 外挑），带底面脚垫槽；后壁 5 个圆孔散热",
      "视窗比内屏窗口略大一圈，形成细内影缝，有效像素 0 遮挡"
    ],
    "printNote": "base / shell / plate 三件主体（屏幕界面与 A 同源）+ 可选 seal.stl 方印平片。全部免支撑；单色玩家只打三件主体即带小方框暗款。",
    "partFiles": {
      "base": "base.stl",
      "shell": "shell.stl",
      "plate": "plate.stl",
      "seal": "seal.stl"
    },
    "partLabels": {
      "base": "鹅卵石托盘底座",
      "shell": "R11 宽边框相框斜壳（装裱内框+方印槽）",
      "plate": "屏幕内托板",
      "seal": "朱砂方印嵌件（可选，0.8mm 平片）"
    },
    "printMats": {
      "base": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1
      ],
      "shell": [
        1,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        9,
        0,
        0,
        0,
        1
      ],
      "plate": [
        1,
        0,
        0,
        -20,
        0,
        0.5,
        0.8660254,
        16.2287187,
        0,
        -0.8660254,
        0.5,
        8,
        0,
        0,
        0,
        1
      ],
      "seal": [
        1,
        0,
        0,
        12,
        0,
        -0.5,
        -0.8660254,
        17.6320508,
        0,
        0.8660254,
        -0.5,
        15.9693575,
        0,
        0,
        0,
        1
      ]
    },
    "platePlaceMat": [
      1,
      0,
      0,
      -20,
      0,
      -0.5,
      -0.8660254,
      19,
      0,
      0.8660254,
      -0.5,
      9.6,
      0,
      0,
      0,
      1
    ],
    "plateLocalFromPrint": [
      1,
      0,
      0,
      0,
      0,
      -1,
      0,
      0,
      0,
      0,
      -1,
      3.2,
      0,
      0,
      0,
      1
    ],
    "pcbMatInCarrier": [
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      -10.3,
      0,
      0,
      1,
      2.4,
      0,
      0,
      0,
      1
    ],
    "schemes": [
      {
        "name": "宣纸白瓷",
        "note": "宣纸暖白大圆角宽框 + 浅砂托盘底座，小画芯在留白中点亮",
        "base": "#E9E5DA",
        "shell": "#F4F1E9",
        "plate": "#222428",
        "seal": "#C22B1F",
        "accent": "#4F8CFF",
        "uiType": "default"
      },
      {
        "name": "宋瓷天青",
        "note": "低饱和宋瓷青釉色相框配暖白底座，取自东方青瓷与雪漫天天青色灵感",
        "base": "#EFECE3",
        "shell": "#A4C0BA",
        "plate": "#22302E",
        "seal": "#C22B1F",
        "accent": "#2FB8A3",
        "uiType": "bars"
      },
      {
        "name": "原木暖沙",
        "note": "浅原木暖沙色相框 + 胡桃咖底座，适合木质桌面与书房",
        "base": "#5B483B",
        "shell": "#DCC5A4",
        "plate": "#2C251F",
        "seal": "#B0281D",
        "accent": "#E8A33D",
        "uiType": "card"
      }
    ],
    "mc3mf": {
      "titleCn": "R3 听松 · 宣纸白瓷",
      "platesFile": "R3_tingsong_xuanzhi_plates_4slot.3mf",
      "singleFile": "R3_tingsong_xuanzhi_single_plate_4slot.3mf",
      "plateCount": 4,
      "platesMin": 74,
      "platesGrams": 31.08,
      "singleChanges": 64,
      "singleMin": 192,
      "flushWasteG": 24.41
    },
    "audience": "书房 / 木质桌，喜欢东方留白",
    "tagline": "R11 宽框装裱留白 + 可选朱砂方印",
    "angleLabel": "30°",
    "thumb": "/images/ergo/r3_hero.webp"
  }
]

export const ERGO_BASELINE_A = {
  "alpha": 0,
  "yWc": 23.6,
  "zWc": 22,
  "angleToDesk": 90,
  "tipMinDeg": 46.1,
  "grams": 24.3,
  "modelTime": "59m 39s",
  "partFiles": {
    "base": "esp32c3_base.stl",
    "cover": "esp32c3_cover.stl",
    "shim": "display_shim.stl"
  },
  "mats": {
    "base": [
      1,
      0,
      0,
      -20,
      0,
      1,
      0,
      -24,
      0,
      0,
      1,
      0,
      0,
      0,
      0,
      1
    ],
    "cover": [
      1,
      0,
      0,
      -20,
      0,
      1,
      0,
      -24,
      0,
      0,
      1,
      0,
      0,
      0,
      0,
      1
    ],
    "shim": [
      1,
      0,
      0,
      -20,
      0,
      0,
      -1,
      24,
      0,
      1,
      0,
      0,
      0,
      0,
      0,
      1
    ],
    "pcb_in_base": [
      1,
      0,
      0,
      20,
      0,
      1,
      0,
      12.5,
      0,
      0,
      1,
      1.8,
      0,
      0,
      0,
      1
    ]
  },
  "scheme": {
    "name": "现款熊猫白",
    "base": "#ECE9E2",
    "shell": "#ECE9E2",
    "cover": "#ECE9E2",
    "plate": "#26262A",
    "accent": "#4F8CFF"
  },
  "thumb": "/images/ergo/a_hero.webp"
} as const
