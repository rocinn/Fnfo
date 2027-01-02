import { Link } from 'react-router'
import { Package, MonitorDown, CircuitBoard, Tag, FileTerminal, FlaskConical, ArrowUpRight, Printer, Palette, Layers } from 'lucide-react'
import { useReveal } from '@/hooks/useReveal'
import { APP_VERSION, FW_VERSION, STL_VERSION, RELEASES_URL, STL_RELEASES_URL, REPO_URL, MAKERWORLD_URL } from '@/config'

const ARTIFACTS = [
  {
    icon: Package,
    name: 'fnOS 应用（fpk）',
    version: `v${APP_VERSION}`,
    tag: 'fpk-v' + APP_VERSION,
    desc: '应用中心一键安装：串口 / 蓝牙双通道推送 + 内置状态页（含背光控制）+ 蓝牙环境一键修复。',
    href: RELEASES_URL,
    primary: true,
  },
  {
    icon: MonitorDown,
    name: 'Windows 客户端（exe）',
    version: `v${APP_VERSION}`,
    tag: 'exe-v' + APP_VERSION,
    desc: 'PC 桌面同款功能：PyInstaller 打包，双击运行，含原生窗口状态页与背光开关/亮度滑块。',
    href: RELEASES_URL,
    primary: true,
  },
  {
    icon: CircuitBoard,
    name: 'ESP32 固件（BIN）',
    version: `v${FW_VERSION}`,
    tag: 'bin-v' + FW_VERSION,
    desc: 'fnfo20 主固件：串口 + 蓝牙双通道，支持 GPIO3 PWM 背光调光；含 merged BIN 与 SHA256。',
    href: RELEASES_URL,
    primary: true,
  },
  {
    icon: Printer,
    name: '外壳 STL + 3MF 打印包',
    version: `v${STL_VERSION}`,
    tag: 'stl-v' + STL_VERSION,
    desc: 'A–F 七款单色三件套 + R1/R2/R3 Ergo 斜屏三款 STL 与分色 3MF + Pro Mini 24mm 坑底板 + AMS 分件 ZIP。',
    href: STL_RELEASES_URL,
    primary: true,
  },
]

const EXTRAS: { icon: typeof Palette; name: string; desc: string; href: string; download?: boolean }[] = [
  {
    icon: Layers,
    name: 'Pro Mini 专用底板单独下载（小 zip）',
    desc: '换用 ESP32-C3 Pro Mini（板身 18×24 mm）？上盖/前面板与固件通用，只需打印这块 18.4×24.0 mm 坑底板（含 SCAD 与说明，已试装验证）。',
    href: '/downloads/fnfo-pro-mini-base-24mm.zip',
    download: true,
  },
  {
    icon: Palette,
    name: 'MakerWorld 一键打印',
    desc: '外壳已上架 MakerWorld：AMS 多色 / 单色打印配置开箱即打，免手动组装 STL。',
    href: MAKERWORLD_URL,
  },
  {
    icon: FileTerminal,
    name: 'systemd 独立桥接',
    desc: '不想装应用中心？fnos_bridge.py 直读 /proc、/sys，systemd 常驻开机自启。',
    href: `${REPO_URL}/tree/main/source_data_app/bridge`,
  },
  {
    icon: FlaskConical,
    name: 'PC 模拟数据源',
    desc: 'fnos_sim.py 串口推送随机数据，没有 NAS 也能先点亮屏幕调试验证。',
    href: `${REPO_URL}/tree/main/source_data_app/bridge`,
  },
]

export default function Download() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section id="download" className="scroll-mt-14 bg-card/50">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">下载与部署</h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          推送标签即自动构建并发布到 GitHub Release，无需任何额外配置。
        </p>

        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {ARTIFACTS.map((a) => (
            <li
              key={a.name}
              className="flex flex-col rounded-xl border border-border bg-card p-5 shadow-fluent-card transition-shadow duration-200 hover:shadow-fluent-raise"
            >
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-md bg-accent text-accent-foreground">
                  <a.icon className="h-5 w-5" aria-hidden />
                </span>
                <h3 className="text-sm font-semibold">{a.name}</h3>
                <span className="ml-auto rounded-full bg-accent px-2 py-0.5 font-mono-num text-[11px] font-semibold text-accent-foreground">
                  {a.version}
                </span>
              </div>
              <p className="mt-2.5 flex-1 text-xs leading-relaxed text-muted-foreground">{a.desc}</p>
              <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
                <span className="flex items-center gap-1 font-mono-num text-[11px] text-muted-foreground">
                  <Tag className="h-3 w-3" aria-hidden />
                  {a.tag}
                </span>
                <div className="flex items-center gap-1.5">
                  {a.tag.startsWith('bin-') && (
                    <Link
                      to="/#flash"
                      className="inline-flex h-8 items-center rounded-md bg-accent px-2.5 text-xs font-medium text-accent-foreground transition-colors hover:bg-accent/70"
                    >
                      网页刷机
                    </Link>
                  )}
                  <a
                    href={a.href}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-8 items-center gap-1 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground transition-all hover:bg-accent-foreground active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                  >
                    前往 Releases
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
                  </a>
                </div>
              </div>
            </li>
          ))}
        </ul>

        <ul className="mt-4 grid gap-4 sm:grid-cols-2">
          {EXTRAS.map((e) => (
            <li key={e.name}>
              <a
                href={e.href}
                target="_blank"
                rel="noreferrer"
                download={e.download || undefined}
                className="flex h-full items-start gap-3 rounded-xl border border-dashed border-border bg-background/60 p-4 transition-colors hover:border-muted-foreground/50 hover:bg-secondary/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <e.icon className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
                <span>
                  <span className="block text-sm font-medium">{e.name}</span>
                  <span className="mt-1 block text-xs leading-relaxed text-muted-foreground">{e.desc}</span>
                </span>
              </a>
            </li>
          ))}
        </ul>

        <p className="mt-6 rounded-xl border border-border bg-card px-4 py-3 text-xs leading-relaxed text-muted-foreground shadow-fluent-card">
          版本策略：fpk 与 exe 共用版本号（当前 v{APP_VERSION}），固件独立演进（当前 v{FW_VERSION}），
          外壳 STL 独立版本（当前 v{STL_VERSION}，推送 stl 标签自动打包单色 STL + 多色 3MF 工程 ZIP 发布）。
          向仓库推送 <code className="font-mono-num">fpk-v&lt;版本&gt;</code>、
          <code className="font-mono-num">exe-v&lt;版本&gt;</code>、
          <code className="font-mono-num">bin-v&lt;固件版本&gt;</code>、
          <code className="font-mono-num">stl-v&lt;STL版本&gt;</code> 标签，GitHub Actions 自动构建发布；
          fpk 标签与 manifest 版本不符时 CI 直接失败。
        </p>
      </div>
    </section>
  )
}
