import { useCallback, useEffect, useRef, useState } from 'react'
import { setUiType, useUiType, type UiType } from '@/lib/screenLayout'
import { Loader2, RotateCcw, RotateCw } from 'lucide-react'
import { CASE_DATA } from '@/lib/caseData'
import type { CaseVariantKey } from '@/lib/caseVariantsData'
import { loadBoardBaseOverride, type BoardKey } from '@/lib/boardOptions'

/** 配色方案（复刻 case/color-preview）：盖子 / 垫板·前面板 / 底面板 + 屏幕点缀色 */
type RawScheme = {
  name: string
  tag: string
  cover: readonly [string, string]
  face: readonly [string, string]
  base: readonly [string, string]
  accent: string
  trim: string
  signal?: string
  core?: string
  red?: string
  purple?: string
  dot?: string
}

interface SchemeColorSet {
  cover: string
  face: string
  base: string
  accent: string
  trim: string
  signal: string
  core: string
  red: string
  purple: string
  dot: string
}

type OverlayField = 'trim' | 'signal' | 'core' | 'red' | 'purple' | 'dot'
const OVERLAY_FIELDS: OverlayField[] = ['trim', 'signal', 'core', 'red', 'purple', 'dot']

const SCHEMES: RawScheme[] = [
  { name: '熊猫白', tag: '白壳 + 黑面板，经典熊猫配色，屏幕视觉最聚焦',
    cover: ['云朵白', '#ECE9E2'], face: ['哑光黑', '#26262A'], base: ['云朵白', '#ECE9E2'], accent: '#4F8CFF', trim: '#ECE9E2' },
  { name: '暗夜黑', tag: '全黑一体，沉稳低调，和桌面设备放一起最不显眼',
    cover: ['石墨黑', '#2B2B30'], face: ['纯黑', '#1B1B1F'], base: ['炭灰', '#3A3A41'], accent: '#37C8EC', trim: '#37C8EC' },
  { name: '复古主机', tag: '米黄壳 + 橙面板，致敬 80 年代家用电脑的桌搭复古味',
    cover: ['米黄', '#D8C9A8'], face: ['暖橙', '#E86A28'], base: ['深咖', '#57493B'], accent: '#FFB03A', trim: '#FFB03A' },
  { name: '石墨橙', tag: '灰色主体 + 橙色底座点缀，工业实用风',
    cover: ['石墨灰', '#494D54'], face: ['浅云灰', '#C9CCD1'], base: ['活力橙', '#F26B21'], accent: '#FF7A2F', trim: '#FF7A2F' },
  { name: '薄荷白', tag: '白 + 薄荷绿，清爽的桌面小清新',
    cover: ['珍珠白', '#F1F2EF'], face: ['薄荷绿', '#6FC7A4'], base: ['墨绿', '#27423C'], accent: '#4AD8A4', trim: '#4AD8A4' },
  { name: '雾蓝白', tag: '蓝白同色系渐层，冷静科技感',
    cover: ['雾蓝', '#5F7E9E'], face: ['珍珠白', '#EFEFEA'], base: ['藏蓝', '#2E3F52'], accent: '#6FA8FF', trim: '#6FA8FF' },
  { name: '小电视蓝', tag: '经典蓝青面板 + 白色饰圈顶面，D1/D2 小电视推荐配色',
    cover: ['云朵白', '#ECE9E2'], face: ['小电视蓝', '#23ADE5'], base: ['云朵白', '#ECE9E2'], accent: '#23ADE5', trim: '#F7FBFF' },
  { name: '小电视粉', tag: '品牌粉面板 + 白色饰圈顶面，D1/D2 小电视推荐配色',
    cover: ['柔白', '#F1EFEA'], face: ['小电视粉', '#FB7299'], base: ['柔白', '#F1EFEA'], accent: '#FB7299', trim: '#FFF8FA' },
  { name: '紫绿灰橙', tag: 'E 推荐纯配色：黑壳包边 + 紫罗兰主面 + 翠绿四块与浅灰侧条 + 对角暖橙（A 纯平平板）',
    cover: ['炭黑', '#222226'], face: ['紫罗兰', '#9659E3'], base: ['炭黑', '#222226'], accent: '#18C96B', trim: '#18C96B', core: '#D2D5D8', signal: '#F59216' },
  { name: '紫绿白壳', tag: '直接沿用 A 云朵白底座/上盖，只换一块紫绿四色平板前面板',
    cover: ['云朵白', '#ECE9E2'], face: ['紫罗兰', '#9659E3'], base: ['云朵白', '#ECE9E2'], accent: '#18C96B', trim: '#18C96B', core: '#D2D5D8', signal: '#F59216' },
  { name: '暗夜紫翠', tag: '低明度深紫罗兰配亮翠绿、冷灰侧条与暖橙；几何保持纯平只靠配色',
    cover: ['暗夜黑', '#1A1722'], face: ['深紫罗兰', '#7B42C8'], base: ['暗夜黑', '#1A1722'], accent: '#22E07A', trim: '#22E07A', core: '#B8BEC8', signal: '#FFA020' },
  { name: '光之色带', tag: '光之色带 F 推荐：钛银灰壳 + 亮银留白面板，红紫折线与蓝点收在屏幕下方',
    cover: ['钛银灰', '#738196'], face: ['光之银', '#DCE3EC'], base: ['钛银灰', '#738196'], accent: '#25BFF2', trim: '#DCE3EC', red: '#C92330', purple: '#563A96', dot: '#25BFF2' },
  { name: '色带白壳', tag: '直接沿用 A 云朵白底座/上盖，只换一块四色光之色带前面板',
    cover: ['云朵白', '#ECE9E2'], face: ['光之银', '#DCE3EC'], base: ['云朵白', '#ECE9E2'], accent: '#25BFF2', trim: '#ECE9E2', red: '#C92330', purple: '#563A96', dot: '#25BFF2' },
]
const CUSTOM_INDEX = SCHEMES.length
const TV_D1_SCHEME = SCHEMES.findIndex((s) => s.name === '小电视蓝')
const TV_D2_SCHEME = SCHEMES.findIndex((s) => s.name === '小电视粉')
const EVA_SCHEME = SCHEMES.findIndex((s) => s.name === '紫绿灰橙')
const F_SCHEME = SCHEMES.findIndex((s) => s.name === '光之色带')
const THEME_SCHEME: Partial<Record<CaseVariantKey, number>> = { D1: TV_D1_SCHEME, D2: TV_D2_SCHEME, E: EVA_SCHEME, F: F_SCHEME }
/** 主题外壳对应的专属界面（D1→界面 6 d1，D2→界面 7 d2，E→界面 5 eva，F→界面 8 tiga）；离开自动切换且用户未手改时恢复原布局 */
const THEME_UI: Partial<Record<CaseVariantKey, UiType>> = { D1: 'd1', D2: 'd2', E: 'eva', F: 'tiga' }
const OVERLAY_DEFAULTS = { signal: '#F28A1E', core: '#D9362B', red: '#C92330', purple: '#563A96', dot: '#25BFF2' }

