import {
  Usb,
  Bluetooth,
  FileJson,
  Cpu,
  Package,
  ShieldCheck,
  Languages,
  Printer,
  Lightbulb,
} from 'lucide-react'
import { useReveal } from '@/hooks/useReveal'

const FEATURES = [
  {
    icon: Usb,
    title: 'USB 串口即插即用',
    desc: '115200 波特率每秒一行 JSON，无需配置网络；数据线同时给小屏供电，桌面只多一根线。',
  },
  {
    icon: Bluetooth,
    title: '蓝牙 BLE 加密通道',
    desc: '无线场景走乐鑫 protocomm Security 1：X25519 密钥协商、PoP 验证码、AES-CTR 负载加密。',
  },
  {
    icon: Cpu,
    title: '零依赖状态采集',
    desc: '直读 Linux /proc、/sys 与 Windows 系统接口，不装额外探针、不走 NAS API、不需要账号。',
  },
  {
    icon: Package,
    title: '三端数据源',
    desc: 'fnOS 应用中心 fpk 一键安装、Windows 客户端 exe 双击运行、独立桥接脚本 systemd 常驻。',
  },
  {
    icon: ShieldCheck,
    title: '双通道故障转移',
    desc: '串口优先、蓝牙次之；高优先级通道断流 3 秒，低优先级自动接管，拔线也不黑屏。',
  },
  {
    icon: Languages,
    title: '中文界面',
    desc: 'U8g2 中文字库加持，设备名、提示全中文；无数据时播放像素机器人等待动画，断连也可爱。',
  },
  {
    icon: FileJson,
    title: '开放 JSON 协议',
    desc: 'ip / cpu / mem / cputemp / uptime / rx / tx 等字段每秒一帧，字段可扩展，便于自行接入。',
  },
  {
    icon: Printer,
    title: '3D 打印外壳',
    desc: 'OpenSCAD 参数化三件套（盖子 / 底板 / 前面板），STL 直接打印，附 360° 配色预览。装配螺丝：屏幕 M2×3 沉头（头径 4）×4、外壳 M2×8 自攻 ×6。',
  },
  {
    icon: Lightbulb,
    title: '背光开关与 PWM 调光',
    desc: '屏幕 BLK 改接开发板丝印 3（GPIO3），即可在状态页「屏幕背光」开关并调亮度，自动跟随当前串口或蓝牙推送通道（串口调光需应用 2.4.12+ / 固件 2.3.17+，蓝牙调光需应用 2.4.13+ / 固件 2.3.18+）。',
  },
]

export default function Features() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section id="features" className="scroll-mt-14">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">
          小屏幕，全套工程
        </h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          从数据采集、加密传输到固件解析、外壳装配，每个环节都已在仓库里做成可复现的方案。
        </p>

        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <li
              key={f.title}
              className="rounded-xl border border-border bg-card p-5 shadow-fluent-card transition-shadow duration-200 hover:shadow-fluent-raise"
            >
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                <f.icon className="h-5 w-5" aria-hidden />
              </span>
              <h3 className="mt-4 text-sm font-semibold">{f.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{f.desc}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
