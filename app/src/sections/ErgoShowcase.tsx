import { useMemo, useState } from 'react'
import {
  ArrowDownToLine,
  ArrowUpRight,
  Check,
  Monitor,
  Palette,
} from 'lucide-react'
import ErgoCaseViewer from '@/components/ErgoCaseViewer'
import { useReveal } from '@/hooks/useReveal'
import { ERGO_BASELINE_A, ERGO_MODELS, type ErgoModelSpec } from '@/lib/ergoData'
import { setUiType, useUiType, type UiType } from '@/lib/screenLayout'
import { ERGO_SCREEN_META, getErgoScreenColors, isErgoScreenId } from '@/lib/ergoScreens'
import { REPO_URL, STL_RELEASES_URL } from '@/config'


const ERGO_README_URL = `${REPO_URL}/blob/main/ergo_preview/README.md`

const UI_SHORT: { id: UiType; num: string; chip: string; full: string }[] = [
  { id: 'default', num: '1', chip: '经典', full: '经典三段式' },
  { id: 'card', num: '2', chip: '分区', full: '分区卡片' },
  { id: 'bars', num: '3', chip: '进度', full: '进度条卡片' },
  { id: 'dash', num: '4', chip: '仪表', full: '深色仪表盘' },
  { id: 'eva', num: '5', chip: '紫绿', full: 'EVA 参考布局' },
  { id: 'd1', num: '6', chip: '蓝青', full: 'D1 蓝青电视 OSD' },
  { id: 'd2', num: '7', chip: '电平', full: 'D2 粉色信号电平' },
  { id: 'tiga', num: '8', chip: '光带', full: 'F 红紫平直光条（光之色带）' },
  { id: 'r1', num: '9', chip: '墨玉', full: 'R1 山岚专属「墨玉磁贴」' },
  { id: 'r2', num: '10', chip: '硬糖', full: 'R2 方糖专属「硬糖暖白」' },
  { id: 'r3', num: '11', chip: '朱印', full: 'R3 听松专属「宣纸朱印」' },
]

/** 入射夹角公式与 ergo 工作台一致：θ = atan2(眼高 H − 屏心高 Z, 水平距离 L)，入射角 = |θ − 后倾角 α| */
function calcIncidence(zc: number, alpha: number, lMm: number, hMm: number): number {
  const theta = (Math.atan2(hMm - zc, lMm) * 180) / Math.PI
  return Math.abs(theta - alpha)
}

const EYE_H_MM = 430

