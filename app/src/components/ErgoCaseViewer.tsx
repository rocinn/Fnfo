import type * as ThreeObj from 'three'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Loader2, RotateCcw, RotateCw } from 'lucide-react'
import { useUiType } from '@/lib/screenLayout'
import { ERGO_BASELINE_A, ERGO_MODELS, type ErgoModelSpec, type ErgoScheme } from '@/lib/ergoData'

type ThreeModule = typeof import('three')
type OrbitControlsType = import('three/examples/jsm/controls/OrbitControls.js').OrbitControls
type TftSimModule = typeof import('@/lib/tftSim')

export type ErgoViewKey = 'iso' | 'front' | 'side' | 'back'

interface ErgoCaseViewerProps {
  model: ErgoModelSpec
  scheme: ErgoScheme
  /** 专属界面（9/10/11）的 colorsOverride 色板；通用界面（1–8）传 undefined */
  screenColors?: Record<string, string>
  view?: ErgoViewKey
  onViewChange?: (view: ErgoViewKey) => void
}

type Status = 'idle' | 'loading' | 'ready' | 'fallback'
type ModelKind = 'R1_shanlan' | 'R2_fangtang' | 'R3_tingsong' | 'A'

const MODEL_BY_KEY: Record<string, ErgoModelSpec> = Object.fromEntries(ERGO_MODELS.map((m) => [m.key, m]))

const VIEW_DIRS: Record<ErgoViewKey, [number, number, number]> = {
  iso: [0.56, 0.78, 0.46],
  front: [0, 1, 0.02],
  side: [1, 0, 0],
  back: [-0.42, -0.86, 0.38],
}

const VIEW_OPTIONS: { id: ErgoViewKey; label: string }[] = [
  { id: 'iso', label: '默认' },
  { id: 'front', label: '正视' },
  { id: 'side', label: '侧视倾角' },
  { id: 'back', label: '背部接口' },
]

const EXPLODE_OFFSETS: Record<string, [number, number, number]> = {
  base: [0, 0, 0],
  shell: [0, -8, 90],
  plate: [0, 10, 42],
  ring: [0, 44, 96],
  bar: [0, 50, 78],
  seal: [0, 38, 30],
  dot: [0, 56, 62],
}

const A_EXPLODE_OFFSETS: Record<string, [number, number, number]> = {
  base: [0, 0, 0],
  shim: [0, 38, 38],
  cover: [0, -6, 90],
}

const WIRE_COLORS = ['#D93B30', '#F28C28', '#E6C229', '#35A85A', '#2B7DE9', '#8E52C8', '#D8DCE3', '#5D646E']

const UI_ACCENT_DEFAULT: Record<string, string> = {
  dash: '#4F8CFF',
  card: '#4F8CFF',
  bars: '#4F8CFF',
  default: '#4F8CFF',
  eva: '#18C96B',
  d1: '#23ADE5',
  d2: '#FB7299',
  tiga: '#25BFF2',
}

const DEMO_SCREEN_BASE = {
  ip: '192.168.1.6',
  name: 'fnos',
  cpu: 23,
  mem: 41,
  cputemp: 45,
  uptime: 830379,
  rx: Math.round(3.2 * 1024 * 1024),
  tx: 480 * 1024,
  ts: 52560,
  online: true,
}

/**
 * STL 几何全局缓存：跨款式切换与组件重挂载复用。
 * 所有来自该缓存的几何设置 userData.sharedCached = true，组件卸载时不销毁，避免重复下载/解析。
 */
const stlGeoCache = new Map<string, Promise<ThreeObj.BufferGeometry>>()

function parseSTL(THREE: ThreeModule, buf: ArrayBuffer): ThreeObj.BufferGeometry {
  const dv = new DataView(buf)
  const n = dv.getUint32(80, true)
  const pos = new Float32Array(n * 9)
  let off = 84
  for (let i = 0; i < n; i++) {
    for (let v = 0; v < 3; v++) {
      const o = i * 9 + v * 3
      const p = off + 12 + v * 12
      pos[o] = dv.getFloat32(p, true)
      pos[o + 1] = dv.getFloat32(p + 4, true)
      pos[o + 2] = dv.getFloat32(p + 8, true)
    }
    off += 50
  }
  // 折边平滑法线（>38° 保持硬边，与 ergo 工作台一致）
  const faceN = new Float32Array(n * 3)
  const groups = new Map<string, number[]>()
  const keyOf = (x: number, y: number, z: number) => `${Math.round(x * 1e3)},${Math.round(y * 1e3)},${Math.round(z * 1e3)}`
  for (let i = 0; i < n; i++) {
    const o = i * 9
    const ax = pos[o], ay = pos[o + 1], az = pos[o + 2]
    const ux = pos[o + 3] - ax, uy = pos[o + 4] - ay, uz = pos[o + 5] - az
    const vx = pos[o + 6] - ax, vy = pos[o + 7] - ay, vz = pos[o + 8] - az
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx
    const l = Math.hypot(nx, ny, nz) || 1
    nx /= l; ny /= l; nz /= l
    faceN[i * 3] = nx; faceN[i * 3 + 1] = ny; faceN[i * 3 + 2] = nz
    for (let v = 0; v < 3; v++) {
      const k = keyOf(pos[o + v * 3], pos[o + v * 3 + 1], pos[o + v * 3 + 2])
      let arr = groups.get(k)
      if (!arr) {
        arr = []
        groups.set(k, arr)
      }
      arr.push(i)
    }
  }
  const normals = new Float32Array(n * 9)
  const cosCrease = Math.cos((38 * Math.PI) / 180)
  for (let i = 0; i < n; i++) {
    const nx0 = faceN[i * 3], ny0 = faceN[i * 3 + 1], nz0 = faceN[i * 3 + 2]
    for (let v = 0; v < 3; v++) {
      const o = i * 9 + v * 3
      const k = keyOf(pos[o], pos[o + 1], pos[o + 2])
      let sx = 0, sy = 0, sz = 0
      for (const j of groups.get(k)!) {
        const jx = faceN[j * 3], jy = faceN[j * 3 + 1], jz = faceN[j * 3 + 2]
        if (nx0 * jx + ny0 * jy + nz0 * jz >= cosCrease) { sx += jx; sy += jy; sz += jz }
      }
      const l = Math.hypot(sx, sy, sz) || 1
      normals[o] = sx / l; normals[o + 1] = sy / l; normals[o + 2] = sz / l
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3))
  geo.userData.sharedCached = true
  geo.computeBoundingSphere()
  return geo
}