function resolveSchemeColors(s: RawScheme): SchemeColorSet {
  return {
    cover: s.cover[1], face: s.face[1], base: s.base[1], accent: s.accent, trim: s.trim,
    signal: s.signal ?? OVERLAY_DEFAULTS.signal, core: s.core ?? OVERLAY_DEFAULTS.core,
    red: s.red ?? OVERLAY_DEFAULTS.red, purple: s.purple ?? OVERLAY_DEFAULTS.purple, dot: s.dot ?? OVERLAY_DEFAULTS.dot,
  }
}
const PART_LABELS = ['盖子', '垫板·前面板', '底面板'] as const

/** 分解视图偏移（设备系：Z 向上，+Y 正面） */
const EXPLODE_OFFSETS = { cover: [0, 0, 34] as const, shim: [0, 26, 0] as const, base: [0, 0, 0] as const }
const PART_KEYS = ['cover', 'shim', 'base'] as const
type PartKey = (typeof PART_KEYS)[number]

/** base64(int16, 0.01mm) → Float32Array 顶点坐标 */
function decodeGeom(b64: string): Float32Array {
  const bin = atob(b64)
  const buf = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i)
  const q = new Int16Array(buf.buffer)
  const out = new Float32Array(q.length)
  for (let i = 0; i < q.length; i++) out[i] = q[i] / 100
  return out
}

type TftSimModule = typeof import('@/lib/tftSim')
let tftSimMod: TftSimModule | null = null

async function loadTftSim(): Promise<TftSimModule> {
  if (!tftSimMod) {
    const m = await import('@/lib/tftSim')
    m.preloadTftFonts()
    tftSimMod = m
  }
  return tftSimMod
}

/** 3D 屏幕贴图：与真机同一份像素渲染（160×80 像素缓冲最近邻放大，accent 仅联动 dash 点缀色；布局随 Hero 平铺卡片选中项变化） */
const CASE_DEMO_SCREEN = {
  ip: '192.168.1.6',
  name: 'fnos',
  uiType: 'dash',
  cpu: 23,
  mem: 41,
  cputemp: 45,
  uptime: 830379,
  rx: Math.round(3.2 * 1024 * 1024),
  tx: 480 * 1024,
  ts: 52560, // (ts + 8h) % 24h = 22:36
  online: true,
}

function drawScreen(c: CanvasRenderingContext2D, accent: string, uiType: import('@/lib/screenLayout').UiType) {
  if (!tftSimMod) {
    c.fillStyle = '#000000'
    c.fillRect(0, 0, c.canvas.width, c.canvas.height)
    return
  }
  tftSimMod.drawTftFrameToCanvas(c.canvas as HTMLCanvasElement, { ...CASE_DEMO_SCREEN, uiType }, accent)
}

type Status = 'idle' | 'loading' | 'ready' | 'fallback'

/** 无阴影 Lambert 下水平坑底与台面同色，按当前底板颜色亮度切换深/浅棱线保证坑轮廓始终清晰 */
function syncBaseOutlineColor(t: { mats: ThreeBundle['mats']; baseOutline: ThreeBundle['baseOutline'] }) {
  const c = t.mats.base.color
  const lum = 0.299 * c.r + 0.587 * c.g + 0.114 * c.b
  ;(t.baseOutline.material as import('three').LineBasicMaterial).color.set(lum > 0.2 ? 0x111827 : 0xf8fafc)
}

type ThreeBundle = {
  THREE: typeof import('three')
  renderer: import('three').WebGLRenderer
  scene: import('three').Scene
  camera: import('three').PerspectiveCamera
  controls: import('three/examples/jsm/controls/OrbitControls.js').OrbitControls
  groups: Record<PartKey, import('three').Group>
  meshes: Record<PartKey, import('three').Mesh>
  baseOutline: import('three').LineSegments
  mats: Record<PartKey, import('three').MeshLambertMaterial>
  overlayMeshes: Record<OverlayField, import('three').Mesh>
  overlayMats: Record<OverlayField, import('three').MeshLambertMaterial>
  scrCtx: CanvasRenderingContext2D
  scrTex: import('three').CanvasTexture
  glow: import('three').PointLight
  zAxis: import('three').Vector3
  disposables: { dispose: () => void }[]
}

