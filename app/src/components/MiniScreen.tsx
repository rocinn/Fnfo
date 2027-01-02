import { useEffect, useRef, useState } from 'react'
import { Check } from 'lucide-react'
import { setUiType, useUiType, type UiType } from '@/lib/screenLayout'

/** 模拟设备状态：随机游走，贴近真实 NAS 负载曲线 */
interface SimState {
  ip: string
  name: string
  cpu: number
  mem: number
  cputemp: number | null
  uptime: number
  rx: number
  tx: number
  ts: number
}

type TftSimModule = typeof import('@/lib/tftSim')

const LAYOUT_OPTIONS: { id: UiType; num: string; label: string; shortLabel: string }[] = [
  { id: 'default', num: '1', label: '经典布局', shortLabel: '经典' },
  { id: 'card', num: '2', label: '分区卡片', shortLabel: '分区' },
  { id: 'bars', num: '3', label: '进度条卡片', shortLabel: '进度' },
  { id: 'dash', num: '4', label: '深色仪表盘', shortLabel: '仪表' },
  { id: 'eva', num: '5', label: 'EVA 参考布局', shortLabel: '紫绿参考' },
  { id: 'd1', num: '6', label: 'D1 蓝青电视 OSD', shortLabel: '蓝青电视' },
  { id: 'd2', num: '7', label: 'D2 粉色信号电平', shortLabel: '粉色电平' },
  { id: 'tiga', num: '8', label: 'F 红紫平直光条', shortLabel: '光之色带' },
  { id: 'r1', num: '9', label: 'R1 墨玉磁贴专属界面', shortLabel: '墨玉磁贴' },
  { id: 'r2', num: '10', label: 'R2 硬糖暖白专属界面', shortLabel: '硬糖暖白' },
  { id: 'r3', num: '11', label: 'R3 宣纸朱印专属界面', shortLabel: '宣纸朱印' },
]

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const drift = (v: number, step: number, lo: number, hi: number) =>
  clamp(v + (Math.random() - 0.5) * step, lo, hi)

function nextState(prev: SimState): SimState {
  return {
    ...prev,
    cpu: Math.round(drift(prev.cpu, 14, 2, 68)),
    mem: Math.round(drift(prev.mem, 4, 28, 62)),
    cputemp: Math.round(drift(prev.cputemp ?? 45, 2, 37, 55)),
    uptime: prev.uptime + 1,
    rx: Math.round(drift(prev.rx, 4000, 1200, 96000)),
    tx: Math.round(drift(prev.tx, 6000, 2000, 128000)),
    ts: Math.floor(Date.now() / 1000),
  }
}

const MAX_LINES = 6

