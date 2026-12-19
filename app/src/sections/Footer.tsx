import { ExternalLink, Github } from 'lucide-react'
import { MAIN_DOC_URL, RELEASES_URL, REPO_URL, SITE_URL } from '@/config'

const LINKS = [
  { href: REPO_URL, label: 'GitHub 仓库' },
  { href: RELEASES_URL, label: 'Releases 下载' },
  { href: MAIN_DOC_URL, label: '接线与烧录文档' },
  { href: `${REPO_URL}/tree/main/esp32_screen/esp32c3_mini_0.96tft/case`, label: '外壳 STL 与打印指南' },
]

export default function Footer() {
  return (
    <footer className="border-t border-border bg-card/60">
      <div className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-12 sm:px-6 md:flex-row md:items-start md:justify-between">
        <div className="max-w-sm">
          <div className="flex items-center gap-2.5">
            <img src="/images/icon.png" alt="" className="h-8 w-8 rounded-md" />
            <span className="font-display text-lg font-semibold tracking-tight">Fnfo</span>
          </div>
          <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
            NAS / PC 状态小屏整体方案：ESP32-C3 + 0.96″ 彩屏，串口 / 蓝牙双通道，
            每秒一行 JSON。开源、零账号、零云服务。
          </p>
          <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
            <Github className="h-3.5 w-3.5" aria-hidden />
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="transition-colors hover:text-foreground"
            >
              github.com/rocinn/Fnfo
            </a>
          </p>
        </div>

        <nav aria-label="页脚导航">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">资源</h2>
          <ul className="mt-3 space-y-2.5">
            {LINKS.map((l) => (
              <li key={l.href}>
                <a
                  href={l.href}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-sm text-foreground/80 transition-colors hover:text-foreground"
                >
                  {l.label}
                  <ExternalLink className="h-3 w-3 text-muted-foreground" aria-hidden />
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </div>

      <div className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-4 text-xs text-muted-foreground sm:px-6">
          <span>© 2026 Fnfo · 设计与固件同源，欢迎复刻</span>
          <a href={SITE_URL} className="ml-auto transition-colors hover:text-foreground">
            {SITE_URL.replace('https://', '')}
          </a>
        </div>
      </div>
    </footer>
  )
}