/**
 * 轻量 3D 外壳查看器（交互照搬 case/color-preview 的 OrbitControls 手感）：
 * - 进入视口附近才动态加载 three（独立分包）
 * - 无阴影 / 无后处理 / Lambert 材质，DPR 上限 1.5
 * - 渲染循环只在 拖拽交互 / 自动旋转 / 分解动画 / 阻尼未停 时运行，离屏或切页即停
 * - variant 由外部（款式选择器）控制；切换时按需动态加载变体几何分包并替换网格
 */
export default function CaseViewer({ board = 'super_mini', variant, variantName }: { board?: BoardKey; variant: CaseVariantKey; variantName: string }) {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [status, setStatus] = useState<Status>('idle')
  const [scheme, setScheme] = useState(2)
  const [custom, setCustom] = useState({ cover: '#ECE9E2', face: '#26262A', base: '#ECE9E2', accent: '#4F8CFF', trim: '#F7FBFF', signal: '#F28A1E', core: '#D9362B', red: '#C92330', purple: '#563A96', dot: '#25BFF2' })
  const [explode, setExplode] = useState(false)
  const uiType = useUiType()
  const uiTypeRef = useRef(uiType)
  uiTypeRef.current = uiType
  const [autoRotate, setAutoRotate] = useState(false)

  const threeRef = useRef<ThreeBundle | null>(null)
  const apiRef = useRef<{
    wake: (ms?: number) => void
    setView?: (pos: [number, number, number], target: [number, number, number]) => void
  } | null>(null)
  const pendingViewRef = useRef<{ pos: [number, number, number]; target: [number, number, number] } | null>(null)
  const zoomDistRef = useRef<number | null>(null)
  const schemeRef = useRef(0)
  const customRef = useRef(custom)
  const customDirtyRef = useRef(false)
  const explodeRef = useRef(false)
  const autoRotateRef = useRef(autoRotate)
  const interactingRef = useRef(false)
  const inViewRef = useRef(false)
  const rafRef = useRef(0)
  const idleUntilRef = useRef(0)
  const variantRef = useRef<CaseVariantKey>(variant)
  const boardRef = useRef<BoardKey>(board)
  const appliedComboRef = useRef<string | null>(null)
  const swapTokenRef = useRef(0)
  const prevVariantRef = useRef<CaseVariantKey>(variant)
  const prevBoardRef = useRef<BoardKey>(board)
  const nonTvSchemeRef = useRef(2)
  const savedUserUiRef = useRef<UiType>('bars')
  const autoThemeUiRef = useRef<UiType | null>(null)

  schemeRef.current = scheme
  customRef.current = custom
  explodeRef.current = explode
  autoRotateRef.current = autoRotate
  variantRef.current = variant
  boardRef.current = board

  /** 切换外观款式或适配主板：加载变体分包并按主板替换底板网格（材质/配色/屏幕保持不变） */
  const applyVariantGeometry = useCallback(async (key: CaseVariantKey, b: BoardKey) => {
    const combo = `${b}:${key}`
    if (appliedComboRef.current === combo) return
    const token = ++swapTokenRef.current
    appliedComboRef.current = combo
    try {
      const mod = await import('@/lib/caseVariantsData')
      const [variantMod, overrideBase] = await Promise.all([mod.loadCaseVariant(key), loadBoardBaseOverride(b)])
      const t = threeRef.current
      if (!t || token !== swapTokenRef.current) return
      const data = variantMod.DATA
      for (const k of PART_KEYS) {
        const b64 = k === 'base' && overrideBase ? overrideBase : data[k]
        const geo = new t.THREE.BufferGeometry()
        geo.setAttribute('position', new t.THREE.BufferAttribute(decodeGeom(b64), 3))
        geo.computeVertexNormals()
        t.meshes[k].geometry.dispose()
        t.meshes[k].geometry = geo
        t.disposables.push(geo)
        if (k === 'base' && t.baseOutline) {
          t.baseOutline.geometry.dispose()
          t.baseOutline.geometry = new t.THREE.EdgesGeometry(geo, 30)
          t.baseOutline.visible = b === 'pro_mini'
          syncBaseOutlineColor(t)
        }
      }
      for (const field of OVERLAY_FIELDS) {
        const mesh = t.overlayMeshes[field]
        const b64 = data[field]
        if (b64) {
          const geo = new t.THREE.BufferGeometry()
          geo.setAttribute('position', new t.THREE.BufferAttribute(decodeGeom(b64), 3))
          geo.computeVertexNormals()
          mesh.geometry.dispose()
          mesh.geometry = geo
          mesh.visible = true
          t.disposables.push(geo)
        } else {
          mesh.visible = false
        }
      }
      apiRef.current?.wake(400)
    } catch {
      if (token === swapTokenRef.current) appliedComboRef.current = null
    }
  }, [])

  // 款式/主板由外部选择器控制：查看器就绪后跟随；未就绪时由 init 结尾补应用（内部按组合去重）
  useEffect(() => {
    if (status !== 'ready') return
    void applyVariantGeometry(variant, board)
  }, [variant, board, status, applyVariantGeometry])

  /** 应用预设相机位置（3D 未就绪时挂起，就绪后补应用） */
  const applyCameraPreset = useCallback((pos: [number, number, number], target: [number, number, number]) => {
    if (threeRef.current && apiRef.current?.setView) {
      apiRef.current.setView(pos, target)
    } else {
      pendingViewRef.current = { pos, target }
    }
  }, [])

  // 主板切换给出可见反馈：Pro Mini 仅改内部板坑长，暂停旋转并展开原版沿轴分解露出底板；切回 Super Mini 恢复默认
  useEffect(() => {
    if (prevBoardRef.current === board) return
    prevBoardRef.current = board
    setExplode(board === 'pro_mini')
    setAutoRotate(board !== 'pro_mini')
    if (board === 'pro_mini') applyCameraPreset([104, 150, 114], [-2, 10, 11])
    else applyCameraPreset([-40, 138, 46], [0, 0, 2])
  }, [board, applyCameraPreset])

  // 到达可视区附近 → 一次性初始化（仅挂载时绑定一次）
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    let cancelled = false
    let ro: ResizeObserver | null = null
    let removeStart: (() => void) | null = null
    let removeEnd: (() => void) | null = null
    let removeChange: (() => void) | null = null
    let removeWheel: (() => void) | null = null
    const RM = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    function ensureLoop() {
      if (!rafRef.current && !document.hidden && inViewRef.current) {
        rafRef.current = requestAnimationFrame(frame)
      }
    }
    /** 交互后保持循环 ms 毫秒（阻尼衰减、分解动画） */
    function wake(ms = 900) {
      idleUntilRef.current = Math.max(idleUntilRef.current, performance.now() + ms)
      ensureLoop()
    }
    apiRef.current = {
      wake,
      setView(pos, target) {
        const t = threeRef.current
        if (!t) {
          pendingViewRef.current = { pos, target }
          return
        }
        zoomDistRef.current = null
        t.controls.target.set(...target)
        t.camera.position.set(...pos)
        t.controls.update()
        wake(1400)
      },
    }

    function frame() {
      // 执行期间保持 rafRef 非零：controls.update() 会同步派发 change，防止重复排入多条 RAF 链
      rafRef.current = -1
      if (!inViewRef.current || document.hidden) {
        rafRef.current = 0
        return
      }
      const t = threeRef.current
      if (!t) {
        rafRef.current = 0
        return
      }

      let active = false
      for (const k of PART_KEYS) {
        const g = t.groups[k]
        const tgt = explodeRef.current ? g.userData.explodePos : g.userData.homePos
        g.position.lerp(tgt, RM ? 1 : 0.09)
        if (g.position.distanceToSquared(tgt) > 0.02) active = true
      }

      // Ctrl+滚轮平滑缩放：逐帧 lerp 逼近目标距离，消除离散滚轮档位的阶段跳感
      const zoomTarget = zoomDistRef.current
      if (zoomTarget !== null) {
        const alpha = RM ? 1 : 0.2
        const offset = t.camera.position.clone().sub(t.controls.target)
        const cur = offset.length()
        const next = cur + (zoomTarget - cur) * alpha
        if (alpha === 1 || Math.abs(zoomTarget - next) < 0.02) {
          offset.setLength(zoomTarget)
          t.camera.position.copy(t.controls.target).add(offset)
          zoomDistRef.current = null
        } else {
          offset.setLength(next)
          t.camera.position.copy(t.controls.target).add(offset)
          active = true
        }
      }

      const controlsMoving = t.controls.update()
      t.renderer.render(t.scene, t.camera)

      if (
        interactingRef.current ||
        autoRotateRef.current ||
        controlsMoving ||
        active ||
        performance.now() < idleUntilRef.current
      ) {
        rafRef.current = requestAnimationFrame(frame)
      } else {
        rafRef.current = 0
      }
    }

    async function init() {
      try {
        const THREE = await import('three')
        const { OrbitControls } = await import('three/examples/jsm/controls/OrbitControls.js')
        if (cancelled || !canvasRef.current || !hostRef.current) return

        const canvas = canvasRef.current
        const renderer = new THREE.WebGLRenderer({
          canvas,
          antialias: true,
          alpha: true,
          powerPreference: 'low-power',
        })
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5))
        renderer.setClearColor(0x000000, 0)

        const scene = new THREE.Scene()
        const camera = new THREE.PerspectiveCamera(32, 4 / 3, 1, 800)
        camera.up.set(0, 0, 1) // 设备坐标 Z 轴向上
        camera.position.set(-40, 138, 46) // 默认稍小、正面朝左下角视角

        // 交互照搬原页：OrbitControls（拖拽方向、阻尼、自动旋转速率一致）
        const controls = new OrbitControls(camera, canvas)
        controls.target.set(0, 0, 2)
        controls.enableDamping = true
        controls.dampingFactor = 0.08
        controls.minDistance = 45
        controls.maxDistance = 240
        controls.autoRotate = autoRotateRef.current
        controls.autoRotateSpeed = 1.6
        controls.update()

        scene.add(new THREE.HemisphereLight(0xffffff, 0x9aa0a6, 1.15))
        const dir = new THREE.DirectionalLight(0xffffff, 0.55)
        dir.position.set(45, 70, 95)
        scene.add(dir)

        const groups = {} as Record<PartKey, import('three').Group>
        const meshes = {} as Record<PartKey, import('three').Mesh>
        const mats = {} as Record<PartKey, import('three').MeshLambertMaterial>
        const disposables: { dispose: () => void }[] = []

        for (const part of PART_KEYS) {
          const geo = new THREE.BufferGeometry()
          geo.setAttribute('position', new THREE.BufferAttribute(decodeGeom(CASE_DATA[part]), 3))
          geo.computeVertexNormals()
          const mat = new THREE.MeshLambertMaterial({ color: 0xece9e2 })
          const mesh = new THREE.Mesh(geo, mat)
          const g = new THREE.Group()
          g.add(mesh)
          g.userData.homePos = new THREE.Vector3(0, 0, 0)
          g.userData.explodePos = new THREE.Vector3(...EXPLODE_OFFSETS[part])
          groups[part] = g
          meshes[part] = mesh
          mats[part] = mat
          disposables.push(geo, mat)
          scene.add(g)
        }

        // Pro Mini 模式下给底板叠加细棱线描边：无阴影 Lambert 下深色底板坑壁对比弱，棱线让 24mm 坑口清晰可读
        const baseOutlineMat = new THREE.LineBasicMaterial({ color: 0x111827, transparent: true, opacity: 0.6 })
        const baseOutline = new THREE.LineSegments(new THREE.EdgesGeometry(meshes.base.geometry, 30), baseOutlineMat)
        baseOutline.visible = boardRef.current === 'pro_mini'
        syncBaseOutlineColor({ mats, baseOutline })
        meshes.base.add(baseOutline)
        disposables.push(baseOutlineMat)

        // 顶面/嵌件分色预览辅助层（不是独立打印件；按当前款式数据中的字段显示，其余隐藏）
        const overlayMeshes = {} as Record<OverlayField, import('three').Mesh>
        const overlayMats = {} as Record<OverlayField, import('three').MeshLambertMaterial>
        for (const field of OVERLAY_FIELDS) {
          const geo = new THREE.BufferGeometry()
          const mat = new THREE.MeshLambertMaterial({ color: 0xffffff, polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: -4 })
          const mesh = new THREE.Mesh(geo, mat)
          mesh.visible = false
          groups.shim.add(mesh)
          overlayMeshes[field] = mesh
          overlayMats[field] = mat
          disposables.push(geo, mat)
        }

        // 模拟屏幕：垫板窗口后的 TFT 画面贴图 + 深色背板 + 屏幕辉光
        // （位置与尺寸复刻 case/color-preview：设备系窗口 X 8.2..31.8, Z 15.7..28.3, Y≈45.3）
        await loadTftSim()
        if (cancelled) return
        const scrCanvas = document.createElement('canvas')
        scrCanvas.width = 480
        scrCanvas.height = 256
        const scrCtx = scrCanvas.getContext('2d')
        if (scrCtx) drawScreen(scrCtx, customRef.current.accent, uiTypeRef.current)
        const scrTex = new THREE.CanvasTexture(scrCanvas)
        scrTex.colorSpace = THREE.SRGBColorSpace
        scrTex.anisotropy = 4

        const screenGeo = new THREE.PlaneGeometry(23.6, 12.6)
        const screen = new THREE.Mesh(
          screenGeo,
          new THREE.MeshBasicMaterial({ map: scrTex, toneMapped: false })
        )
        screen.rotateX(-Math.PI / 2)
        screen.rotateZ(Math.PI)
        screen.position.set(0, 22.4, 1)
        groups.shim.add(screen)

        const backingGeo = new THREE.PlaneGeometry(28, 17)
        const backing = new THREE.Mesh(
          backingGeo,
          new THREE.MeshBasicMaterial({ color: 0x05070d, toneMapped: false })
        )
        backing.rotateX(-Math.PI / 2)
        backing.position.set(0, 22.0, 1)
        groups.shim.add(backing)

        const glow = new THREE.PointLight(0x4f8cff, 0.45, 42, 2)
        glow.position.set(0, 23.5, 1)
        groups.shim.add(glow)

        disposables.push(
          screenGeo,
          screen.material as import('three').Material,
          backingGeo,
          backing.material as import('three').Material,
          scrTex,
          controls
        )

        threeRef.current = {
          THREE,
          renderer, scene, camera, controls, groups, meshes, baseOutline, mats, overlayMeshes, overlayMats,
          scrCtx: scrCtx as CanvasRenderingContext2D,
          scrTex, glow,
          zAxis: new THREE.Vector3(0, 0, 1),
          disposables,
        }

        // 拖拽期间由 interactingRef 保持循环，change 兜底唤醒；松手后靠 controls.update() 跑完阻尼
        const onStart = () => {
          zoomDistRef.current = null
          interactingRef.current = true
          if (autoRotateRef.current) setAutoRotate(false)
          wake(1600)
        }
        const onEnd = () => {
          interactingRef.current = false
          wake(1600)
        }
        const onChange = () => ensureLoop()
        controls.addEventListener('start', onStart)
        controls.addEventListener('end', onEnd)
        controls.addEventListener('change', onChange)
        removeStart = () => controls.removeEventListener('start', onStart)
        removeEnd = () => controls.removeEventListener('end', onEnd)
        removeChange = () => controls.removeEventListener('change', onChange)

        // 仅 Ctrl+滚轮缩放模型：接管滚轮只累加目标距离（平滑插值），普通滚轮照常滚页面
        const hostEl = hostRef.current
        const onWheelCapture = (e: WheelEvent) => {
          if (!e.ctrlKey) {
            e.stopPropagation()
            return
          }
          e.preventDefault()
          e.stopPropagation()
          const t = threeRef.current
          if (!t) return
          const base = zoomDistRef.current ?? t.camera.position.distanceTo(t.controls.target)
          const factor = Math.exp(Math.max(-0.6, Math.min(0.6, e.deltaY * 0.0014)))
          const next = Math.min(t.controls.maxDistance, Math.max(t.controls.minDistance, base * factor))
          zoomDistRef.current = next
          wake(350)
        }
        hostEl?.addEventListener('wheel', onWheelCapture, { capture: true })
        removeWheel = () => hostEl?.removeEventListener('wheel', onWheelCapture, { capture: true })

        const resize = () => {
          const el = hostRef.current
          if (!el) return
          const { width, height } = el.getBoundingClientRect()
          if (width === 0 || height === 0) return
          renderer.setSize(width, height, false)
          camera.aspect = width / height
          camera.updateProjectionMatrix()
          ensureLoop()
        }
        resize()
        ro = new ResizeObserver(resize)
        ro.observe(hostRef.current)

        setStatus('ready')
        idleUntilRef.current = performance.now()
        ensureLoop()
        // 初始配色：把当前配色方案落到材质上（材质初始为统一米白，否则首屏与方案按钮态不一致）
        applyScheme(schemeRef.current)
        // 查看器就绪：若外部已选了非默认款式或待应用视角，立即执行
        if (pendingViewRef.current) {
          const pv = pendingViewRef.current
          pendingViewRef.current = null
          apiRef.current?.setView?.(pv.pos, pv.target)
        }
        void applyVariantGeometry(variantRef.current, boardRef.current)
      } catch {
        if (!cancelled) setStatus('fallback')
      }
    }

    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) {
            inViewRef.current = true
            ensureLoop()
            if (!initStarted.current) {
              initStarted.current = true
              setStatus('loading')
              void init()
            }
          } else {
            inViewRef.current = false
            if (rafRef.current) {
              cancelAnimationFrame(rafRef.current)
              rafRef.current = 0
            }
          }
        }
      },
      { rootMargin: '320px' }
    )
    io.observe(host)

    const onVis = () => {
      if (document.hidden) {
        if (rafRef.current) {
          cancelAnimationFrame(rafRef.current)
          rafRef.current = 0
        }
      } else {
        ensureLoop()
      }
    }
    document.addEventListener('visibilitychange', onVis)
    const initStarted = { current: false }

    return () => {
      cancelled = true
      apiRef.current = null
      io.disconnect()
      ro?.disconnect()
      removeStart?.()
      removeEnd?.()
      removeChange?.()
      removeWheel?.()
      document.removeEventListener('visibilitychange', onVis)
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = 0
      }
      const t = threeRef.current
      if (t) {
        t.baseOutline.geometry.dispose()
        for (const d of t.disposables) d.dispose()
        threeRef.current = null
      }
    }
  }, [])

  // 自动旋转开关 → 同步到 OrbitControls 并唤醒渲染循环
  useEffect(() => {
    const t = threeRef.current
    if (t) t.controls.autoRotate = autoRotate
    apiRef.current?.wake(500)
  }, [autoRotate])

  // 分解视图切换需要持续动画帧（lerp 过渡）
  useEffect(() => {
    apiRef.current?.wake(1500)
  }, [explode])

  /** Hero 布局选中联动：重绘 3D 屏贴图（与首屏平铺选中项同步） */
  useEffect(() => {
    uiTypeRef.current = uiType
    const t = threeRef.current
    if (!t) return
    drawScreen(t.scrCtx, customRef.current.accent, uiType)
    t.scrTex.needsUpdate = true
    apiRef.current?.wake(400)
  }, [uiType])

  /** 应用配色方案（0-5 预设 / 6 自定义）：换色 + 重绘屏幕 + 辉光，全部即时生效 */
  const applyScheme = (idx: number) => {
    const t = threeRef.current
    setScheme(idx)
    if (!t) return

    let colors: SchemeColorSet
    if (idx === CUSTOM_INDEX) {
      if (!customDirtyRef.current && schemeRef.current !== CUSTOM_INDEX && SCHEMES[schemeRef.current]) {
        customRef.current = resolveSchemeColors(SCHEMES[schemeRef.current])
        setCustom(customRef.current)
      }
      colors = customRef.current
    } else {
      colors = resolveSchemeColors(SCHEMES[idx])
    }

    t.mats.cover.color.set(colors.cover)
    t.mats.shim.color.set(colors.face)
    t.mats.base.color.set(colors.base)
    if (t.baseOutline) syncBaseOutlineColor(t)
    for (const field of OVERLAY_FIELDS) t.overlayMats[field].color.set(colors[field])
    drawScreen(t.scrCtx, colors.accent, uiTypeRef.current)
    t.scrTex.needsUpdate = true
    t.glow.color.set(colors.accent)
    apiRef.current?.wake(400)
  }

  // 选中带主题配色的款式（D1/D2/E/F）时自动落到推荐配色；回到非主题款时恢复之前的配色
  useEffect(() => {
    const prev = prevVariantRef.current
    prevVariantRef.current = variant
    const prevThemed = THEME_SCHEME[prev] !== undefined
    const nextScheme = THEME_SCHEME[variant]
    if (!prevThemed && nextScheme !== undefined) nonTvSchemeRef.current = schemeRef.current
    if (nextScheme !== undefined) applyScheme(nextScheme)
    else if (prevThemed) applyScheme(nonTvSchemeRef.current)
  }, [variant])

  // 主题外壳联动专属界面（D1→d1 界面 6，D2→d2 界面 7，E→eva 界面 5，F→tiga 界面 8）：
  // 只恢复“由主题外壳自动切换且用户期间未手改”的布局；进入前已是目标布局时不标记为自动，
  // 离开外壳保持用户选择。D1↔D2↔E↔F 之间直接切换时保留最初保存的用户非自动布局。
  useEffect(() => {
    if (autoThemeUiRef.current !== null && uiType !== autoThemeUiRef.current) {
      autoThemeUiRef.current = null
    }
  }, [uiType])

  useEffect(() => {
    const target = THEME_UI[variant]
    if (target !== undefined) {
      if (uiTypeRef.current === target) return
      if (autoThemeUiRef.current === null) savedUserUiRef.current = uiTypeRef.current
      autoThemeUiRef.current = target
      setUiType(target)
      return
    }
    if (autoThemeUiRef.current !== null && uiTypeRef.current === autoThemeUiRef.current) {
      setUiType(savedUserUiRef.current)
    }
    autoThemeUiRef.current = null
  }, [variant])

  const onCustomPart = (part: 'cover' | 'face' | 'base' | 'accent' | OverlayField, value: string) => {
    customDirtyRef.current = true
    const next = { ...customRef.current, [part]: value }
    customRef.current = next
    setCustom(next)
    if (schemeRef.current === CUSTOM_INDEX) {
      const t = threeRef.current
      if (t) {
        if (part === 'cover') t.mats.cover.color.set(value)
        else if (part === 'face') t.mats.shim.color.set(value)
        else if (part === 'base') {
          t.mats.base.color.set(value)
          if (t.baseOutline) syncBaseOutlineColor(t)
        }
        else if (part === 'accent') {
          drawScreen(t.scrCtx, value, uiTypeRef.current)
          t.scrTex.needsUpdate = true
          t.glow.color.set(value)
        } else t.overlayMats[part].color.set(value)
        apiRef.current?.wake(400)
      }
    }
  }

  const toggleExplode = () => {
    const next = !explode
    setExplode(next)
    if (next) applyCameraPreset(board === 'pro_mini' ? [-96, 140, 108] : [-44, 156, 94], [-2, 10, 16])
    else applyCameraPreset([-40, 138, 46], [0, 0, 2])
  }
  const toggleRotate = () => setAutoRotate((v) => !v)

  const rotateBy = (angle: number) => {
    const t = threeRef.current
    if (!t) return
    const off = t.camera.position.clone().sub(t.controls.target).applyAxisAngle(t.zAxis, angle)
    t.camera.position.copy(t.controls.target).add(off)
    apiRef.current?.wake(900)
  }

  const activeScheme = scheme === CUSTOM_INDEX ? null : SCHEMES[scheme]
  const tag = scheme === CUSTOM_INDEX
    ? '自定义 — 自由搭配三件颜色与屏幕点缀色'
    : `${activeScheme!.name} — ${activeScheme!.tag}`

  const toggleCls = (on: boolean) =>
    `h-7 cursor-pointer rounded-md border px-2.5 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
      on ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card hover:bg-secondary'
    }`

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-gradient-to-b from-[#f7f8fa] to-[#eceef1] shadow-fluent-card">
      <div className="flex flex-wrap items-center gap-2 border-b border-border bg-card/70 px-4 py-2.5">
        <span className="text-sm font-medium">外壳三件套 · 360° 配色预览</span>
        <span className="rounded-md border border-border bg-secondary px-2 py-0.5 text-xs text-secondary-foreground">
          {variantName}
        </span>
        {board === 'pro_mini' && (
          <span className="rounded-md bg-primary px-2 py-0.5 text-xs font-medium text-primary-foreground">
            Pro Mini 24mm 底板
          </span>
        )}
        <span className="ml-auto flex flex-wrap items-center gap-1.5" role="group" aria-label="配色方案">
          {SCHEMES.map((s, i) => (
            <button
              key={s.name}
              type="button"
              aria-pressed={scheme === i}
              onClick={() => applyScheme(i)}
              className={toggleCls(scheme === i)}
            >
              {s.name}
            </button>
          ))}
          <button
            type="button"
            aria-pressed={scheme === CUSTOM_INDEX}
            onClick={() => applyScheme(CUSTOM_INDEX)}
            className={toggleCls(scheme === CUSTOM_INDEX)}
          >
            自定义
          </button>
        </span>
      </div>

      <div
        ref={hostRef}
        className="relative aspect-[4/3] w-full touch-none select-none sm:aspect-[16/9]"
        role="img"
        aria-label="3D 打印外壳三件套三维模型：盖子、底板、前面板，可拖拽旋转查看"
      >
        <div className="pointer-events-none absolute left-3 top-3 z-10 inline-flex items-center gap-1.5 rounded-full bg-orange-500 px-3 py-1.5 text-xs font-semibold text-white shadow-md ring-2 ring-white/80">
          Ctrl+鼠标滚轴 缩放
        </div>
        {status === 'fallback' ? (
          <img
            src="/images/assembly_front.png"
            alt="外壳三件套装配正面渲染图"
            className="absolute inset-0 m-auto max-h-full max-w-full object-contain p-6"
            loading="lazy"
          />
        ) : (
          <canvas
            ref={canvasRef}
            className={`absolute inset-0 h-full w-full cursor-grab active:cursor-grabbing ${
              status === 'ready' ? 'opacity-100' : 'opacity-0'
            } transition-opacity duration-300`}
          />
        )}
        {(status === 'idle' || status === 'loading') && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-muted-foreground">
            <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
            <span className="text-xs">3D 查看器加载中（进入视口才加载，不占用资源）…</span>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-border bg-card/70 px-4 py-2.5">
        <button type="button" aria-pressed={explode} onClick={toggleExplode} className={toggleCls(explode)}>
          分解视图
        </button>
        <button type="button" aria-pressed={autoRotate} onClick={toggleRotate} className={toggleCls(autoRotate)}>
          自动旋转
        </button>

        {scheme === CUSTOM_INDEX ? (
          <>
            {([
              ['cover', '盖子', custom.cover],
              ['face', '垫板·前面板', custom.face],
              ['base', '底面板', custom.base],
            ] as const).map(([key, label, value]) => (
              <label key={key} className="flex items-center gap-1.5 text-xs text-muted-foreground">
                {label}
                <input
                  type="color"
                  value={value}
                  onChange={(e) => onCustomPart(key, e.target.value)}
                  className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                  aria-label={`${label}颜色`}
                />
              </label>
            ))}
            {(variant === 'D1' || variant === 'D2' || variant === 'E') && (
              <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                {variant === 'E' ? '翠绿角块' : '饰圈顶面'}
                <input
                  type="color"
                  value={custom.trim}
                  onChange={(e) => onCustomPart('trim', e.target.value)}
                  className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                  aria-label={variant === 'E' ? '翠绿角块颜色' : '饰圈顶面颜色'}
                />
              </label>
            )}
            {variant === 'E' && (
              <>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  浅灰侧条
                  <input
                    type="color"
                    value={custom.core}
                    onChange={(e) => onCustomPart('core', e.target.value)}
                    className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                    aria-label="浅灰侧条颜色"
                  />
                </label>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  点缀橙
                  <input
                    type="color"
                    value={custom.signal}
                    onChange={(e) => onCustomPart('signal', e.target.value)}
                    className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                    aria-label="点缀橙颜色"
                  />
                </label>
              </>
            )}
            {variant === 'F' && (
              <>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  红折线
                  <input
                    type="color"
                    value={custom.red}
                    onChange={(e) => onCustomPart('red', e.target.value)}
                    className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                    aria-label="红折线颜色"
                  />
                </label>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  紫折线
                  <input
                    type="color"
                    value={custom.purple}
                    onChange={(e) => onCustomPart('purple', e.target.value)}
                    className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                    aria-label="紫折线颜色"
                  />
                </label>
                <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  蓝点
                  <input
                    type="color"
                    value={custom.dot}
                    onChange={(e) => onCustomPart('dot', e.target.value)}
                    className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                    aria-label="蓝点颜色"
                  />
                </label>
              </>
            )}
            <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
              屏幕点缀
              <input
                type="color"
                value={custom.accent}
                onChange={(e) => onCustomPart('accent', e.target.value)}
                className="h-6 w-7 cursor-pointer rounded border border-border bg-card p-0.5"
                aria-label="屏幕点缀色"
              />
            </label>
          </>
        ) : (
          activeScheme && (
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
              {[activeScheme.cover, activeScheme.face, activeScheme.base].map((c, i) => (
                <span key={PART_LABELS[i]} className="inline-flex items-center gap-1.5">
                  <span
                    className="inline-block h-3.5 w-3.5 rounded border border-black/10"
                    style={{ backgroundColor: c[1] }}
                    aria-hidden
                  />
                  {PART_LABELS[i]} {c[0]}
                  <code className="font-mono-num text-[11px]">{c[1]}</code>
                </span>
              ))}
              {(variant === 'D1' || variant === 'D2' || variant === 'E') && (
                <span className="inline-flex items-center gap-1.5">
                  <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.trim }} aria-hidden />
                  {variant === 'E' ? '翠绿角块' : '饰圈顶面'} <code className="font-mono-num text-[11px]">{activeScheme.trim}</code>
                </span>
              )}
              {variant === 'E' && (
                <>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.core ?? '#D2D5D8' }} aria-hidden />
                    浅灰侧条 <code className="font-mono-num text-[11px]">{activeScheme.core ?? '#D2D5D8'}</code>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.signal ?? OVERLAY_DEFAULTS.signal }} aria-hidden />
                    点缀橙 <code className="font-mono-num text-[11px]">{activeScheme.signal ?? OVERLAY_DEFAULTS.signal}</code>
                  </span>
                </>
              )}
              {variant === 'F' && (
                <>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.red ?? OVERLAY_DEFAULTS.red }} aria-hidden />
                    红折线 <code className="font-mono-num text-[11px]">{activeScheme.red ?? OVERLAY_DEFAULTS.red}</code>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.purple ?? OVERLAY_DEFAULTS.purple }} aria-hidden />
                    紫折线 <code className="font-mono-num text-[11px]">{activeScheme.purple ?? OVERLAY_DEFAULTS.purple}</code>
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="inline-block h-3.5 w-3.5 rounded border border-black/10" style={{ backgroundColor: activeScheme.dot ?? OVERLAY_DEFAULTS.dot }} aria-hidden />
                    蓝点 <code className="font-mono-num text-[11px]">{activeScheme.dot ?? OVERLAY_DEFAULTS.dot}</code>
                  </span>
                </>
              )}
            </span>
          )
        )}

        <span className="ml-auto flex items-center gap-1.5 text-xs text-muted-foreground">
          <button
            type="button"
            onClick={() => rotateBy(-Math.PI / 6)}
            aria-label="向左旋转"
            className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-md border border-border bg-card transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden />
          </button>
          <button
            type="button"
            onClick={() => rotateBy(Math.PI / 6)}
            aria-label="向右旋转"
            className="inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-md border border-border bg-card transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <RotateCw className="h-3.5 w-3.5" aria-hidden />
          </button>
          拖拽旋转 · Ctrl+滚轮缩放
        </span>
      </div>

      <p className="border-t border-border bg-card/70 px-4 py-2 text-xs text-muted-foreground">{tag}</p>
    </div>
  )
}