function loadSTL(THREE: ThreeModule, url: string): Promise<ThreeObj.BufferGeometry> {
  let p = stlGeoCache.get(url)
  if (!p) {
    p = fetch(url)
      .then(async (r) => {
        if (!r.ok) throw new Error(`fetch ${url}: ${r.status}`)
        return parseSTL(THREE, await r.arrayBuffer())
      })
      .catch((err) => {
        stlGeoCache.delete(url)
        throw err
      })
    stlGeoCache.set(url, p)
  }
  return p
}

function matrixFromRowMajor(THREE: ThreeModule, a: ArrayLike<number>) {
  const m = new THREE.Matrix4()
  m.set(
    a[0], a[1], a[2], a[3],
    a[4], a[5], a[6], a[7],
    a[8], a[9], a[10], a[11],
    a[12], a[13], a[14], a[15],
  )
  return m
}

function setMat4(obj: ThreeObj.Object3D, arr: number[] | readonly number[], THREE: ThreeModule) {
  const m = matrixFromRowMajor(THREE, arr)
  obj.matrixAutoUpdate = false
  obj.matrix.copy(m)
  obj.matrixWorldNeedsUpdate = true
}

interface ScreenChannel {
  cFull: HTMLCanvasElement
  cSmall: HTMLCanvasElement
  tex: ThreeObj.CanvasTexture
  mat: ThreeObj.MeshBasicMaterial
}

interface Assembly {
  kind: ModelKind
  root: ThreeObj.Group
  parts: Record<string, ThreeObj.Group>
  mats: Record<string, ThreeObj.MeshStandardMaterial>
  hwGroups: ThreeObj.Group[]
  wiresGroup: ThreeObj.Group | null
  cableGroup: ThreeObj.Group
  cableSig: string
  screenPcbs: ThreeObj.MeshStandardMaterial[]
}

interface BuildCtx {
  THREE: ThreeModule
  chMain: ScreenChannel
  chA: ScreenChannel
  cableMat: ThreeObj.MeshStandardMaterial
  plugMetalMat: ThreeObj.MeshStandardMaterial
  screenBackMat: ThreeObj.MeshBasicMaterial
}

interface ThreeBundle {
  THREE: ThreeModule
  renderer: ThreeObj.WebGLRenderer
  scene: ThreeObj.Scene
  camera: ThreeObj.PerspectiveCamera
  controls: OrbitControlsType
  asmA: Assembly | null
  asmCache: Partial<Record<ModelKind, Assembly>>
  chMain: ScreenChannel
  chA: ScreenChannel
  screenBackMat: ThreeObj.MeshBasicMaterial
  cableMat: ThreeObj.MeshStandardMaterial
  plugMetalMat: ThreeObj.MeshStandardMaterial
  disposeScene: () => void
}

function makeBox(THREE: ThreeModule, w: number, h: number, d: number, color: string, rough = 0.5, metal = 0.05) {
  return new THREE.Mesh(
    new THREE.BoxGeometry(w, h, d),
    new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal }),
  )
}

function makeWindowQuadGeo(THREE: ThreeModule, z = 0.4) {
  const x0 = 7.25, x1 = 32.75, y0 = 22 - 7.05, y1 = 22 + 7.05
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute([x1, y1, z, x1, y0, z, x0, y0, z, x0, y1, z], 3))
  geo.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1], 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 1, 1], 2))
  geo.setIndex([0, 1, 2, 0, 2, 3])
  return geo
}

function makeContactShadow(THREE: ThreeModule, w: number, d: number, cy: number): ThreeObj.Mesh {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const ctx = c.getContext('2d')!
  const g = ctx.createRadialGradient(64, 64, 6, 64, 64, 62)
  g.addColorStop(0, 'rgba(25,25,30,0.42)')
  g.addColorStop(0.55, 'rgba(25,25,30,0.18)')
  g.addColorStop(1, 'rgba(25,25,30,0)')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, 128, 128)
  const tex = new THREE.CanvasTexture(c)
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w * 1.5, d * 1.45),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.85 }),
  )
  m.position.set(0, cy, 0.05)
  return m
}

function makeEsp32Board(THREE: ThreeModule): ThreeObj.Group {
  const g = new THREE.Group()
  const pcb = makeBox(THREE, 18, 22.6, 1.6, '#1E5BA6', 0.5, 0.1)
  pcb.position.set(0, 0, 0.8)
  g.add(pcb)
  const usbc = makeBox(THREE, 8.9, 7.0, 3.2, '#C4CBD4', 0.3, 0.65)
  usbc.position.set(0, -8.7, 2.0)
  g.add(usbc)
  for (const sx of [-1, 1]) {
    const hdr = makeBox(THREE, 2.4, 19.5, 2.4, '#232529', 0.6, 0)
    hdr.position.set(sx * 7.5, 0.5, 2.8)
    g.add(hdr)
  }
  const soc = makeBox(THREE, 5.2, 5.2, 0.9, '#2B2E33', 0.45, 0.2)
  soc.position.set(0, -2.5, 2.05)
  g.add(soc)
  return g
}

function makePlaMat(THREE: ThreeModule, hex: string, rough = 0.56) {
  return new THREE.MeshStandardMaterial({ color: hex, roughness: rough, metalness: 0.02, envMapIntensity: 0.28 })
}

function buildDupontWires(THREE: ThreeModule, spec: ErgoModelSpec): ThreeObj.Group {
  const g = new THREE.Group()
  const pfz = spec.pfz, pcy = spec.pcbCy
  const ppMat = matrixFromRowMajor(THREE, spec.platePlaceMat)
  for (let i = 0; i < 8; i++) {
    const sWorld = new THREE.Vector3(((i - 3.5) / 3.5) * 7.2, pcy - 5.5 + i * 1.55, pfz + 8.2)
    const eLocal = new THREE.Vector3(13.2 + i * (17.6 / 7), 22 + 9.7, 5.0)
    const eWorld = eLocal.clone().applyMatrix4(ppMat)
    const mid1 = sWorld.clone().lerp(eWorld, 0.32)
    const mid2 = sWorld.clone().lerp(eWorld, 0.68)
    const cx = (sWorld.x + eWorld.x) * 0.5
    const fan = (i - 3.5) * 2.6
    mid1.x = mid1.x * 0.6 + cx * 0.4 + fan * 0.8
    mid2.x = mid2.x * 0.6 + cx * 0.4 + fan
    mid1.y += 2.0; mid1.z += 4.5
    mid2.y += 1.0; mid2.z += 1.5
    const curve = new THREE.CatmullRomCurve3([sWorld, mid1, mid2, eWorld])
    const geo = new THREE.TubeGeometry(curve, 28, 0.43, 7, false)
    g.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: WIRE_COLORS[i], roughness: 0.5 })))
  }
  return g
}

