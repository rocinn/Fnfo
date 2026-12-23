// 由 eva_preview/concept/verify_eva.py 自动生成，请勿手改
export const MESH_REPORT = {
  "generatedBy": "eva_preview/concept/verify_eva.py",
  "allPass": true,
  "checks": [
    {
      "name": "网格封闭流形 · all",
      "pass": true,
      "detail": "9,600 面，非流形边 0，包络 [0.0, 0.0, -1.6] ~ [40.0, 42.0, 3.2]"
    },
    {
      "name": "网格封闭流形 · body",
      "pass": true,
      "detail": "8,904 面，非流形边 0，包络 [0.0, 0.0, -1.2] ~ [40.0, 42.0, 3.2]"
    },
    {
      "name": "网格封闭流形 · trim",
      "pass": true,
      "detail": "476 面，非流形边 0，包络 [3.3, 5.65, -1.6] ~ [36.7, 40.05, -1.2]"
    },
    {
      "name": "网格封闭流形 · signal",
      "pass": true,
      "detail": "24 面，非流形边 0，包络 [8.6, 9.8, -1.2] ~ [31.4, 12.35, 0.0]"
    },
    {
      "name": "网格封闭流形 · core",
      "pass": true,
      "detail": "220 面，非流形边 0，包络 [18.55, 7.9, -1.2] ~ [21.45, 10.8, 0.0]"
    },
    {
      "name": "整体外廓不越出 A 的 40×42",
      "pass": true,
      "detail": "局部 XYZ min=[0.0, 0.0, -1.6] max=[40.0, 42.0, 3.2]（装配世界包络 40 × 49.6 × 42 mm）"
    },
    {
      "name": "四色分件体积守恒（无重叠/无遗漏）",
      "pass": true,
      "detail": "一体件 4545.094 mm³ vs 四件和 4545.094 mm³，相对差 0.00000%"
    },
    {
      "name": "屏幕视窗 25.5×14.1 零遮挡贯通",
      "pass": true,
      "detail": "55 个视窗采样点（含紧贴内唇点）全部无实体"
    },
    {
      "name": "四角 ⌀2.3 通孔 + ⌀3.5×深1.2 沉孔与平整环带",
      "pass": true,
      "detail": "4 角沉孔底与 A 同平面（z=1.21），沉孔外 r=2.1 环带全部为 z=0 平面（4/4）"
    },
    {
      "name": "背部元件坑与剩余壁厚",
      "pass": true,
      "detail": "坑底精确 z=1.40，坑前最小连续壁厚 2.60 mm（A 原板仅 1.40 mm）"
    },
    {
      "name": "屏幕右侧背部阶梯保留",
      "pass": true,
      "detail": "阶梯底精确位于 z=1.50（背面下沉 1.70 mm，与 A 一致）"
    },
    {
      "name": "4 个屏幕固定圆坑 ⌀1.8×深1.0",
      "pass": true,
      "detail": "4 个孔位背面下切深度精确 1.00 mm（底面 z=2.20），前侧实体完整"
    },
    {
      "name": "荧光绿顶甲 100% 下层实体承托（免悬空/免支撑）",
      "pass": true,
      "detail": "trim 共 106 个贴合面三角形全部落在连续紫甲实体上，悬空面 0 个"
    },
    {
      "name": "背板/孔位/背坑与当前 A 一致性",
      "pass": true,
      "detail": "2456 个随机三维点比对（z≥0.5，剔除内侧刻字区，微偏移消歧），差异 0 点"
    },
    {
      "name": "底座与 A 原件外部一致",
      "pass": true,
      "detail": "1976 个随机点外部实体分布差异 0，外包络一致=True（仅内侧版本刻字 A→E）"
    },
    {
      "name": "上盖与 A 原件外部一致",
      "pass": true,
      "detail": "1989 个随机点外部实体分布差异 0，外包络一致=True（仅内侧版本刻字 A→E）"
    }
  ],
  "meshes": {
    "all": {
      "triangles": 9600,
      "volumeMm3": 4545.09,
      "bboxMin": [
        0.0,
        0.0,
        -1.6
      ],
      "bboxMax": [
        40.0,
        42.0,
        3.2
      ],
      "watertight": true
    },
    "body": {
      "triangles": 8904,
      "volumeMm3": 4454.9,
      "bboxMin": [
        0.0,
        0.0,
        -1.2
      ],
      "bboxMax": [
        40.0,
        42.0,
        3.2
      ],
      "watertight": true
    },
    "trim": {
      "triangles": 476,
      "volumeMm3": 48.73,
      "bboxMin": [
        3.3,
        5.65,
        -1.6
      ],
      "bboxMax": [
        36.7,
        40.05,
        -1.2
      ],
      "watertight": true
    },
    "signal": {
      "triangles": 24,
      "volumeMm3": 33.55,
      "bboxMin": [
        8.6,
        9.8,
        -1.2
      ],
      "bboxMax": [
        31.4,
        12.35,
        0.0
      ],
      "watertight": true
    },
    "core": {
      "triangles": 220,
      "volumeMm3": 7.91,
      "bboxMin": [
        18.55,
        7.9,
        -1.2
      ],
      "bboxMax": [
        21.45,
        10.8,
        0.0
      ],
      "watertight": true
    }
  },
  "volumeDeltaPct": 0.0,
  "pocketMinWallMm": 2.6,
  "trimSupportedFaces": 106,
  "trimUnsupportedFaces": 0,
  "referenceVolumesMm3": {
    "aShim": 3768.99,
    "aBase": 8746.44,
    "eBase": 8746.22,
    "aCover": 14530.27,
    "eCover": 14529.92
  }
};
