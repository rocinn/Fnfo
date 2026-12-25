import { useSyncExternalStore } from 'react'

/**
 * 官网全局共享的屏幕布局选择（与固件 uiType 一致）：
 * Hero 首屏像素仿真顶部的 1/2/3/4/5 切换与下方 3D 外壳查看器的屏贴图联动。
 */
export type UiType = 'bars' | 'dash' | 'card' | 'default' | 'eva'

let current: UiType = 'bars'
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
