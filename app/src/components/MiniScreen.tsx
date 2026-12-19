import { useEffect, useRef, useState } from 'react'

/** 模拟设备状态：随机游走，贴近真实 NAS 负载曲线 */
interface SimState {
  ip: string
  name: string
  cpu: number
  mem: number
  cputemp: number
  uptime: number
  rx: number
  tx: number
  ts: number
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const drift = (v: number, step: number, lo: number, hi: number) =>
  clamp(v + (Math.random() - 0.5) * step, lo, hi)

function nextState(prev: SimState): SimState {
  return {
    ...prev,
    cpu: Math.round(drift(prev.cpu, 14, 2, 68)),
    mem: Math.round(drift(prev.mem, 4, 28, 62)),
    cputemp: Math.round(drift(prev.cputemp, 2, 37, 55)),
    uptime: prev.uptime + 1,
    rx: Math.round(drift(prev.rx, 4000, 1200, 96000)),
    tx: Math.round(drift(prev.tx, 6000, 2000, 128000)),
    ts: Math.floor(Date.now() / 1000),
  }
}

function fmtUptime(sec: number) {
  const d = Math.floor(sec / 86400)
  const h = Math.floor((sec % 86400) / 3600)
  return d > 0 ? `${d}天${h}时` : `${h}小时`
}

const MAX_LINES = 6

/** 160×80 TFT 实时仿真 + 串口 JSON 流，每秒一拍 */
export default function MiniScreen() {
  const [s, setS] = useState<SimState>(() => ({
    ip: '192.168.5.135',
    name: 'fnos',
    cpu: 5,
    mem: 16,
    cputemp: 43,
    uptime: 830379,
    rx: 7852,
    tx: 42560,
    ts: Math.floor(Date.now() / 1000),
  }))
  const [lines, setLines] = useState<string[]>([])
  const feedRef = useRef<HTMLDivElement | null>(null)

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
              uiType: 'card',
              name: next.name,
            }),
          ].slice(-MAX_LINES)
        )
        return next
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const el = feedRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [lines])

  const rows: { label: string; value: number; color: string }[] = [
    { label: 'CPU', value: s.cpu, color: '#107C41' },
    { label: '内存', value: s.mem, color: '#0F6CBD' },
  ]

  return (
    <div className="mx-auto w-full max-w-[420px]">
      {/* 小屏本体：2:1 比例仿真 160×80 */}
      <div className="rounded-xl bg-[#2b2b2b] p-3 shadow-fluent-window sm:p-4">
        <div className="overflow-hidden rounded-md border border-black/40 bg-[#1b1e24]">
          {/* 顶栏：IP 蓝条 */}
          <div className="flex h-[15%] min-h-8 items-center justify-center bg-[#0F6CBD]">
            <span className="font-mono-num text-sm font-semibold tracking-wide text-white sm:text-base">
              {s.ip}
            </span>
          </div>
          {/* 卡片区：CPU / 内存 */}
          <div className="space-y-1.5 bg-[#f5f5f5] px-3 py-2.5">
            {rows.map((r) => (
              <div key={r.label} className="flex items-center gap-2">
                <span className="w-9 shrink-0 text-xs text-[#616161]">{r.label}</span>
                <div className="h-2.5 flex-1 overflow-hidden rounded-sm bg-[#e0e0e0]">
                  <div
                    className="h-full rounded-sm transition-[width] duration-500 ease-out"
                    style={{ width: `${r.value}%`, backgroundColor: r.color }}
                  />
                </div>
                <span
                  className="w-10 shrink-0 text-right font-mono-num text-xs font-semibold"
                  style={{ color: r.color }}
                >
                  {r.value}%
                </span>
              </div>
            ))}
            <div className="flex items-center justify-between pt-0.5 text-[11px] text-[#757575]">
              <span>
                温度 <span className="font-mono-num font-semibold text-[#424242]">{s.cputemp}°C</span>
              </span>
              <span>
                ↓<span className="font-mono-num font-semibold text-[#424242]"> {(s.rx / 1024).toFixed(1)}K</span>
                {' · '}↑<span className="font-mono-num font-semibold text-[#424242]"> {(s.tx / 1024).toFixed(1)}K</span>
                {' B/s'}
              </span>
            </div>
          </div>
          {/* 页脚：名称 + 运行时间 */}
          <div className="flex h-[15%] min-h-7 items-center justify-between bg-[#3b3b3b] px-3">
            <span className="text-xs text-[#d0d0d0]">{s.name}</span>
            <span className="font-mono-num text-xs text-[#d0d0d0]">{fmtUptime(s.uptime)}</span>
          </div>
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