/** 按装配态矩阵把打印姿态 STL 组装为完整模型（与 ergo_preview/app.js buildAssembly 同源） */
async function buildAssembly(ctx: BuildCtx, kind: ModelKind): Promise<Assembly> {
  const { THREE } = ctx
  const root = new THREE.Group()
  const parts: Record<string, ThreeObj.Group> = {}
  const mats: Record<string, ThreeObj.MeshStandardMaterial> = {
    base: makePlaMat(THREE, '#ECE9E2', 0.62),
    shell: makePlaMat(THREE, '#F2F0EA', 0.6),
    plate: makePlaMat(THREE, '#22252A', 0.48),
    ring: makePlaMat(THREE, '#6E7B5B', 0.48),
    bar: makePlaMat(THREE, '#6E7B5B', 0.48),
    seal: makePlaMat(THREE, '#C22B1F', 0.68),
    dot: makePlaMat(THREE, '#CF2E20', 0.66),
  }
  const hwGroups: ThreeObj.Group[] = []
  const screenPcbs: ThreeObj.MeshStandardMaterial[] = []
  let wiresGroup: ThreeObj.Group | null = null

  if (kind === 'A') {
    const aMats = ERGO_BASELINE_A.mats
    for (const pk of ['base', 'cover', 'shim'] as const) {
      const geo = await loadSTL(THREE, `/models/ergo/baseline_A/${ERGO_BASELINE_A.partFiles[pk]}`)
      const partG = new THREE.Group()
      const inner = new THREE.Group()
      setMat4(inner, aMats[pk], THREE)
      const role = pk === 'base' ? 'base' : pk === 'cover' ? 'shell' : 'plate'
      inner.add(new THREE.Mesh(geo, mats[role]))
      partG.add(inner)
      partG.userData.explode = new THREE.Vector3(...A_EXPLODE_OFFSETS[pk])
      root.add(partG)
      parts[pk] = partG

      if (pk === 'base') {
        const pcb = makeEsp32Board(THREE)
        setMat4(pcb, aMats.pcb_in_base, THREE)
        inner.add(pcb)
        hwGroups.push(pcb)
      }
      if (pk === 'shim') {
        const qGeo = makeWindowQuadGeo(THREE, 0.4)
        const q = new THREE.Mesh(qGeo, ctx.chA.mat)
        inner.add(q)
        const dg = new THREE.PlaneGeometry(30.6, 23.2)
        dg.translate(20, 22, 0)
        const dark = new THREE.Mesh(dg, ctx.screenBackMat)
        dark.position.z = 0.72
        inner.add(dark)
      }
    }
  } else {
    const spec = MODEL_BY_KEY[kind]
    for (const [pk, fn] of Object.entries(spec.partFiles)) {
      const geo = await loadSTL(THREE, `/models/ergo/${spec.dirName}/${fn}`)
      const partG = new THREE.Group()
      const inner = new THREE.Group()
      setMat4(inner, spec.printMats[pk], THREE)
      const role = pk === 'base' ? 'base' : pk
      inner.add(new THREE.Mesh(geo, mats[role] || mats.shell))
      partG.add(inner)
      const ex = EXPLODE_OFFSETS[pk] || [0, 0, 0]
      partG.userData.explode = new THREE.Vector3(...ex)
      root.add(partG)
      parts[pk] = partG

      if (pk === 'plate') {
        const sl = new THREE.Group()
        setMat4(sl, spec.plateLocalFromPrint, THREE)
        sl.add(new THREE.Mesh(makeWindowQuadGeo(THREE, 0.4), ctx.chMain.mat))
        const darkGeo = new THREE.PlaneGeometry(30.8, 23.4)
        darkGeo.translate(20, 22, 0)
        const dark = new THREE.Mesh(darkGeo, ctx.screenBackMat)
        dark.position.z = 0.72
        sl.add(dark)

        const hw = new THREE.Group()
        const pcbMat = new THREE.MeshStandardMaterial({ color: '#1B4C86', roughness: 0.5, metalness: 0.1 })
        const pcb = new THREE.Mesh(new THREE.BoxGeometry(30.8, 23.4, 1.5), pcbMat)
        pcb.position.set(20, 22, 3.32 + 0.75)
        hw.add(pcb)
        const hdr = makeBox(THREE, 20.6, 2.54, 2.5, '#26282C', 0.55, 0)
        hdr.position.set(22.0, 31.7, 6.07)
        hw.add(hdr)
        sl.add(hw)
        screenPcbs.push(pcbMat)
        inner.add(sl)
        hwGroups.push(hw)
      }
      if (pk === 'base') {
        const pcb = makeEsp32Board(THREE)
        setMat4(pcb, spec.pcbMatInCarrier, THREE)
        inner.add(pcb)
        hwGroups.push(pcb)
      }
    }
    wiresGroup = buildDupontWires(THREE, spec)
    root.add(wiresGroup)
  }

  const cableGroup = new THREE.Group()
  root.add(cableGroup)
  const cw = kind === 'A' ? 40 : MODEL_BY_KEY[kind].wBase
  const cd = kind === 'A' ? 48 : MODEL_BY_KEY[kind].dBase
  const cy = kind === 'A' ? 0 : MODEL_BY_KEY[kind].yRearBase + cd / 2
  root.add(makeContactShadow(THREE, cw, cd, cy))
  root.visible = false

  return {
    kind,
    root,
    parts,
    mats,
    hwGroups,
    wiresGroup,
    cableGroup,
    cableSig: '',
    screenPcbs,
  }
}

