import { useState } from 'react'
import CaseViewer from '@/components/CaseViewer'
import Lightbox, { type LightboxPhoto } from '@/components/Lightbox'
import { useReveal } from '@/hooks/useReveal'
import type { CaseVariantKey } from '@/lib/caseVariantsData'
import { BOARD_OPTIONS, type BoardKey } from '@/lib/boardOptions'

const SCREEN_PHOTO: LightboxPhoto = { src: '/images/screen.webp', alt: '0.96 寸 ST7735S 彩色 TFT 屏幕', caption: '0.96″ ST7735S 彩屏 · 160×80 · SPI' }

function boardPhotos(board: BoardKey): LightboxPhoto[] {
  const boardPhoto: LightboxPhoto = board === 'pro_mini'
    ? { src: '/images/board_pro_mini.webp', alt: 'ESP32-C3 Pro Mini 开发板正反面', caption: 'ESP32-C3 Pro Mini · 原生 USB + BLE' }
    : { src: '/images/board.webp', alt: 'ESP32-C3 Super Mini 开发板', caption: 'ESP32-C3 Super Mini · 原生 USB + BLE' }
  return [boardPhoto, SCREEN_PHOTO]
}

const VARIANTS: { key: CaseVariantKey; name: string; desc: string; img: string }[] = [
  { key: 'A', name: '极简框架', desc: '纯平圆角前面板 + 四角沉孔，干净利落', img: '/images/variant_A.webp' },
  { key: 'B', name: '全包', desc: '下沉式圆角屏框 + 浅雕 Fnfo，正面更有层次', img: '/images/variant_B.webp' },
  { key: 'C', name: '复古', desc: '凸起复古屏框 + 7 道前置格栅，家电感强', img: '/images/variant_C.webp' },
  { key: 'D1', name: '内嵌小电视', desc: '内嵌 V 天线 + 圆角电视饰圈（配界面 6 蓝青 OSD 屏）', img: '/images/variant_D1.webp' },
  { key: 'D2', name: '外伸小电视', desc: '顶边外伸短粗 V 天线（配界面 7 品牌粉电平屏）', img: '/images/variant_D2.webp' },
  { key: 'E', name: '紫绿撞色', desc: '紫罗兰面板 + 翠绿块、浅灰侧条与对角橙点（配界面 5 唯一参考屏）', img: '/images/variant_E.webp' },
  { key: 'F', name: '光之色带', desc: '红紫平行折线 + 一点蓝，银底留白的迪迦色彩印象（配界面 8 光之色带屏）', img: '/images/variant_F.webp' },
]

export default function Showcase() {
  const ref = useReveal<HTMLDivElement>()
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null)
  const [variant, setVariant] = useState<CaseVariantKey>('D1')
  const [board, setBoard] = useState<BoardKey>('super_mini')
  const photos = boardPhotos(board)
  const activeBoard = BOARD_OPTIONS.find((b) => b.key === board)!
  const activeVariant = VARIANTS.find((v) => v.key === variant)!

  return (
    <section id="showcase" className="scroll-mt-14 bg-card/50">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">实物与外壳</h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          巴掌大的开发板加一块拇指大的彩屏，装进打印外壳就是桌面常驻的状态仪表。
        </p>

        {/* 款式选择：A/B/C/D1/D2/E/F 变体卡片，选中后下方 360° 预览同步切换 */}
        <div className="mt-4 overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card">
          <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-3 lg:grid-cols-4" role="group" aria-label="外壳款式">
            {VARIANTS.map((v) => {
              const active = v.key === variant
              return (
                <button
                  key={v.key}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setVariant(v.key)}
                  className={`group overflow-hidden rounded-lg border text-left transition-shadow ${
                    active
                      ? 'border-primary ring-2 ring-primary'
                      : 'border-border hover:shadow-fluent-card'
                  }`}
                >
                  <span className="relative block aspect-square bg-[#f7f8fa] p-2 sm:p-3">
                    <img
                      src={v.img}
                      alt={`${v.name}外壳正面渲染图`}
                      loading="lazy"
                      className="mx-auto h-full w-full object-contain transition-transform duration-300 group-hover:scale-[1.03]"
                    />
                    <span
                      className={`absolute left-2 top-2 flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-xs font-semibold ${
                        active ? 'bg-primary text-primary-foreground' : 'bg-black/50 text-white'
                      }`}
                      aria-hidden
                    >
                      {v.key}
                    </span>
                  </span>
                  <span className="block border-t border-border px-3 py-2">
                    <span className={`text-sm font-medium ${active ? 'text-primary' : ''}`}>{v.name}</span>
                    <span className="mt-0.5 block text-xs text-muted-foreground">{v.desc}</span>
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        <div className="mt-4">
          {/* 适配主板切换：紧贴在 360° 3D 预览正上方 */}
          <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-border bg-card px-4 py-3 shadow-fluent-card">
            <span className="text-xs font-medium text-muted-foreground">适配主板</span>
            <div className="inline-flex rounded-lg border border-border bg-background p-0.5" role="group" aria-label="适配主板型号">
              {BOARD_OPTIONS.map((b) => {
                const active = b.key === board
                return (
                  <button
                    key={b.key}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setBoard(b.key)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                      active ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                    }`}
                  >
                    {b.label}
                  </button>
                )
              })}
            </div>
            <span className="rounded-md bg-accent px-2 py-0.5 font-mono-num text-[11px] text-accent-foreground">
              {activeBoard.pocketText}
            </span>
            <span className="flex-1 text-xs leading-relaxed text-muted-foreground">{activeBoard.hint}</span>
          </div>
          <CaseViewer board={board} variant={variant} variantName={`${activeVariant.key} · ${activeVariant.name}`} />
          <p className="mt-3 text-center text-xs text-muted-foreground">
            交互式 3D：几何数据来自仓库 STL，低功耗渲染，离屏自动暂停
          </p>
        </div>
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          {photos.map((p, i) => (
            <figure
              key={p.src}
              className="group overflow-hidden rounded-xl border border-border bg-card shadow-fluent-card"
            >
              <button
                type="button"
                aria-label={`查看原图：${p.alt}`}
                onClick={() => setLightboxIndex(i)}
                className="relative block flex h-52 w-full cursor-zoom-in items-center justify-center bg-[#f7f8fa] p-4"
              >
                <img
                  src={p.src}
                  alt={p.alt}
                  loading="lazy"
                  className="max-h-full max-w-full object-contain transition-transform duration-300 group-hover:scale-[1.03]"
                />
                <span className="absolute right-3 top-3 rounded-full bg-black/55 p-1.5 text-white opacity-0 transition-opacity duration-200 group-hover:opacity-100">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
                    <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
              </button>
              <figcaption className="border-t border-border px-4 py-2.5 text-xs text-muted-foreground">
                {p.caption}
              </figcaption>
            </figure>
          ))}
        </div>

        <Lightbox
          photos={photos}
          index={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
          onIndexChange={setLightboxIndex}
        />

      </div>
    </section>
  )
}
