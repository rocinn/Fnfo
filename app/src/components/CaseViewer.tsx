import { useEffect, useRef, useState } from 'react'
import { Loader2, RotateCcw, RotateCw } from 'lucide-react'
import { CASE_DATA } from '@/lib/caseData'

/** 配色方案（复刻 case/color-preview）：盖子 / 垫板·前面板 / 底面板 + 屏幕点缀色 */
const SCHEMES = [
  { name: '熊猫白', tag: '白壳 + 黑面板，经典熊猫配色，屏幕视觉最聚焦',
    cover: ['云朵白', '#ECE9E2'], face: ['哑光黑', '#26262A'], base: ['云朵白', '#ECE9E2'], accent: '#4F8CFF' },
  { name: '暗夜黑', tag: '全黑一体，沉稳低调，和桌面设备放一起最不显眼',
    cover: ['石墨黑', '#2B2B30'], face: ['纯黑', '#1B1B1F'], base: ['炭灰', '#3A3A41'], accent: '#37C8EC' },
  { name: '复古主机', tag: '米黄壳 + 橙面板，致敬 80 年代家用电脑的桌搭复古味',
    cover: ['米黄', '#D8C9A8'], face: ['暖橙', '#E86A28'], base: ['深咖', '#57493B'], accent: '#FFB03A' },
  { name: '石墨橙', tag: '灰色主体 + 橙色底座点缀，工业实用风',
    cover: ['石墨灰', '#494D54'], face: ['浅云灰', '#C9CCD1'], base: ['活力橙', '#F26B21'], accent: '#FF7A2F' },
  { name: '薄荷白', tag: '白 + 薄荷绿，清爽的桌面小清新',
    cover: ['珍珠白', '#F1F2EF'], face: ['薄荷绿', '#6FC7A4'], base: ['墨绿', '#27423C'], accent: '#4AD8A4' },
  { name: '雾蓝白', tag: '蓝白同色系渐层，冷静科技感',
    cover: ['雾蓝', '#5F7E9E'], face: ['珍珠白', '#EFEFEA'], base: ['藏蓝', '#2E3F52'], accent: '#6FA8FF' },
]
const CUSTOM_INDEX = SCHEMES.length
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

/** 模拟屏幕画面：复刻 case/color-preview 的 TFT 仪表盘（480×256 canvas 贴图） */
function drawScreen(c: CanvasRenderingContext2D, accent: string) {
  const rr = (x: number, y: number, w: number, h: number, r: number) => {
    c.beginPath()
    c.moveTo(x + r, y)
    c.arcTo(x + w, y, x + w, y + h, r)
    c.arcTo(x + w, y + h, x, y + h, r)
    c.arcTo(x, y + h, x, y, r)
    c.arcTo(x, y, x + w, y, r)
    c.closePath()
  }
  c.fillStyle = '#070C18'
  c.fillRect(0, 0, 480, 256)
  c.fillStyle = accent
  c.beginPath()
  c.arc(40, 44, 9, 0, Math.PI * 2)
  c.fill()
  c.fillStyle = '#F2F5FB'
  c.font = '600 40px system-ui, sans-serif'
  c.textBaseline = 'middle'
  c.fillText('fnOS', 62, 46)
  c.font = '500 26px system-ui, sans-serif'
  c.fillStyle = '#7E90B5'
  c.textAlign = 'right'
  c.fillText('22:36', 448, 46)
  c.textAlign = 'left'
  c.strokeStyle = '#1B2740'
  c.lineWidth = 2
  c.beginPath()
  c.moveTo(28, 84)
  c.lineTo(452, 84)
  c.stroke()
  const bar = (label: string, val: string, y: number) => {
    c.fillStyle = '#8FA3C8'
    c.font = '500 24px system-ui, sans-serif'
    c.fillText(label, 28, y + 14)
    c.textAlign = 'right'
    c.fillStyle = accent
    c.font = '600 28px system-ui, sans-serif'
    c.fillText(val, 452, y + 15)
    c.textAlign = 'left'
    rr(28, y + 34, 424, 12, 6)
    c.fillStyle = '#1B2740'
    c.fill()
    const w = 424 * (parseInt(val) / 100)
    if (w > 12) {
      rr(28, y + 34, w, 12, 6)
      c.fillStyle = accent
      c.fill()
    }
  }
  bar('CPU', '23%', 100)
  bar('内存', '41%', 168)
  c.fillStyle = '#8FA3C8'
  c.font = '500 22px system-ui, sans-serif'
  c.fillText('↓ 3.2 MB/s   ↑ 480 KB/s', 28, 238)
  c.textAlign = 'right'
  c.fillStyle = accent
  c.fillText('在线 · 192.168.1.6', 452, 238)
  c.textAlign = 'left'
}

