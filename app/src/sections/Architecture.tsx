import { MonitorSmartphone, Usb, Bluetooth, Cpu, MonitorDot, ArrowRight } from 'lucide-react'
import { useReveal } from '@/hooks/useReveal'

const STEPS = [
  {
    icon: MonitorSmartphone,
    title: '数据源设备',
    desc: 'fnOS NAS 或 Windows PC，直读 /proc、/sys 与系统接口采集状态',
    tag: '零依赖采集',
  },
  {
    icon: Usb,
    title: 'USB 串口 · 115200',
    desc: '每秒一行 JSON 明文推送，即插即用；同一端口给小屏供电',
    tag: '主通道',
  },
  {
    icon: Bluetooth,
    title: '蓝牙 BLE 加密',
    desc: 'protocomm Security 1：X25519 密钥协商 + PoP + AES-CTR 加密',
    tag: '备用通道',
  },
  {
    icon: Cpu,
    title: 'ESP32-C3 Super Mini',
    desc: '双通道优先级仲裁，高优先级断流 3 秒自动接管',
    tag: '故障转移',
  },
  {
    icon: MonitorDot,
    title: '0.96″ 彩屏',
    desc: 'ST7735S 160×80 彩色 TFT，SPI 驱动；BLK 接 GPIO3 支持 PWM 背光调光',
    tag: '抬眼即见',
  },
]

export default function Architecture() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section aria-label="工作原理" className="border-t border-border bg-card/50">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-7 sm:px-6">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">一条数据线的事</h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          从系统状态到屏幕像素只有两级：数据源每秒推送一行 JSON，ESP32 解析后上屏。
          串口断了蓝牙顶上，屏幕永远有数。
        </p>

        <ol className="mt-8 grid gap-3 md:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr_auto_1fr] md:items-stretch">
          {STEPS.map((s, i) => (
            <li key={s.title} className="contents">
              <div className="flex flex-col rounded-xl border border-border bg-card p-4 shadow-fluent-card">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-accent text-accent-foreground">
                    <s.icon className="h-4 w-4" aria-hidden />
                  </span>
                  <span className="rounded-full bg-secondary px-2 py-0.5 text-[11px] text-muted-foreground">
                    {s.tag}
                  </span>
                </div>
                <h3 className="mt-3 text-sm font-semibold">{s.title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{s.desc}</p>
              </div>
              {i < STEPS.length - 1 && (
                <span className="hidden items-center text-muted-foreground/60 md:flex" aria-hidden>
                  <ArrowRight className="h-4 w-4" />
                </span>
              )}
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
