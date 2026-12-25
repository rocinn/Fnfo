// 由 eva_preview/concept/verify_eva.py 自动生成，请勿手改
export const MESH_REPORT = {
  "generatedBy": "eva_preview/concept/verify_eva.py",
  "allPass": true,
  "checks": [
    {
      "name": "网格封闭流形 · all",
      "pass": true,
      "detail": "7,548 面，非流形边 0，包络 [0.0, 0.0, -0.4] ~ [40.0, 42.0, 3.2]"
    },
    {
      "name": "网格封闭流形 · body",
      "pass": true,
      "detail": "7,332 面，非流形边 0，包络 [0.0, 0.0, -0.4] ~ [40.0, 42.0, 3.2]"
    },
    {
      "name": "网格封闭流形 · trim",
      "pass": true,
      "detail": "112 面，非流形边 0，包络 [2.1, 8.6, -0.4] ~ [37.9, 34.2, 0.0]"
    },
    {
      "name": "网格封闭流形 · core",
      "pass": true,
      "detail": "56 面，非流形边 0，包络 [2.1, 16.2, -0.4] ~ [37.9, 26.6, 0.0]"
    },
    {
      "name": "网格封闭流形 · signal",
      "pass": true,
      "detail": "16 面，非流形边 0，包络 [8.781, 10.0, -0.4] ~ [31.219, 34.0, 0.0]"
    },
    {
      "name": "整体外廓保持 A 的 40×42（无越界造型）",
      "pass": true,
      "detail": "局部 XYZ min=[0.0, 0.0, -0.4] max=[40.0, 42.0, 3.2]（含 0.4mm 色层世界包络 40 × 48.4 × 42 mm）"
    },
    {
      "name": "四色分件体积守恒（互不重叠/无遗漏）",
      "pass": true,
      "detail": "一体件 4193.190 mm³ vs 四件和 4193.190 mm³，相对差 0.00000%"
    },
    {
      "name": "正面纯平齐平（无独角/肩甲/面甲浮雕）",
      "pass": true,
      "detail": "1624 个前向三角面顶高全部 ∈ {z=-0.40 齐平色面, z=0.00 沟槽底/平环, z=1.21 A沉孔底}，异常面 0 个；所有分件最低点 z=-0.40"
    },
    {
      "name": "屏幕视窗 25.5×14.1 零遮挡贯通",
      "pass": true,
      "detail": "55 个视窗采样点（含紧贴内唇点）全部无实体"
    },
    {
      "name": "四角 ⌀2.3 通孔 + ⌀3.5×深1.2 沉孔与平整环带",
      "pass": true,
      "detail": "4 角沉孔底与 A 同平面（z=1.21），r=2.1~2.35 压环全部为 z=0 平面（4/4）"
    },
    {
      "name": "背部元件坑保留且壁厚零削薄",
      "pass": true,
      "detail": "坑底精确 z=1.40，坑前最小连续壁厚 1.40 mm（与 A 原板 1.40 mm 持平，色层只向外生长）"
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
      "name": "色块数量正确且紫面板单一连通",
      "pass": true,
      "detail": "翠绿 trim 4 块（期望 4）、浅灰 core 2 块（期望 2）、暖橙 signal 2 块（期望 2）、紫面板 body 1 个连通体（期望 1 不断开）"
    },
    {
      "name": "四色嵌件底面承托与 0.4mm 分色沟槽",
      "pass": true,
      "detail": "38 个嵌件底面三角片下方 100% 有背板实体承托（悬空 0 个），6 处代表性沟槽底精确位于 z=0"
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
      "triangles": 7548,
      "volumeMm3": 4193.19,
      "bboxMin": [
        0.0,
        0.0,
        -0.4
      ],
      "bboxMax": [
        40.0,
        42.0,
        3.2
      ],
      "watertight": true,
      "components": 1
    },
    "body": {
      "triangles": 7332,
      "volumeMm3": 4120.48,
      "bboxMin": [
        0.0,
        0.0,
        -0.4
      ],
      "bboxMax": [
        40.0,
        42.0,
        3.2
      ],
      "watertight": true,
      "components": 1
    },
    "trim": {
      "triangles": 112,
      "volumeMm3": 32.17,
      "bboxMin": [
        2.1,
        8.6,
        -0.4
      ],
      "bboxMax": [
        37.9,
        34.2,
        0.0
      ],
      "watertight": true,
      "components": 4
    },
    "core": {
      "triangles": 56,
      "volumeMm3": 31.1,
      "bboxMin": [
        2.1,
        16.2,
        -0.4
      ],
      "bboxMax": [
        37.9,
        26.6,
        0.0
      ],
      "watertight": true,
      "components": 2
    },
    "signal": {
      "triangles": 16,
      "volumeMm3": 9.44,
      "bboxMin": [
        8.781,
        10.0,
        -0.4
      ],
      "bboxMax": [
        31.219,
        34.0,
        0.0
      ],
      "watertight": true,
      "components": 2
    }
  },
  "volumeDeltaPct": 0.0,
  "pocketMinWallMm": 1.4,
  "trimSupportedFaces": 38,
  "trimUnsupportedFaces": 0,
  "colorCounts": {
    "trim": 4,
    "core": 2,
    "signal": 2,
    "body": 1
  },
  "referenceVolumesMm3": {
    "aShim": 3768.99,
    "aBase": 8746.44,
    "eBase": 8746.22,
    "aCover": 14438.62,
    "eCover": 14438.27
  }
};