type Status = 'idle' | 'loading' | 'ready' | 'fallback'

type ThreeBundle = {
  renderer: import('three').WebGLRenderer
  scene: import('three').Scene
  camera: import('three').PerspectiveCamera
  controls: import('three/examples/jsm/controls/OrbitControls.js').OrbitControls
  groups: Record<PartKey, import('three').Group>
  mats: Record<PartKey, import('three').MeshLambertMaterial>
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
 * - 渲染循环只在 自动旋转 / 分解动画 / 阻尼未停 时运行，离屏或切页即停
 */
export default function CaseViewer() {
  const hostRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [status, setStatus] = useState<Status>('idle')
  const [scheme, setScheme] = useState(0)
  const [custom, setCustom] = useState({ cover: '#ECE9E2', face: '#26262A', base: '#ECE9E2', accent: '#4F8CFF' })
  const [explode, setExplode] = useState(false)
  const [autoRotate, setAutoRotate] = useState(
    () => typeof window !== 'undefined' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )

  const threeRef = useRef<ThreeBundle | null>(null)
  const apiRef = useRef<{ wake: (ms?: number) => void } | null>(null)
  const schemeRef = useRef(0)
  const customRef = useRef(custom)
  const customDirtyRef = useRef(false)
  const explodeRef = useRef(false)
  const autoRotateRef = useRef(autoRotate)
  const inViewRef = useRef(false)
  const rafRef = useRef(0)
  const idleUntilRef = useRef(0)

  schemeRef.current = scheme
  customRef.current = custom
  explodeRef.current = explode
  autoRotateRef.current = autoRotate

  // 到达可视区附近 → 一次性初始化（仅挂载时绑定一次）
  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    let cancelled = false
    let ro: ResizeObserver | null = null
    let removeStart: (() => void) | null = null
    let removeEnd: (() => void) | null = null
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
    apiRef.current = { wake }

    function frame() {
      rafRef.current = 0
      if (!inViewRef.current || document.hidden) return
      const t = threeRef.current
      if (!t) return

      let active = false
      for (const k of PART_KEYS) {
        const g = t.groups[k]
        const tgt = explodeRef.current ? g.userData.explodePos : g.userData.homePos
        g.position.lerp(tgt, RM ? 1 : 0.09)
        if (g.position.distanceToSquared(tgt) > 0.02) active = true
      }

      t.controls.update()
      t.renderer.render(t.scene, t.camera)

      if (autoRotateRef.current || active || performance.now() < idleUntilRef.current) {
        rafRef.current = requestAnimationFrame(frame)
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
        camera.position.set(34, 118, 40) // 初始正对屏幕(+Y 前方)，与原页一致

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
          mats[part] = mat
          disposables.push(geo, mat)
          scene.add(g)
        }

        // 模拟屏幕：垫板窗口后的 TFT 画面贴图 + 深色背板 + 屏幕辉光
        // （位置与尺寸复刻 case/color-preview：设备系窗口 X 8.2..31.8, Z 15.7..28.3, Y≈45.3）
        const scrCanvas = document.createElement('canvas')
        scrCanvas.width = 480
        scrCanvas.height = 256
        const scrCtx = scrCanvas.getContext('2d')
        if (scrCtx) drawScreen(scrCtx, customRef.current.accent)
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
        screen.position.set(0, 21.3, 1)
        groups.shim.add(screen)

        const backingGeo = new THREE.PlaneGeometry(28, 17)
        const backing = new THREE.Mesh(
          backingGeo,
          new THREE.MeshBasicMaterial({ color: 0x05070d, toneMapped: false })
        )
        backing.rotateX(-Math.PI / 2)
        backing.position.set(0, 21.0, 1)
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
          renderer, scene, camera, controls, groups, mats,
          scrCtx: scrCtx as CanvasRenderingContext2D,
          scrTex, glow,
          zAxis: new THREE.Vector3(0, 0, 1),
          disposables,
        }

        // 拖拽开始即暂停自动旋转（照搬原页行为）；松手后让阻尼跑完
        const onStart = () => {
          if (autoRotateRef.current) setAutoRotate(false)
          wake(1600)
        }
        const onEnd = () => wake(1600)
        controls.addEventListener('start', onStart)
        controls.addEventListener('end', onEnd)
        removeStart = () => controls.removeEventListener('start', onStart)
        removeEnd = () => controls.removeEventListener('end', onEnd)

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
      document.removeEventListener('visibilitychange', onVis)
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = 0
      }
      const t = threeRef.current
      if (t) {
        for (const d of t.disposables) d.dispose()
        threeRef.current = null
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

  /** 应用配色方案（0-5 预设 / 6 自定义）：换色 + 重绘屏幕 + 辉光，全部即时生效 */
  const applyScheme = (idx: number) => {
    const t = threeRef.current
    setScheme(idx)
    if (!t) return

    let colors: { cover: string; face: string; base: string; accent: string }
    if (idx === CUSTOM_INDEX) {
      if (!customDirtyRef.current && schemeRef.current !== CUSTOM_INDEX && SCHEMES[schemeRef.current]) {
        const ps = SCHEMES[schemeRef.current]
        customRef.current = { cover: ps.cover[1], face: ps.face[1], base: ps.base[1], accent: ps.accent }
        setCustom(customRef.current)
      }
      colors = customRef.current
    } else {
      const s = SCHEMES[idx]
      colors = { cover: s.cover[1], face: s.face[1], base: s.base[1], accent: s.accent }
    }

    t.mats.cover.color.set(colors.cover)
    t.mats.shim.color.set(colors.face)
    t.mats.base.color.set(colors.base)
    drawScreen(t.scrCtx, colors.accent)
    t.scrTex.needsUpdate = true
    t.glow.color.set(colors.accent)
    apiRef.current?.wake(400)
  }

  const onCustomPart = (part: 'cover' | 'face' | 'base' | 'accent', value: string) => {
    customDirtyRef.current = true
    const next = { ...customRef.current, [part]: value }
    customRef.current = next
    setCustom(next)
    if (schemeRef.current === CUSTOM_INDEX) {
      const t = threeRef.current
      if (t) {
        if (part === 'cover') t.mats.cover.color.set(value)
        else if (part === 'face') t.mats.shim.color.set(value)
        else if (part === 'base') t.mats.base.color.set(value)
        else {
          drawScreen(t.scrCtx, value)
          t.scrTex.needsUpdate = true
          t.glow.color.set(value)
        }
        apiRef.current?.wake(400)
      }
    }
  }

  const toggleExplode = () => setExplode((v) => !v)
  const toggleRotate = () => setAutoRotate((v) => !v)

  const rotateBy = (angle: number) => {
    const t = threeRef.current
    if (!t) return
    const off = t.camera.position.clone().sub(t.controls.target).applyAxisAngle(t.zAxis, angle)
    t.camera.position.copy(t.controls.target).add(off)
    idleUntilRef.current = Math.max(idleUntilRef.current, performance.now() + 900)
    if (!rafRef.current && inViewRef.current && !document.hidden) {
      rafRef.current = requestAnimationFrame(() => {
        rafRef.current = 0
        t.controls.update()
        t.renderer.render(t.scene, t.camera)
      })
    }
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
          拖拽旋转 · 滚轮缩放
        </span>
      </div>

      <p className="border-t border-border bg-card/70 px-4 py-2 text-xs text-muted-foreground">{tag}</p>
    </div>
  )
}
