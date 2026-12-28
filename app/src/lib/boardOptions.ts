/** 外壳适配的开发板型号：主板由板型区分，A~F 仅表示外观款式 */
export type BoardKey = 'super_mini' | 'pro_mini'

export interface BoardOption {
  key: BoardKey
  label: string
  pocketText: string
  hint: string
}

export const BOARD_OPTIONS: readonly BoardOption[] = [
  {
    key: 'super_mini',
    label: 'ESP32-C3 Super Mini',
    pocketText: '板坑 18.4 × 22.6 mm',
    hint: '默认主板：七款外壳默认底板（板坑 18.4 × 22.6 mm）。',
  },
  {
    key: 'pro_mini',
    label: 'ESP32-C3 Pro Mini',
    pocketText: '板坑 18.4 × 24.0 mm',
    hint: '换板适配：仅底板换为 24.0 mm 加长坑（底面刻 ESP32-C3 Pro Mini），上盖、前面板与配色与所选外观一致。',
  },
]

/** 按需加载主板专用底板网格覆盖；返回 null 表示沿用外观默认底板 */
export async function loadBoardBaseOverride(board: BoardKey): Promise<string | null> {
  if (board === 'pro_mini') {
    const mod = await import('./boardBases/proMini')
    return mod.PRO_MINI_BASE_B64
  }
  return null
}
