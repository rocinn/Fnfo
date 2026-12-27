import { ArrowDownToLine, Github } from 'lucide-react'
import MiniScreen from '@/components/MiniScreen'
import { useReveal } from '@/hooks/useReveal'
import { APP_VERSION, RELEASES_URL, REPO_URL } from '@/config'

export default function Hero() {
  const leftRef = useReveal<HTMLDivElement>()
  const rightRef = useReveal<HTMLDivElement>()

  return (
    <section id="top" className="relative overflow-hidden pt-7">
      {/* 背景：Fluent 蓝柔光 + 细网格 */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage:
            'radial-gradient(56rem 28rem at 78% -10%, rgba(15,108,189,0.12), transparent 60%), radial-gradient(40rem 24rem at -10% 100%, rgba(15,108,189,0.07), transparent 60%)',
        }}
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-40"
        style={{
          backgroundImage: 'radial-gradient(rgba(36,36,36,0.12) 1px, transparent 1px)',
          backgroundSize: '28px 28px',
          maskImage: 'linear-gradient(to bottom, black, transparent 70%)',
          WebkitMaskImage: 'linear-gradient(to bottom, black, transparent 70%)',
        }}
      />

      <div className="relative mx-auto grid max-w-[1600px] grid-cols-1 items-center gap-10 px-4 pb-10 pt-7 sm:px-6 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:gap-10 lg:pb-14 lg:pt-12">
        <div ref={leftRef} className="reveal min-w-0">
          <p className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-muted-foreground shadow-fluent-card">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-primary" aria-hidden />
            开源硬件方案 · ESP32-C3 + 0.96″ 彩屏 · 应用 v{APP_VERSION}
          </p>

          <h1 className="mt-6 font-display text-4xl font-semibold leading-[1.15] tracking-tight sm:text-5xl lg:text-[3.4rem]">
            NAS 的状态，
            <br />
            抬眼即见。
          </h1>

          <p className="mt-6 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
            把 fnOS NAS 或 Windows PC 的实时状态——IP、CPU、内存、温度、运行时间——每秒一行 JSON，
            经 USB 串口或蓝牙 BLE 加密推给 ESP32 小屏。数据源直读系统接口，零依赖、零账号、
            不走 NAS API；断线自动转移，插上就能用。
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <a
              href={RELEASES_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-11 items-center gap-2 rounded-md bg-primary px-5 text-base font-medium text-primary-foreground shadow-[0_1px_3px_rgba(0,0,0,0.25)] transition-all hover:bg-accent-foreground active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            >
              <ArrowDownToLine className="h-5 w-5" aria-hidden />
              下载最新版 v{APP_VERSION}
            </a>
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-11 items-center gap-2 rounded-md border border-border bg-card px-5 text-base font-medium shadow-fluent-card transition-colors hover:bg-secondary active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            >
              <Github className="h-5 w-5" aria-hidden />
              在 GitHub 查看源码
            </a>
          </div>

          <dl className="mt-10 grid max-w-md grid-cols-3 gap-4 border-t border-border pt-6">
            {[
              { k: '1 秒', v: '状态刷新节拍' },
              { k: '2 通道', v: '串口 + 蓝牙加密' },
              { k: '0', v: '账号 / 云服务 / NAS API' },
            ].map((s) => (
              <div key={s.v}>
                <dt className="font-mono-num text-xl font-semibold text-primary sm:text-2xl">{s.k}</dt>
                <dd className="mt-1 text-xs leading-snug text-muted-foreground sm:text-sm">{s.v}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div ref={rightRef} className="reveal w-full min-w-0">
          <MiniScreen />
          <p className="mt-3 text-center text-xs text-muted-foreground">
            像素级仿真：自适应宽度平铺同屏实时渲染（160×80 真机字库点阵，含 E 参考布局与 D1/D2/F 主题布局，不用 Tab 切换），点选高亮项联动下方 3D 屏幕与串口流
          </p>
        </div>
      </div>
    </section>
  )
}