export default function ErgoShowcase() {
  const ref = useReveal<HTMLDivElement>()
  const [modelKey, setModelKey] = useState<ErgoModelSpec['key']>('R1_shanlan')
  const [schemeIdxMap, setSchemeIdxMap] = useState<Record<string, number>>({
    R1_shanlan: 0,
    R2_fangtang: 0,
    R3_tingsong: 0,
  })
  const uiType = useUiType()

  const model = ERGO_MODELS.find((m) => m.key === modelKey) ?? ERGO_MODELS[0]
  const schemeIdx = schemeIdxMap[model.key] ?? 0
  const scheme = model.schemes[schemeIdx] ?? model.schemes[0]
  const activeUiInfo = UI_SHORT.find((u) => u.id === uiType) ?? UI_SHORT[0]
  const isSpecialUi = isErgoScreenId(uiType)
  const screenColors = useMemo(() => {
    if (!isSpecialUi) return undefined
    if (uiType === 'r1') return getErgoScreenColors('R1_shanlan', model.key === 'R1_shanlan' ? schemeIdx : 0)
    if (uiType === 'r2') return getErgoScreenColors('R2_fangtang', model.key === 'R2_fangtang' ? schemeIdx : 0)
    return getErgoScreenColors('R3_tingsong', model.key === 'R3_tingsong' ? schemeIdx : 0)
  }, [isSpecialUi, uiType, model.key, schemeIdx])

  const incA30 = calcIncidence(ERGO_BASELINE_A.zWc, 0, 300, EYE_H_MM)
  const incModel30 = calcIncidence(model.zWc, model.alpha, 300, EYE_H_MM)
  const pctModel30 = Math.round((1 - incModel30 / incA30) * 100)

  return (
    <section id="ergo" className="scroll-mt-14" aria-label="Ergo 人体工学斜屏外壳">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        {/* 1. 区块头 */}
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-accent px-3 py-1 text-xs font-medium text-accent-foreground">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-primary" aria-hidden />
              Ergo 人体工学斜屏外壳系列
            </p>
            <h2 className="mt-4 font-display text-2xl font-semibold tracking-tight sm:text-3xl">
              把屏幕抬高向后斜靠，近看不必低头。
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-muted-foreground sm:text-base">
              告别垂直贴桌的方盒子：25° / 28° / 30° 三档固定后倾让屏幕法线迎向视线，近看 30 cm 入射夹角从 53.7° 降到 23.2°–28.1°。
              正面 0 外露螺丝、上下壳接缝平齐、Super Mini 紧配直装，内托板孔位与现款 A 完全通用。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <a
              href={STL_RELEASES_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground shadow-[0_1px_2px_rgba(0,0,0,0.2)] transition-colors hover:bg-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <ArrowDownToLine className="h-4 w-4" aria-hidden />
              下载 3MF / STL
            </a>
            <a
              href={ERGO_README_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 items-center gap-1.5 rounded-md border border-border bg-card px-4 text-sm font-medium shadow-fluent-card transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              打印与装配说明
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
            </a>
          </div>
        </div>

        {/* 2. 三款式卡片：手机三列紧凑卡，桌面三栏大卡 */}
        <div className="mt-6 grid grid-cols-3 gap-2.5 sm:gap-4" role="group" aria-label="Ergo 外壳款式选择">
          {ERGO_MODELS.map((m) => {
            const active = m.key === model.key
            const inc30 = calcIncidence(m.zWc, m.alpha, 300, EYE_H_MM)
            return (
              <button
                key={m.key}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  setModelKey(m.key)
                  setUiType(ERGO_SCREEN_META[m.key].uiType)
                }}
                className={`group flex flex-col overflow-hidden rounded-xl border text-left transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                  active
                    ? 'border-primary bg-card shadow-fluent-card ring-2 ring-primary'
                    : 'border-border bg-card shadow-fluent-card hover:shadow-fluent-raise'
                }`}
              >
                <span className="relative flex aspect-square w-full items-center justify-center bg-[#f6f7f9] p-2 sm:aspect-[4/3] sm:p-4">
                  <img
                    src={m.thumb}
                    alt={`${m.code} ${m.name} 默认配色渲染图`}
                    className="h-full w-full object-contain transition-transform duration-300 group-hover:scale-[1.04]"
                  />
                  <span
                    className={`absolute left-1.5 top-1.5 flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-[11px] font-semibold sm:left-2.5 sm:top-2.5 sm:px-1.5 sm:text-xs ${
                      active ? 'bg-primary text-primary-foreground' : 'bg-black/50 text-white'
                    }`}
                  >
                    {m.code}
                  </span>
                  <span className="absolute right-1.5 top-1.5 rounded-full bg-white/90 px-1.5 py-0.5 font-mono-num text-[10px] font-semibold text-foreground shadow-sm sm:right-2.5 sm:top-2.5 sm:px-2 sm:text-[11px]">
                    {m.alpha}°
                  </span>
                </span>
                <span className="flex flex-1 flex-col p-2.5 sm:p-4">
                  <span className="font-display text-sm font-semibold tracking-tight sm:text-lg">
                    <span className="hidden sm:inline">{m.code} · </span>
                    {m.name}
                  </span>
                  <span className="mt-1 hidden text-xs leading-snug text-muted-foreground sm:block">{m.subtitle}</span>
                  <span className="mt-1.5 block font-mono-num text-[10px] text-muted-foreground sm:mt-2.5 sm:text-xs">
                    入射 <span className="font-semibold text-emerald-700">{inc30.toFixed(1)}°</span>
                    <span className="hidden md:inline"> · {m.grams.toFixed(1)}g</span>
                  </span>
                  <span className="mt-2.5 hidden rounded-md bg-secondary px-2.5 py-1.5 text-[11px] leading-snug text-muted-foreground lg:block">
                    {m.audience}
                  </span>
                </span>
              </button>
            )
          })}
        </div>

        {/* 3. 主舞台：左 3D（7 栏） + 右 款式档案 / 配色 / 屏幕界面（5 栏） */}
        <div id="ergo-stage" className="mt-4 grid scroll-mt-16 items-start gap-4 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <ErgoCaseViewer model={model} scheme={scheme} screenColors={screenColors} />
            <p className="mt-3 text-center text-xs text-muted-foreground">
              {isSpecialUi
                ? `当前屏幕：界面 ${activeUiInfo.num} · ${activeUiInfo.full}（与首屏选中同步）`
                : `当前屏幕：界面 ${activeUiInfo.num} · ${activeUiInfo.full}（与首屏 11 款布局同步）`}
            </p>
          </div>

          <div className="flex flex-col gap-4 lg:col-span-5">
            {/* 卡 A：款式档案与四项核心指标 */}
            <div className="rounded-xl border border-border bg-card p-4 shadow-fluent-card sm:p-5">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-display text-base font-semibold sm:text-lg">{model.code} · {model.name}</h3>
                <span className="ml-auto text-xs text-muted-foreground">尺寸 {model.bbox.map((n) => Number(n).toFixed(1)).join('×')}</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{model.summary}</p>

              <div className="mt-3 grid grid-cols-2 gap-2">
                <div className="rounded-lg bg-secondary/80 px-3 py-2.5">
                  <div className="font-mono-num text-xl font-semibold text-primary">{model.alpha}°</div>
                  <div className="mt-0.5 text-[11px] text-muted-foreground">屏幕后倾 · 与桌面 {model.angleToDesk}°</div>
                </div>
                <div className="rounded-lg bg-secondary/80 px-3 py-2.5">
                  <div className="font-mono-num text-xl font-semibold text-foreground">{model.zWc.toFixed(1)}<span className="text-xs font-normal text-muted-foreground"> mm</span></div>
                  <div className="mt-0.5 text-[11px] text-muted-foreground">屏心离地（现款 A 22.0 mm）</div>
                </div>
                <div className="rounded-lg bg-secondary/80 px-3 py-2.5">
                  <div className="font-mono-num text-xl font-semibold text-emerald-700">
                    {incModel30.toFixed(1)}°
                    <span className="ml-1.5 text-[11px] font-medium">↓{pctModel30}%</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-muted-foreground">30cm 入射角（A 为 53.7°）</div>
                </div>
                <div className="rounded-lg bg-secondary/80 px-3 py-2.5">
                  <div className="font-mono-num text-xl font-semibold text-foreground">{model.grams.toFixed(2)}<span className="text-xs font-normal text-muted-foreground"> g</span></div>
                  <div className="mt-0.5 text-[11px] text-muted-foreground">整盘实切 {model.modelTime}</div>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] text-muted-foreground">
                {[`最小防倾倒角 ${model.tipMinDeg}°`, '正面 0 外露螺丝', '接缝 0 外挑平齐', '176 项几何断言通过'].map((t) => (
                  <span key={t} className="inline-flex items-center gap-1 rounded-md border border-border bg-card px-2 py-1">
                    <Check className="h-3 w-3 text-emerald-600" aria-hidden />
                    {t}
                  </span>
                ))}
              </div>
            </div>

            {/* 卡 B：专属 CMF 配色 */}
            <div className="rounded-xl border border-border bg-card p-4 shadow-fluent-card sm:p-5">
              <div className="flex flex-wrap items-center gap-2">
                <Palette className="h-4 w-4 text-muted-foreground" aria-hidden />
                <h3 className="text-sm font-semibold">配色方案（{model.schemes.length} 套）</h3>
                <span className="ml-auto rounded-md bg-secondary px-2 py-0.5 text-[11px] text-muted-foreground">
                  {model.key === 'R2_fangtang' ? '无 AMS 可平片分色' : model.key === 'R3_tingsong' ? '方印嵌件可选' : '单色主体即可成立'}
                </span>
              </div>
              <div className={`mt-3 grid gap-2 ${model.schemes.length === 3 ? 'grid-cols-3' : 'grid-cols-2'}`} role="group" aria-label="外壳配色方案">
                {model.schemes.map((s, i) => {
                  const active = i === schemeIdx
                  const dots = [s.base, s.shell, s.plate, s.dot ?? s.seal ?? s.ring].filter((c): c is string => Boolean(c))
                  return (
                    <button
                      key={s.name}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setSchemeIdxMap((prev) => ({ ...prev, [model.key]: i }))}
                      className={`flex flex-col items-start rounded-lg border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                        active ? 'border-primary bg-accent/60 ring-1 ring-primary' : 'border-border bg-card hover:bg-secondary/70'
                      }`}
                    >
                      <span className="flex items-center pl-1">
                        {dots.map((c, di) => (
                          <span
                            key={`${c}-${di}`}
                            className="-ml-1.5 inline-block h-4 w-4 rounded-full border border-black/10 ring-2 ring-white first:ml-0"
                            style={{ backgroundColor: c }}
                            aria-hidden
                          />
                        ))}
                      </span>
                      <span className="mt-2 text-xs font-medium">{s.name}</span>
                    </button>
                  )
                })}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{scheme.note}</p>

            </div>

            {/* 卡 C：屏幕界面（1–11 按数字排序，与首屏全局选中双向同步） */}
            <div className="rounded-xl border border-border bg-card p-4 shadow-fluent-card sm:p-5">
              <div className="flex flex-wrap items-center gap-2">
                <Monitor className="h-4 w-4 text-muted-foreground" aria-hidden />
                <h3 className="text-sm font-semibold">屏幕界面（1–11）</h3>
                <span className={`ml-auto rounded-md px-2 py-0.5 text-[11px] font-medium ${isSpecialUi ? 'bg-primary text-primary-foreground' : 'bg-secondary text-muted-foreground'}`}>
                  {isSpecialUi ? '专属界面' : '通用/主题'}
                </span>
              </div>
              <div className="mt-3 grid grid-cols-4 gap-1.5" role="group" aria-label="屏幕界面选择（编号 1 至 11）">
                {UI_SHORT.map((u) => {
                  const active = u.id === uiType
                  return (
                    <button
                      key={u.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setUiType(u.id)}
                      title={`界面 ${u.num} · ${u.full}`}
                      aria-label={`界面 ${u.num}（${u.full}）`}
                      className={`flex h-8 items-center justify-center gap-1 rounded-md border text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                        active
                          ? 'border-primary bg-primary text-primary-foreground'
                          : u.num === '9' || u.num === '10' || u.num === '11'
                            ? 'border-primary/30 bg-accent/40 text-foreground hover:bg-accent/70'
                            : 'border-border bg-card text-muted-foreground hover:bg-secondary hover:text-foreground'
                      }`}
                    >
                      <span className="font-mono-num text-[11px] font-semibold">{u.num}</span>
                      <span className="text-[11px]">{u.chip}</span>
                    </button>
                  )
                })}
              </div>
              <p className="mt-2.5 text-[11px] leading-relaxed text-muted-foreground">
                当前：<strong className="font-medium text-foreground">界面 {activeUiInfo.num} · {activeUiInfo.full}</strong>
                {isSpecialUi ? '（与当前外壳同款时色板随配色联动）' : '；编号 9 / 10 / 11 为三款专属界面'}
              </p>
            </div>
          </div>
        </div>

      </div>

    </section>
  )
}
