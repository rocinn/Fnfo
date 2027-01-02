import { useSyncExternalStore } from 'react'

/**
 * 官网全局共享的屏幕布局选择（与固件 uiType 一致）：
 * Hero 首屏八款平铺布局卡片的选中态与下方 3D 外壳查看器的屏贴图联动。
 */
export type UiType = 'bars' | 'dash' | 'card' | 'default' | 'eva' | 'd1' | 'd2' | 'tiga' | 'r1' | 'r2' | 'r3'

let current: UiType = 'd1'  // 默认布局 6（D1 蓝青电视 OSD），与默认选中的 D1 外壳对应
const listeners = new Set<() => void>()

export function getUiType(): UiType {
  return current
}

export function setUiType(t: UiType): void {
  if (t !== current) {
    current = t
    listeners.forEach((l) => l())
  }
}

function subscribe(l: () => void): () => void {
  listeners.add(l)
  return () => {
    listeners.delete(l)
  }
}

export function useUiType(): UiType {
  return useSyncExternalStore(subscribe, getUiType)
}
