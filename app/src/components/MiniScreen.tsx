import { useEffect, useRef, useState } from 'react'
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

const LAYOUT_OPTIONS: { id: UiType; num: string; label: string }[] = [
  { id: 'default', num: '1', label: '经典布局' },
  { id: 'card', num: '2', label: '分区卡片' },
  { id: 'bars', num: '3', label: '进度条卡片' },
  { id: 'dash', num: '4', label: '深色仪表盘' },
  { id: 'eva', num: '5', label: 'EVA 参考布局' },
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

/** 160×80 TFT 像素级仿真（与固件同字库点阵、同绘制逻辑，实机逐像素一致）+ 串口 JSON 流 */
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
  const screenRef = useRef<HTMLCanvasElement | null>(null)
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

  useEffect(() => {
    const canvas = screenRef.current
    const m = simModRef.current
    if (!canvas || !m || !simReady) return
    m.drawTftFrameToCanvas(canvas, {
      ip: s.ip,
      name: s.name,
      uiType,
      cpu: s.cpu,
      mem: s.mem,
      cputemp: s.cputemp,
      uptime: s.uptime,
      rx: s.rx,
      tx: s.tx,
      ts: s.ts,
      online: true,
    })
  }, [s, uiType, simReady])

  useEffect(() => {
    const el = feedRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [lines])

  return (
    <div className="mx-auto w-full max-w-[420px]">
      {/* 布局切换：与固件 uiType 一一对应 */}
      <div className="mb-3 grid grid-cols-5 gap-1.5" role="group" aria-label="屏幕界面布局">
        {LAYOUT_OPTIONS.map((opt) => {
          const active = uiType === opt.id
          return (
            <button
              key={opt.id}
              type="button"
              aria-pressed={active}
              aria-label={`布局 ${opt.num}（${opt.label}）`}
              title={opt.label}
              onClick={() => setUiType(opt.id)}
              className={`h-8 cursor-pointer rounded-md border text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                active
                  ? 'border-primary bg-primary text-primary-foreground shadow-sm'
                  : 'border-border bg-card text-foreground hover:bg-secondary'
              }`}
            >
              {opt.num}
            </button>
          )
        })}
      </div>

      {/* 小屏本体：160×80 像素缓冲经最近邻放大显示，与实机逐像素一致 */}
      <div className="rounded-xl bg-[#2b2b2b] p-3 shadow-fluent-window sm:p-4">
        <div className="overflow-hidden rounded-md border border-black/40 bg-[#000000]">
          <canvas
            ref={screenRef}
            width={640}
            height={320}
            className="block aspect-[2/1] w-full"
            style={{ imageRendering: 'pixelated' }}
            role="img"
            aria-label={`160×80 像素级屏幕仿真（当前布局 ${uiType}）`}
          />
        </div>
      </div>

      {/* 串口监视器：JSON 流 */}
      <div className="mt-3 rounded-xl border border-border bg-[#1b1e24] shadow-fluent-card">
        <div className="flex items-center gap-2 border-b border-white/10 px-3 py-1.5">
          <span className="h-2 w-2 rounded-full bg-[#107C41]" aria-hidden />
          <span className="text-xs text-[#9aa2af]">USB 串口 · 115200 · 每秒一行 JSON</span>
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