/** 八款 160×80 像素级布局同屏平铺实时仿真 + 选中态（不用 Tab 切换）；选中项联动 3D 屏贴图与串口 JSON 流 */
export default function MiniScreen() {
  const [s, setS] = useState<SimState>(() => ({
    ip: '192.168.5.135',
    name: 'fnos',
    cpu: 33,
    mem: 32,
    cputemp: 45,
    uptime: 830379,
    rx: 7852,
    tx: 52400,
    ts: Math.floor(Date.now() / 1000),
  }))
  const uiType = useUiType()
  const [simReady, setSimReady] = useState(false)
  const [lines, setLines] = useState<string[]>([])
  const feedRef = useRef<HTMLDivElement | null>(null)
  const canvasRefs = useRef<Record<string, HTMLCanvasElement | null>>({})
  const simModRef = useRef<TftSimModule | null>(null)

  useEffect(() => {
    let alive = true
    import('@/lib/tftSim').then((m) => {
      m.preloadTftFonts()
      if (!alive) return
      simModRef.current = m
      setSimReady(true)
    })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    const timer = setInterval(() => {
      setS((prev) => {
        const next = nextState(prev)
        setLines((ls) =>
          [...ls,
            JSON.stringify({
              ip: next.ip,
              cpu: next.cpu,
              mem: next.mem,
              cputemp: next.cputemp,
              uptime: next.uptime,
              rx: next.rx,
              tx: next.tx,
              ts: next.ts,
              online: true,
              uiType,
              name: next.name,
            }),
          ].slice(-MAX_LINES)
        )
        return next
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [uiType])

  // 11 张卡片（编号 1–11）各自固定渲染自己的布局，同时刷新；点选只改选中高亮，不隐藏任何屏幕
  useEffect(() => {
    const m = simModRef.current
    if (!m || !simReady) return
    for (const opt of LAYOUT_OPTIONS) {
      const canvas = canvasRefs.current[opt.id]
      if (!canvas) continue
      m.drawTftFrameToCanvas(canvas, {
        ip: s.ip,
        name: s.name,
        uiType: opt.id,
        cpu: s.cpu,
        mem: s.mem,
        cputemp: s.cputemp,
        uptime: s.uptime,
        rx: s.rx,
        tx: s.tx,
        ts: s.ts,
        online: true,
      })
    }
  }, [s, simReady])

  useEffect(() => {
    const el = feedRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [lines])

  const currentOption = LAYOUT_OPTIONS.find((o) => o.id === uiType) ?? LAYOUT_OPTIONS[0]

  return (
    <div className="w-full">
      {/* 自适应宽度平铺：网格内放 1–11 号布局卡，按数字顺序排列；auto-fill 保证末行卡片与整行同宽不拉伸 */}
      <div
        className="grid gap-3"
        style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 120px), 1fr))' }}
        data-testid="layout-tiles"
        role="group"
        aria-label="屏幕界面布局平铺预览"
      >
        {LAYOUT_OPTIONS.map((opt) => {
          const active = uiType === opt.id
          return (
            <button
              key={opt.id}
              type="button"
              data-layout={opt.id}
              aria-pressed={active}
              aria-label={`布局 ${opt.num}（${opt.label}）`}
              onClick={() => setUiType(opt.id)}
              className={`rounded-xl border p-2 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                active
                  ? 'border-primary bg-card shadow-fluent-card ring-2 ring-primary/25'
                  : 'border-border bg-card/80 hover:border-primary/40 hover:bg-card'
              }`}
            >
              <span className="flex items-center justify-between gap-1 px-0.5 text-xs">
                <span className="flex items-center gap-1.5">
                  <span
                    className={`inline-flex h-5 w-5 items-center justify-center rounded font-semibold ${
                      active ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground'
                    }`}
                  >
                    {opt.num}
                  </span>
                </span>
                {active && (
                  <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-white" aria-hidden>
                    <Check className="h-3.5 w-3.5 stroke-[3]" />
                  </span>
                )}
              </span>
              <span className="mt-1.5 block overflow-hidden rounded-md border border-black/40 bg-[#141414] p-1">
                <canvas
                  ref={(el) => {
                    canvasRefs.current[opt.id] = el
                  }}
                  width={320}
                  height={160}
                  data-screen-canvas={opt.id}
                  className="block aspect-[2/1] w-full"
                  style={{ imageRendering: 'pixelated' }}
                  role="img"
                  aria-label={`布局 ${opt.num}（${opt.label}）实时像素屏`}
                />
              </span>
            </button>
          )
        })}

      </div>

      {/* 选中状态说明放在网格外，不占用布局卡片格位 */}
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg bg-secondary/50 px-3 py-1.5 text-xs text-muted-foreground">
        <span>
          当前选中：<strong className="font-semibold text-foreground">布局 {currentOption.num} · {currentOption.label}</strong>
        </span>
        <span>11 屏同屏 · 点击改选中 · 联动 3D 屏与串口流</span>
      </div>

      {/* 串口监视器：选中布局对应的 JSON 流 */}
      <div className="mt-3 rounded-xl border border-border bg-[#1b1e24] shadow-fluent-card">
        <div className="flex items-center gap-2 border-b border-white/10 px-3 py-1.5">
          <span className="h-2 w-2 rounded-full bg-[#107C41]" aria-hidden />
          <span className="text-xs text-[#9aa2af]">
            USB 串口 · 115200 · 布局 {currentOption.num} 每秒一行 JSON
          </span>
        </div>
        <div
          ref={feedRef}
          className="h-28 space-y-1 overflow-hidden scroll-smooth px-3 py-2 font-mono-num text-[11px] leading-relaxed"
          aria-live="off"
        >
          {lines.map((l, i) => (
            <p
              key={`${l}-${i}`}
              className="whitespace-nowrap text-[#7ee787]"
              style={{ opacity: 0.35 + (0.65 * (i + 1)) / lines.length }}
            >
              {l}
            </p>
          ))}
          <p className="text-[#7ee787]">
            <span className="inline-block h-3 w-2 translate-y-0.5 animate-pulse bg-[#7ee787]" aria-hidden />
          </p>
        </div>
      </div>
    </div>
  )
}