function updateUsbCable(t: ThreeBundle, asm: Assembly, model: ErgoModelSpec | null) {
  const localStart =
    asm.kind === 'A'
      ? new t.THREE.Vector3(0, -24.2, 4.2)
      : new t.THREE.Vector3(0, (model?.yRearBase ?? -25) - 0.5, 4.4)
  const ptsLocal = [
    new t.THREE.Vector3(localStart.x, localStart.y - 12.0, localStart.z - 0.3),
    new t.THREE.Vector3(localStart.x, localStart.y - 19, Math.max(4.5, localStart.z * 0.65)),
    new t.THREE.Vector3(localStart.x + 2, localStart.y - 27, 4.2),
    new t.THREE.Vector3(localStart.x + 7, localStart.y - 36, 2.6),
    new t.THREE.Vector3(localStart.x + 16, localStart.y - 48, 2.3),
    new t.THREE.Vector3(localStart.x + 28, localStart.y - 62, 2.3),
  ]
  const sig = ptsLocal.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)},${p.z.toFixed(1)}`).join('|')
  if (asm.cableSig === sig) return
  asm.cableSig = sig
  while (asm.cableGroup.children.length) {
    const ch = asm.cableGroup.children.pop()!
    if (ch instanceof t.THREE.Mesh) ch.geometry.dispose()
  }
  // 插头金属在前（朝向主板插座），胶套在尾部
  const shell = new t.THREE.Mesh(new t.THREE.BoxGeometry(8.8, 8.0, 2.9), t.plugMetalMat)
  shell.position.copy(localStart).add(new t.THREE.Vector3(0, 2.0, 0))
  const boot = new t.THREE.Mesh(new t.THREE.BoxGeometry(10.4, 9.0, 6.0), t.cableMat)
  boot.position.copy(localStart).add(new t.THREE.Vector3(0, -7.5, -0.3))
  asm.cableGroup.add(shell, boot)
  const curve = new t.THREE.CatmullRomCurve3(ptsLocal)
  asm.cableGroup.add(new t.THREE.Mesh(new t.THREE.TubeGeometry(curve, 40, 2.25, 10, false), t.cableMat))
}

let tftSimMod: TftSimModule | null = null
async function loadTftSim(): Promise<TftSimModule> {
  if (!tftSimMod) {
    const m = await import('@/lib/tftSim')
    m.preloadTftFonts()
    tftSimMod = m
  }
  return tftSimMod
}

export default function ErgoCaseViewer({ model, scheme, screenColors, view: controlledView, onViewChange }: ErgoCaseViewerProps) {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [status, setStatus] = useState<Status>('idle')
  const [internalView, setInternalView] = useState<ErgoViewKey>('iso')
  const view = controlledView ?? internalView
  const [explode, setExplode] = useState(false)
  const [xray, setXray] = useState(false)
  const [compareA, setCompareA] = useState(false)
  const [autoRotate, setAutoRotate] = useState(false)
  const uiType = useUiType()

  const apiRef = useRef<{
    wake: (ms?: number) => void
    applyColors: () => void
    drawScreens: () => void
    applyVisibility: () => void
    fitView: (instant?: boolean) => void
    ensureModel: (key: ModelKind) => Promise<void>
    rotateBy: (angle: number) => void
  } | null>(null)

  const threeRef = useRef<ThreeBundle | null>(null)
  const modelRef = useRef(model)
  const schemeRef = useRef(scheme)
  const viewRef = useRef(view)
  const explodeRef = useRef(explode)
  const xrayRef = useRef(xray)
  const compareRef = useRef(compareA)
  const autoRotateRef = useRef(autoRotate)
  const uiTypeRef = useRef(uiType)
  const screenColorsRef = useRef(screenColors)
  const curExplodeRef = useRef(0)
  const zoomDistRef = useRef<number | null>(null)
  const inViewRef = useRef(false)
  const interactingRef = useRef(false)
  const rafRef = useRef(0)
  const idleUntilRef = useRef(0)
  const camTweenRef = useRef<{
    t0: number
    dur: number
    fromP: ThreeObj.Vector3
    toP: ThreeObj.Vector3
    fromT: ThreeObj.Vector3
    toT: ThreeObj.Vector3
  } | null>(null)

  modelRef.current = model
  schemeRef.current = scheme
  viewRef.current = view
  explodeRef.current = explode
  xrayRef.current = xray
  compareRef.current = compareA
  autoRotateRef.current = autoRotate
  uiTypeRef.current = uiType
  screenColorsRef.current = screenColors

  const changeView = useCallback(
    (v: ErgoViewKey) => {
      setInternalView(v)
      onViewChange?.(v)
    },
    [onViewChange],
  )

  useEffect(() => {
    const hostNode = hostRef.current
    if (!hostNode) return
    const hostEl: HTMLDivElement = hostNode
    let cancelled = false
    let ro: ResizeObserver | null = null
    let removeWheel: (() => void) | null = null
    let removeControls: (() => void) | null = null
    let initStarted = false
    const RM = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const pendingBuilds = new Map<ModelKind, Promise<Assembly>>()
    const ownedMaterials: ThreeObj.Material[] = []
    const ownedTextures: ThreeObj.Texture[] = []

    function ensureLoop() {
      if (!rafRef.current && !document.hidden && inViewRef.current) rafRef.current = requestAnimationFrame(frame)
    }
    function wake(ms = 900) {
      idleUntilRef.current = Math.max(idleUntilRef.current, performance.now() + ms)
      ensureLoop()
    }

    async function ensureModel(key: ModelKind): Promise<void> {
      const t = threeRef.current
      if (!t) return
      if (t.asmCache[key] || (key === 'A' && t.asmA)) return
      let p = pendingBuilds.get(key)
      if (!p) {
        const ctx: BuildCtx = {
          THREE: t.THREE,
          chMain: t.chMain,
          chA: t.chA,
          cableMat: t.cableMat,
          plugMetalMat: t.plugMetalMat,
          screenBackMat: t.screenBackMat,
        }
        p = buildAssembly(ctx, key)
        pendingBuilds.set(key, p)
      }
      const asm = await p
      if (cancelled || !threeRef.current) return
      if (!t.asmCache[key]) {
        t.asmCache[key] = asm
        t.scene.add(asm.root)
        if (key === 'A') t.asmA = asm
      }
      applyColors()
    }

    function applyColors() {
      const t = threeRef.current
      if (!t) return
      const curKey = modelRef.current.key
      const sc = schemeRef.current
      const xray = xrayRef.current

      for (const asm of Object.values(t.asmCache)) {
        if (!asm || asm.kind === 'A') continue
        const isMain = asm.kind === curKey
        const use = isMain ? sc : MODEL_BY_KEY[asm.kind].schemes[0]
        const m = asm.mats
        m.base.color.set(use.base)
        m.shell.color.set(use.shell || use.base)
        if (use.platePanelSameAsShell) {
          m.plate.color.set(use.shell)
          m.plate.roughness = 0.55
          m.plate.envMapIntensity = 0.28
        } else {
          m.plate.color.set(use.plate || '#22252A')
          m.plate.roughness = asm.kind === 'R1_shanlan' ? 0.62 : 0.5
          m.plate.envMapIntensity = asm.kind === 'R1_shanlan' ? 0.08 : 0.26
        }
        m.ring.color.set(use.ring || use.shell)
        m.bar.color.set(use.bar || use.ring || use.shell)
        m.seal.color.set(use.seal || '#C84335')
        m.dot.color.set(use.dot || '#CF2E20')

        const x = isMain && xray
        for (const [role, mat] of Object.entries(m)) {
          const on = x && role !== 'dot'
          mat.transparent = on
          mat.opacity = on ? (role === 'plate' ? 0.18 : 0.14) : 1
          mat.depthWrite = !on
          mat.needsUpdate = true
        }
      }
      // 屏幕背板与 PCB 透视（所有主模型共用 backMat）
      const sb = t.screenBackMat
      sb.transparent = xray
      sb.opacity = xray ? 0.14 : 1
      sb.depthWrite = !xray
      sb.needsUpdate = true
      for (const asm of Object.values(t.asmCache)) {
        if (!asm || asm.kind === 'A') continue
        const on = asm.kind === curKey && xray
        for (const pm of asm.screenPcbs) {
          pm.transparent = on
          pm.opacity = on ? 0.25 : 1
          pm.depthWrite = !on
          pm.needsUpdate = true
        }
      }

      if (t.asmA) {
        const ac = ERGO_BASELINE_A.scheme
        t.asmA.mats.base.color.set(ac.base)
        t.asmA.mats.shell.color.set(ac.shell)
        t.asmA.mats.plate.color.set(ac.plate)
      }
    }

    function drawScreens() {
      const t = threeRef.current
      if (!t || !tftSimMod) return
      const drawOne = (ch: ScreenChannel, accent: string, uiId: string, colors?: Record<string, string>) => {
        const ctx = ch.cFull.getContext('2d')
        if (!ctx) return
        ctx.fillStyle = '#14161B'
        ctx.fillRect(0, 0, 640, 354)
        tftSimMod!.drawTftFrameToCanvas(ch.cSmall, { ...DEMO_SCREEN_BASE, uiType: uiId }, accent, colors)
        ctx.imageSmoothingEnabled = false
        ctx.drawImage(ch.cSmall, 32, 33, 576, 288)
        ch.tex.needsUpdate = true
      }
      const curUi = uiTypeRef.current
      const accent = schemeRef.current.accent || UI_ACCENT_DEFAULT[curUi] || '#4F8CFF'
      drawOne(t.chMain, accent, curUi, screenColorsRef.current)
      drawOne(t.chA, '#4F8CFF', curUi)
      wake(400)
    }

    /** 同步位姿、爆炸、可见性与线缆；返回爆炸动画是否仍在进行 */
    function updateTransforms(dt: number): boolean {
      const t = threeRef.current
      if (!t) return false
      const targetEx = explodeRef.current ? 1 : 0
      curExplodeRef.current += (targetEx - curExplodeRef.current) * (RM ? 1 : Math.min(1, dt * 9))
      if (Math.abs(curExplodeRef.current - targetEx) < 0.002) curExplodeRef.current = targetEx
      const ex = curExplodeRef.current

      for (const asm of Object.values(t.asmCache)) if (asm) asm.root.visible = false
      if (t.asmA) t.asmA.root.visible = false

      const sel = t.asmCache[modelRef.current.key]
      if (!sel) return Math.abs(targetEx - ex) > 0.001
      sel.root.visible = true
      const twoOnDesk = compareRef.current
      if (twoOnDesk && t.asmA) {
        if (viewRef.current === 'side') {
          sel.root.position.set(0, 38, 0)
          t.asmA.root.position.set(0, -38, 0)
        } else {
          sel.root.position.set(48, 0, 0)
          t.asmA.root.position.set(-48, 0, 0)
        }
        t.asmA.root.visible = true
      } else {
        sel.root.position.set(0, 0, 0)
      }

      const applyOne = (asm: Assembly, ev: number, isSel: boolean) => {
        for (const g of Object.values(asm.parts)) {
          g.visible = true
          const v = g.userData.explode as ThreeObj.Vector3
          g.position.set(v.x * ev, v.y * ev, v.z * ev)
        }
        const showHw = (isSel && xrayRef.current) || ev > 0.03
        for (const hw of asm.hwGroups) hw.visible = showHw
        if (asm.wiresGroup) asm.wiresGroup.visible = isSel && xrayRef.current && ev < 0.03
        const cableOn = isSel && viewRef.current === 'back' && ev < 0.02
        asm.cableGroup.visible = cableOn
        if (cableOn) updateUsbCable(t, asm, asm.kind === 'A' ? null : modelRef.current)
      }

      applyOne(sel, ex, true)
      if (t.asmA?.root.visible) applyOne(t.asmA, 0, false)
      return Math.abs(targetEx - ex) > 0.001
    }

    function expandVisibleMeshBox(box: ThreeObj.Box3, obj: ThreeObj.Object3D, tmp: ThreeObj.Box3) {
      const T = threeRef.current!.THREE
      if (!obj.visible) return
      if (obj instanceof T.Mesh) {
        const geo = obj.geometry as ThreeObj.BufferGeometry
        if (!geo.boundingBox) geo.computeBoundingBox()
        if (geo.boundingBox) {
          tmp.copy(geo.boundingBox).applyMatrix4(obj.matrixWorld)
          box.union(tmp)
        }
      }
      for (const c of obj.children) expandVisibleMeshBox(box, c, tmp)
    }

    function fitView(instant = false) {
      const t = threeRef.current
      if (!t || !hostRef.current) return
      // 1. 临时摆到「目标爆炸进度 + 当前对比排布」计算包围盒，算完立即恢复当前插值姿态
      updateTransforms(1 / 60)
      const targetEx = explodeRef.current ? 1 : 0
      const sel = t.asmCache[modelRef.current.key]
      const effCompare = compareRef.current
      if (sel) {
        sel.root.visible = true
        if (effCompare) {
          if (viewRef.current === 'side') {
            sel.root.position.set(0, 38, 0)
            if (t.asmA) {
              t.asmA.root.visible = true
              t.asmA.root.position.set(0, -38, 0)
            }
          } else {
            sel.root.position.set(48, 0, 0)
            if (t.asmA) {
              t.asmA.root.visible = true
              t.asmA.root.position.set(-48, 0, 0)
            }
          }
        } else {
          sel.root.position.set(0, 0, 0)
          if (t.asmA) t.asmA.root.visible = false
        }

        const setTargetParts = (asm: Assembly, ev: number) => {
          for (const g of Object.values(asm.parts)) {
            const v = g.userData.explode as ThreeObj.Vector3
            g.position.set(v.x * ev, v.y * ev, v.z * ev)
          }
          for (const hw of asm.hwGroups) hw.visible = ev > 0.03
          asm.cableGroup.visible = viewRef.current === 'back' && ev < 0.02
          if (asm.cableGroup.visible) updateUsbCable(t, asm, asm.kind === 'A' ? null : modelRef.current)
        }
        setTargetParts(sel, targetEx)
        if (t.asmA?.root.visible) setTargetParts(t.asmA, 0)
        t.scene.updateMatrixWorld(true)

        const box = new t.THREE.Box3()
        const tmpBox = new t.THREE.Box3()
        for (const g of Object.values(sel.parts)) expandVisibleMeshBox(box, g, tmpBox)
        if (t.asmA?.root.visible) for (const g of Object.values(t.asmA.parts)) expandVisibleMeshBox(box, g, tmpBox)
        if (sel.cableGroup.visible) expandVisibleMeshBox(box, sel.cableGroup, tmpBox)

        // 恢复当前插值姿态与可见性（与下一帧渲染一致）
        updateTransforms(0)
        t.scene.updateMatrixWorld(true)

        if (box.isEmpty()) box.setFromCenterAndSize(new t.THREE.Vector3(0, 0, 25), new t.THREE.Vector3(50, 50, 50))

        const tgt = new t.THREE.Vector3()
        box.getCenter(tgt)
        const curView = viewRef.current
        const fov = curView === 'front' || curView === 'side' ? 26 : 30
        const vFov = (fov * Math.PI) / 180
        const aspect = Math.max(0.2, hostRef.current.clientWidth / Math.max(1, hostRef.current.clientHeight))
        const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect)

        const dir = new t.THREE.Vector3(...VIEW_DIRS[curView]).normalize()
        const right = new t.THREE.Vector3().crossVectors(new t.THREE.Vector3(0, 0, 1), dir).normalize()
        const camUp = new t.THREE.Vector3().crossVectors(dir, right).normalize()

        const { min, max } = box
        const tanV = Math.tan(vFov / 2)
        const tanH = Math.tan(hFov / 2)
        let needD = 60
        for (const cx of [min.x, max.x]) {
          for (const cy of [min.y, max.y]) {
            for (const cz of [min.z, max.z]) {
              const vx = cx - tgt.x, vy = cy - tgt.y, vz = cz - tgt.z
              const depthOff = vx * dir.x + vy * dir.y + vz * dir.z
              const projY = Math.abs(vx * camUp.x + vy * camUp.y + vz * camUp.z)
              const projX = Math.abs(vx * right.x + vy * right.y + vz * right.z)
              needD = Math.max(needD, depthOff + projY / tanV, depthOff + projX / tanH)
            }
          }
        }
        const pad = explodeRef.current || effCompare ? 1.18 : 1.12
        const D = needD * pad
        const pos = tgt.clone().add(dir.clone().multiplyScalar(D))

        t.camera.fov = fov
        t.camera.updateProjectionMatrix()
        if (instant || RM) {
          camTweenRef.current = null
          t.camera.position.copy(pos)
          t.controls.target.copy(tgt)
          t.controls.update()
        } else {
          camTweenRef.current = {
            t0: performance.now(),
            dur: 520,
            fromP: t.camera.position.clone(),
            toP: pos,
            fromT: t.controls.target.clone(),
            toT: tgt,
          }
        }
        wake(650)
      }
    }

    function rotateBy(angle: number) {
      const t = threeRef.current
      if (!t) return
      camTweenRef.current = null
      const off = t.camera.position.clone().sub(t.controls.target).applyAxisAngle(new t.THREE.Vector3(0, 0, 1), angle)
      t.camera.position.copy(t.controls.target).add(off)
      wake(900)
    }

    function frame() {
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
      let active = updateTransforms(1 / 60)

      const ct = camTweenRef.current
      if (ct) {
        const k = Math.min(1, (performance.now() - ct.t0) / ct.dur)
        const e = 1 - Math.pow(1 - k, 3)
        t.camera.position.lerpVectors(ct.fromP, ct.toP, e)
        t.controls.target.lerpVectors(ct.fromT, ct.toT, e)
        if (k >= 1) camTweenRef.current = null
        else active = true
      }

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

      if (interactingRef.current || autoRotateRef.current || controlsMoving || active || performance.now() < idleUntilRef.current) {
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
        const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'low-power' })
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5))
        renderer.setClearColor(0x000000, 0)
        renderer.toneMapping = THREE.ACESFilmicToneMapping
        renderer.toneMappingExposure = 1.0
        renderer.outputColorSpace = THREE.SRGBColorSpace

        const scene = new THREE.Scene()
        const camera = new THREE.PerspectiveCamera(30, 4 / 3, 1, 4000)
        camera.up.set(0, 0, 1)
        camera.position.set(85, 115, 75)

        // 柔和环境反射（仅生成一次 PMREM，低成本提升 PLA 圆角体积感）
        const envCanvas = document.createElement('canvas')
        envCanvas.width = 512
        envCanvas.height = 256
        const ectx = envCanvas.getContext('2d')!
        const grad = ectx.createLinearGradient(0, 0, 0, 256)
        grad.addColorStop(0, '#ffffff')
        grad.addColorStop(0.5, '#eceae4')
        grad.addColorStop(1, '#a9a49b')
        ectx.fillStyle = grad
        ectx.fillRect(0, 0, 512, 256)
        ectx.fillStyle = '#ffffff'
        ectx.fillRect(40, 28, 130, 60)
        ectx.fillRect(310, 32, 120, 55)
        const envTex = new THREE.CanvasTexture(envCanvas)
        envTex.mapping = THREE.EquirectangularReflectionMapping
        envTex.colorSpace = THREE.SRGBColorSpace
        const pmrem = new THREE.PMREMGenerator(renderer)
        const envRT = pmrem.fromEquirectangular(envTex)
        scene.environment = envRT.texture
        envTex.dispose()
        pmrem.dispose()

        scene.add(new THREE.HemisphereLight(0xffffff, 0x8a857c, 0.4))
        const key = new THREE.DirectionalLight(0xfff6ea, 1.7)
        key.position.set(-65, 120, 130)
        scene.add(key)
        const fill = new THREE.DirectionalLight(0xdce8ff, 0.32)
        fill.position.set(120, 60, 70)
        scene.add(fill)
        const rim = new THREE.DirectionalLight(0xffffff, 0.5)
        rim.position.set(-40, -130, 90)
        scene.add(rim)

        const controls = new OrbitControls(camera, canvas)
        controls.enableDamping = true
        controls.dampingFactor = 0.08
        controls.target.set(0, 0, 25)
        controls.minDistance = 40
        controls.maxDistance = 900
        controls.autoRotate = autoRotateRef.current
        controls.autoRotateSpeed = 1.6
        controls.update()

        await loadTftSim()
        if (cancelled) return

        const makeChannel = (): ScreenChannel => {
          const cFull = document.createElement('canvas')
          cFull.width = 640
          cFull.height = 354
          const cSmall = document.createElement('canvas')
          cSmall.width = 576
          cSmall.height = 288
          const tex = new THREE.CanvasTexture(cFull)
          tex.colorSpace = THREE.SRGBColorSpace
          tex.anisotropy = 4
          const mat = new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })
          return { cFull, cSmall, tex, mat }
        }
        const chMain = makeChannel()
        const chA = makeChannel()
        const screenBackMat = new THREE.MeshBasicMaterial({ color: '#0C0F16', toneMapped: false, side: THREE.DoubleSide })
        const cableMat = new THREE.MeshStandardMaterial({ color: '#2C2E33', roughness: 0.62 })
        const plugMetalMat = new THREE.MeshStandardMaterial({ color: '#C9CFD6', roughness: 0.28, metalness: 0.7 })
        ownedMaterials.push(chMain.mat, chA.mat, screenBackMat, cableMat, plugMetalMat)
        ownedTextures.push(chMain.tex, chA.tex)

        const bundle: ThreeBundle = {
          THREE,
          renderer,
          scene,
          camera,
          controls,
          asmA: null,
          asmCache: {},
          chMain,
          chA,
          screenBackMat,
          cableMat,
          plugMetalMat,
          disposeScene: () => {
            scene.traverse((obj) => {
              if (obj instanceof THREE.Mesh && !obj.geometry.userData.sharedCached) obj.geometry.dispose()
            })
            for (const d of [...ownedMaterials, ...ownedTextures]) d.dispose()
            envRT.dispose()
            renderer.dispose()
          },
        }
        threeRef.current = bundle

        // A 对照与当前选中款先就位
        await ensureModel('A')
        await ensureModel(modelRef.current.key)
        if (cancelled || !threeRef.current) return

        const onStart = () => {
          camTweenRef.current = null
          zoomDistRef.current = null
          interactingRef.current = true
          if (autoRotateRef.current) {
            autoRotateRef.current = false
            controls.autoRotate = false
            setAutoRotate(false)
          }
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
        removeControls = () => {
          controls.removeEventListener('start', onStart)
          controls.removeEventListener('end', onEnd)
          controls.removeEventListener('change', onChange)
        }

        const onWheelCapture = (e: WheelEvent) => {
          if (!e.ctrlKey) {
            e.stopPropagation()
            return
          }
          e.preventDefault()
          e.stopPropagation()
          const tb = threeRef.current
          if (!tb) return
          const base = zoomDistRef.current ?? tb.camera.position.distanceTo(tb.controls.target)
          const factor = Math.exp(Math.max(-0.6, Math.min(0.6, e.deltaY * 0.0014)))
          zoomDistRef.current = Math.min(tb.controls.maxDistance, Math.max(tb.controls.minDistance, base * factor))
          wake(350)
        }
        hostEl.addEventListener('wheel', onWheelCapture, { capture: true })
        removeWheel = () => hostEl.removeEventListener('wheel', onWheelCapture, { capture: true })

        const resize = () => {
          const el = hostRef.current
          const tb = threeRef.current
          if (!el || !tb) return
          const { width, height } = el.getBoundingClientRect()
          if (width === 0 || height === 0) return
          tb.renderer.setSize(width, height, false)
          tb.camera.aspect = width / height
          tb.camera.updateProjectionMatrix()
          wake(300)
        }
        resize()
        ro = new ResizeObserver(resize)
        ro.observe(hostEl)

        apiRef.current = {
          wake,
          applyColors,
          drawScreens,
          applyVisibility: () => {
            updateTransforms(1 / 60)
            wake(400)
          },
          fitView,
          ensureModel,
          rotateBy,
        }

        applyColors()
        drawScreens()
        updateTransforms(1 / 60)
        fitView(true)
        setStatus('ready')
        idleUntilRef.current = performance.now()
        ensureLoop()

        // 闲时后台预取其余两款，切换款式零等待
        const prefetchRest = async () => {
          for (const k of ['R1_shanlan', 'R2_fangtang', 'R3_tingsong'] as ModelKind[]) {
            if (cancelled) return
            try {
              await ensureModel(k)
            } catch {
              /* 预取失败不阻塞，用户切换时会重新按需拉取 */
            }
          }
        }
        window.setTimeout(() => void prefetchRest(), 1200)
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
            if (!initStarted) {
              initStarted = true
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
      { rootMargin: '320px' },
    )
    io.observe(hostEl)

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

    return () => {
      cancelled = true
      apiRef.current = null
      io.disconnect()
      ro?.disconnect()
      removeWheel?.()
      removeControls?.()
      document.removeEventListener('visibilitychange', onVis)
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
      rafRef.current = 0
      threeRef.current?.disposeScene()
      threeRef.current = null
    }
  }, [])

  // 款式切换：确保目标装配已就绪（预取未完成时立即按需拉取），再复位分解、应用配色并取景
  useEffect(() => {
    if (status !== 'ready') return
    let cancelled = false
    setExplode(false)
    curExplodeRef.current = 0
    const api = apiRef.current
    void api?.ensureModel(model.key).then(() => {
      if (cancelled) return
      api.applyColors()
      api.applyVisibility()
      api.fitView(false)
    })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [model.key, status])

  useEffect(() => {
    if (status !== 'ready') return
    apiRef.current?.applyColors()
    apiRef.current?.applyVisibility()
  }, [scheme, xray, status])

  useEffect(() => {
    if (status !== 'ready') return
    apiRef.current?.applyVisibility()
    apiRef.current?.fitView(false)
  }, [explode, compareA, view, status])

  useEffect(() => {
    const t = threeRef.current
    if (t && status === 'ready') t.controls.autoRotate = autoRotate
    apiRef.current?.wake(500)
  }, [autoRotate, status])

  useEffect(() => {
    if (status !== 'ready') return
    apiRef.current?.drawScreens()
  }, [uiType, screenColors, scheme.accent, status])

  const rotateBy = (angle: number) => apiRef.current?.rotateBy(angle)

  const toggleCls = (on: boolean) =>
    `h-7 cursor-pointer rounded-md border px-2.5 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
      on ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card hover:bg-secondary'
    }`

  const SHORT_PART: Record<string, string> = {
    base: '底座',
    shell: '斜壳',
    plate: '屏幕内托板',
    ring: '撞色框圈',
    bar: '细横条',
    dot: '圆点',
    seal: '方印',
  }
  const partNames = Object.keys(model.partFiles).map((k) => SHORT_PART[k] || k).join(' · ')

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card">
      <div className="flex flex-wrap items-center gap-2 border-b border-border px-4 py-3">
        <span className="text-sm font-medium">{model.code} · {model.name} · 360° 3D</span>
        <span className="rounded-md bg-accent px-2 py-0.5 text-xs font-medium text-accent-foreground">Super Mini 紧配直装</span>
        <div className="ml-auto inline-flex flex-wrap rounded-lg border border-border bg-background p-0.5" role="group" aria-label="3D 视角预设">
          {VIEW_OPTIONS.map((opt) => {
            const active = view === opt.id
            return (
              <button
                key={opt.id}
                type="button"
                aria-pressed={active}
                onClick={() => changeView(opt.id)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                  active ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {opt.label}
              </button>
            )
          })}
        </div>
      </div>

      <div
        ref={hostRef}
        className="relative h-[320px] w-full touch-none select-none bg-[radial-gradient(circle_at_50%_36%,#f5f6f8_0%,#e6e9ee_62%,#d9dee6_100%)] sm:h-[390px] lg:h-[530px]"
        role="img"
        aria-label={`${model.code} ${model.name} 三维外壳模型：${scheme.name} 配色，可拖拽旋转查看`}
      >
        <div className="pointer-events-none absolute left-3 top-3 z-10 inline-flex items-center gap-1.5 rounded-full bg-orange-500 px-3 py-1 text-xs font-semibold text-white shadow-md ring-2 ring-white/80">
          Ctrl+鼠标滚轴 缩放
        </div>
        <div className="pointer-events-none absolute right-3 top-3 z-10 rounded-full bg-white/85 px-2.5 py-1 text-[11px] font-medium text-muted-foreground backdrop-blur">
          {compareA ? `${model.code} ${model.alpha}°  vs  现款 A 0°` : `后倾 ${model.alpha}° · 屏心离地 ${model.zWc.toFixed(1)} mm`}
        </div>
        {status === 'fallback' ? (
          <img src={model.thumb} alt={`${model.code} ${model.name} 渲染图`} className="absolute inset-0 m-auto max-h-full max-w-full object-contain p-6" />
        ) : (
          <canvas
            ref={canvasRef}
            className={`absolute inset-0 h-full w-full cursor-grab active:cursor-grabbing ${status === 'ready' ? 'opacity-100' : 'opacity-0'} transition-opacity duration-300`}
          />
        )}
        {(status === 'idle' || status === 'loading') && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-muted-foreground">
            <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
            <span className="text-xs">3D 外壳加载中（进入视口才加载，离屏自动暂停）…</span>
          </div>
        )}
        {view === 'side' && (
          <div className="pointer-events-none absolute bottom-3 left-3 rounded-md bg-white/85 px-2.5 py-1 text-xs text-muted-foreground shadow-sm backdrop-blur">
            侧视看倾角：{model.code} {model.alpha}°{compareA ? ' vs 现款 A 0° 垂直' : '（开启下方「对比 A」并排看角度差）'}
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-x-2 gap-y-2 border-t border-border bg-card/70 px-4 py-2.5">
        <button type="button" aria-pressed={explode} onClick={() => setExplode((v) => !v)} className={toggleCls(explode)}>
          分解视图
        </button>
        <button type="button" aria-pressed={compareA} onClick={() => setCompareA((v) => !v)} className={toggleCls(compareA)}>
          对比现款 A
        </button>
        <button type="button" aria-pressed={xray} onClick={() => setXray((v) => !v)} className={toggleCls(xray)}>
          透视走线
        </button>
        <button type="button" aria-pressed={autoRotate} onClick={() => setAutoRotate((v) => !v)} className={toggleCls(autoRotate)}>
          自动旋转
        </button>

        <span className="flex items-center gap-1.5 text-xs text-muted-foreground sm:ml-auto">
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
          <span className="hidden sm:inline">拖拽旋转 · Ctrl+滚轮缩放</span>
        </span>
      </div>
      <p className="border-t border-border bg-card/70 px-4 py-2 text-xs text-muted-foreground">
        零件（{Object.keys(model.partFiles).length} 件）：{partNames}
      </p>
    </div>
  )
}
