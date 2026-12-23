// 由 concept/verify_tiga.py 自动生成
export const MESH_REPORT = {
  "generatedBy": "tiga_preview/concept/verify_tiga.py",
  "allPass": true,
  "checks": [
    {
      "name": "封闭流形 · body",
      "pass": true,
      "detail": "6,180 三角面，体积 3991.52 mm³，包络 [0.0, 0.0, -1.2]~[40.0, 42.0, 3.2]"
    },
    {
      "name": "封闭流形 · red",
      "pass": true,
      "detail": "260 三角面，体积 23.61 mm³，包络 [6.32, 7.57, -0.6]~[33.68, 13.98, 0.0]"
    },
    {
      "name": "封闭流形 · purple",
      "pass": true,
      "detail": "260 三角面，体积 21.46 mm³，包络 [5.42, 4.87, -0.6]~[34.58, 11.33, 0.0]"
    },
    {
      "name": "封闭流形 · accent",
      "pass": true,
      "detail": "220 三角面，体积 2.07 mm³，包络 [18.95, 10.6, -0.6]~[21.05, 12.7, 0.0]"
    },
    {
      "name": "封闭流形 · all",
      "pass": true,
      "detail": "6,932 三角面，体积 4038.67 mm³，包络 [0.0, 0.0, -1.2]~[40.0, 42.0, 3.2]"
    },
    {
      "name": "核心外廓与水晶六棱台分层突起",
      "pass": true,
      "detail": "局部 min=[0.0, 0.0, -1.2] max=[40.0, 42.0, 3.2]；晶顶 z=-1.20、主托台顶 z=-0.60、侧面斜坡采样 z=-1.147（证实为锥面切面而非直拉伸）；装配包络约 40 × 49.2 × 42 mm"
    },
    {
      "name": "四色分件体积守恒",
      "pass": true,
      "detail": "一体件 4038.665 mm³ vs 四分件和 4038.665 mm³，相对差 0.00000%"
    },
    {
      "name": "四个分件随机三维点零重叠",
      "pass": true,
      "detail": "9000 个浮雕层随机点跨件重叠 0 点"
    },
    {
      "name": "屏幕 25.5×14.1 视窗零遮挡",
      "pass": true,
      "detail": "78 个视窗采样点全部无实体"
    },
    {
      "name": "四角 ⌀2.3 通孔 + ⌀3.5×1.2 沉孔与压环",
      "pass": true,
      "detail": "沉孔底 z=1.21 与 A 一致，沉孔外 r=2.1 压环全为 z=0 平面，禁布区无浮雕"
    },
    {
      "name": "背部元件坑与前侧壁厚不变",
      "pass": true,
      "detail": "坑底 z=1.40，坑前连续壁厚 1.40 mm（与 A 相同）"
    },
    {
      "name": "屏幕右侧背部阶梯保留",
      "pass": true,
      "detail": "阶梯底精确 z=1.50（下沉 1.70 mm，与 A 相同）"
    },
    {
      "name": "4 个屏幕固定盲孔 ⌀1.8×深1.0 保留",
      "pass": true,
      "detail": "背面下切 1.00 mm（底 z=2.20），位置与深度同 A"
    },
    {
      "name": "彩色嵌件全部贴合完整背板且一体融合",
      "pass": true,
      "detail": "182 个嵌件贴合面全部落在完整背板上，一体 STL 中从浮雕顶到背板连续无空洞（异常 0）"
    },
    {
      "name": "A 背板 3.2mm 厚度零削薄、正面零新增孔刻",
      "pass": true,
      "detail": "3154 个背板段随机三维点（z≥0.05，剔除内侧版本刻字）与 A 差异 0 点"
    },
    {
      "name": "顶部水晶不新增颜色分件、下方三色原样保留",
      "pass": true,
      "detail": "蓝点直径实测 2.100 mm；顶部水晶并入 body 银甲，red/purple/accent 严格只有下方两线一点（accent 体积 2.07 mm³）"
    },
    {
      "name": "底座与 A 外部几何一致",
      "pass": true,
      "detail": "1982 个外部随机点差异 0，外包络一致=True（仅内侧版本刻 A→F）"
    },
    {
      "name": "上盖与 A 外部几何一致",
      "pass": true,
      "detail": "1992 个外部随机点差异 0，外包络一致=True（仅内侧版本刻 A→F）"
    }
  ],
  "meshes": {
    "body": {
      "triangles": 6180,
      "volumeMm3": 3991.52,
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
    "red": {
      "triangles": 260,
      "volumeMm3": 23.61,
      "bboxMin": [
        6.32,
        7.57,
        -0.6
      ],
      "bboxMax": [
        33.68,
        13.98,
        0.0
      ],
      "watertight": true
    },
    "purple": {
      "triangles": 260,
      "volumeMm3": 21.46,
      "bboxMin": [
        5.42,
        4.87,
        -0.6
      ],
      "bboxMax": [
        34.58,
        11.33,
        0.0
      ],
      "watertight": true
    },
    "accent": {
      "triangles": 220,
      "volumeMm3": 2.07,
      "bboxMin": [
        18.95,
        10.6,
        -0.6
      ],
      "bboxMax": [
        21.05,
        12.7,
        0.0
      ],
      "watertight": true
    },
    "all": {
      "triangles": 6932,
      "volumeMm3": 4038.67,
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
    }
  },
  "volumeDeltaPct": 0.0,
  "pocketMinWallMm": 1.4,
  "flushSupportedFaces": 182,
  "flushUnsupportedFaces": 0,
  "maxReliefMm": 1.2,
  "plateReliefMm": 0.6,
  "crystalReliefMm": 1.2
};
