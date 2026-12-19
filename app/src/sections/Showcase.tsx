import CaseViewer from '@/components/CaseViewer'
import { useReveal } from '@/hooks/useReveal'

const PHOTOS = [
  { src: '/images/board.webp', alt: 'ESP32-C3 Super Mini 开发板', caption: 'ESP32-C3 Super Mini · 原生 USB + BLE' },
  { src: '/images/screen.webp', alt: '0.96 寸 ST7735S 彩色 TFT 屏幕', caption: '0.96″ ST7735S 彩屏 · 160×80 · SPI' },
  { src: '/images/assembly_front.png', alt: '外壳三件套装配正面渲染图', caption: '外壳三件套 · OpenSCAD 参数化设计（正面装配）' },
]

export default function Showcase() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section id="showcase" className="scroll-mt-14 bg-card/50">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">实物与外壳</h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          巴掌大的开发板加一块拇指大的彩屏，装进打印外壳就是桌面常驻的状态仪表。
        </p>

        <div className="mt-10 grid gap-4 sm:grid-cols-3">
          {PHOTOS.map((p) => (
            <figure
              key={p.src}
              className="overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card"
            >
              <div className="flex h-52 items-center justify-center bg-[#f7f8fa] p-4">
                <img
                  src={p.src}
                  alt={p.alt}
                  loading="lazy"
                  className="max-h-full max-w-full object-contain"
                />
              </div>
              <figcaption className="border-t border-border px-4 py-2.5 text-xs text-muted-foreground">
                {p.caption}
              </figcaption>
            </figure>
          ))}
        </div>

        <div className="mt-4">
          <CaseViewer />
          <p className="mt-3 text-center text-xs text-muted-foreground">
            交互式 3D：几何数据来自仓库 STL，低功耗渲染，离屏自动暂停
          </p>
        </div>

        <figure className="mt-4 overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card">
          <div className="flex items-center justify-center bg-[#f7f8fa] p-4">
            <img
              src="/images/variants_comparison.png"
              alt="外壳三款配色方案对比渲染图"
              loading="lazy"
              className="max-h-64 max-w-full object-contain"
            />
          </div>
          <figcaption className="border-t border-border px-4 py-2.5 text-xs text-muted-foreground">
            A 极简框架 / B 全包 / C 复古 三款外壳配色方案对比（仓库 case/variants）
          </figcaption>
        </figure>
      </div>
    </section>
  )
}
