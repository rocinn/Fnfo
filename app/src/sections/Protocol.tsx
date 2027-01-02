import { Lock, Usb, Bluetooth, ListTree } from 'lucide-react'
import { useReveal } from '@/hooks/useReveal'
import { MAIN_DOC_URL } from '@/config'

const CHANNELS = [
  {
    icon: Usb,
    title: 'USB 串口通道（明文）',
    desc: '物理直连即信任边界：数据线插在 NAS 自己的 USB 口上，115200 波特率明文传输，无需配对。',
  },
  {
    icon: Bluetooth,
    title: '蓝牙 BLE 通道（加密）',
    desc: '乐鑫 protocomm Security 1 会话：X25519 椭圆曲线密钥协商、PoP 所有权验证码、AES-CTR 负载加密。加密实现随 fnOS 应用离线分发。',
  },
  {
    icon: ListTree,
    title: '优先级与故障转移',
    desc: '固件按 串口(0) > 蓝牙(1) 仲裁：高优先级通道 3 秒内有数据即活跃并忽略低优先级；断流 3 秒后低优先级自动接管。',
  },
]

const FIELDS: { name: string; desc: string; src: string }[] = [
  { name: 'ip', desc: '局域网 IP', src: 'UDP 路由探测' },
  { name: 'cpu', desc: 'CPU 使用率 %（1 秒均值）', src: '/proc/stat 双采样差值' },
  { name: 'mem', desc: '内存使用率 %', src: '/proc/meminfo' },
  { name: 'cputemp', desc: 'CPU 温度 °C（无传感器为 null）', src: '/sys/class/thermal' },
  { name: 'uptime', desc: '运行秒数', src: '/proc/uptime' },
  { name: 'rx / tx', desc: '全网卡上下行速率 B/s', src: '/proc/net/dev 差值' },
  { name: 'ts', desc: '发送时刻 Unix 时间戳', src: 'time.time()' },
  { name: 'online', desc: '桥存活标志（异常时 false）', src: '固定 true' },
  { name: 'uiType', desc: '显示样式：default / card / bars / dash / eva（界面 5）/ d1（界面 6）/ d2（界面 7）/ tiga（界面 8）', src: '推送到固件' },
  { name: 'name', desc: '设备名称（截断 20 字符）', src: 'socket.gethostname()' },
  { name: 'colors', desc: '可选 DIY 配色（当前 uiType 的 #RRGGBB 覆盖键值）', src: '状态页配色设置' },
]

export default function Protocol() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section id="protocol" className="scroll-mt-14">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">
          加密与开放协议
        </h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          有线求省心，无线求安心：两条通道一套协议，字段全部公开，想自己接入也很轻松。
        </p>

        <div className="mt-10 grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <div className="min-w-0 space-y-4">
            {CHANNELS.map((c) => (
              <div key={c.title} className="rounded-xl border border-border bg-card p-5 shadow-fluent-card">
                <div className="flex items-center gap-2.5">
                  <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                    <c.icon className="h-5 w-5" aria-hidden />
                  </span>
                  <h3 className="text-sm font-semibold">{c.title}</h3>
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-muted-foreground">{c.desc}</p>
              </div>
            ))}

            <div className="rounded-xl border border-border bg-[#1b1e24] p-4 shadow-fluent-card">
              <p className="flex items-center gap-1.5 text-xs text-[#9aa2af]">
                <Lock className="h-3.5 w-3.5" aria-hidden />
                串口诊断命令（每行一条 JSON，115200）
              </p>
              <pre className="mt-2 overflow-x-auto font-mono-num text-xs leading-relaxed text-[#7ee787]">
{`{"cmd":"status"} → 固件版本 / 通道状态 / heap / 背光
{"cmd":"screenshot"} → 回传真机 160×80 屏幕像素
{"cmd":"backlight","on":true,"level":80} → 背光开关与亮度（2.3.18 起 BLE fnfo-push 同命令支持）`}
              </pre>
            </div>
          </div>

          <div className="min-w-0 overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card">
            <div className="border-b border-border px-5 py-3">
              <h3 className="text-sm font-semibold">数据协议字段（每秒一行 JSON）</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-secondary/60 text-muted-foreground">
                    <th scope="col" className="px-5 py-2 font-medium">字段</th>
                    <th scope="col" className="px-5 py-2 font-medium">含义</th>
                    <th scope="col" className="px-5 py-2 font-medium">来源</th>
                  </tr>
                </thead>
                <tbody>
                  {FIELDS.map((f) => (
                    <tr key={f.name} className="border-b border-border last:border-0">
                      <td className="whitespace-nowrap px-5 py-2.5 font-mono-num font-semibold text-accent-foreground">
                        {f.name}
                      </td>
                      <td className="px-5 py-2.5 text-foreground/90">{f.desc}</td>
                      <td className="whitespace-nowrap px-5 py-2.5 text-muted-foreground">{f.src}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="border-t border-border px-5 py-3 text-xs text-muted-foreground">
              完整协议与屏幕布局定义见{' '}
              <a
                href={MAIN_DOC_URL}
                target="_blank"
                rel="noreferrer"
                className="text-accent-foreground underline decoration-border underline-offset-2 transition-colors hover:decoration-accent-foreground"
              >
                仓库 README 第 3、4 节
              </a>
              。
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
