// A/B/C/D1/D2 外壳变体几何加载器：由 case/color-preview/build_variants_data.py 生成，请勿手改
// 每款独立分包，按所选款式按需动态加载；trim 为 D 版预览辅助层（非打印件）
export type CaseVariantKey = 'A' | 'B' | 'C' | 'D1' | 'D2'

export interface CaseVariantGeometry {
  cover: string
  base: string
  shim: string
  trim?: string
}

export function loadCaseVariant(key: CaseVariantKey): Promise<{ DATA: CaseVariantGeometry }> {
  switch (key) {
    case 'A': return import('./caseVariants/A')
    case 'B': return import('./caseVariants/B')
    case 'C': return import('./caseVariants/C')
    case 'D1': return import('./caseVariants/D1')
    case 'D2': return import('./caseVariants/D2')
  }
}
