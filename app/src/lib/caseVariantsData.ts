// A/B/C/D1/D2/E/F 外壳变体几何加载器：由 case/color-preview/build_variants_data.py 生成，请勿手改
// 每款独立分包，按所选款式按需动态加载；trim/signal/core/red/purple/dot 为分色预览辅助层（非独立打印件）
export type CaseVariantKey = 'A' | 'B' | 'C' | 'D1' | 'D2' | 'E' | 'F'

export interface CaseVariantGeometry {
  cover: string
  base: string
  shim: string
  trim?: string
  signal?: string
  core?: string
  red?: string
  purple?: string
  dot?: string
}

export function loadCaseVariant(key: CaseVariantKey): Promise<{ DATA: CaseVariantGeometry }> {
  switch (key) {
    case 'A': return import('./caseVariants/A')
    case 'B': return import('./caseVariants/B')
    case 'C': return import('./caseVariants/C')
    case 'D1': return import('./caseVariants/D1')
    case 'D2': return import('./caseVariants/D2')
    case 'E': return import('./caseVariants/E')
    case 'F': return import('./caseVariants/F')
  }
}
