import { useEffect, useRef } from 'react'

/**
 * 滚动入场：元素进入视口时给自身加 .is-visible。
 * 仅依赖 IntersectionObserver，打断式动画走 CSS transition。
 * 默认 threshold=0.01：元素刚进入视口即触发，避免超高模块（如外壳展示整段）因未达自身 15% 高度而长时间透明留白。
 */
export function useReveal<T extends HTMLElement = HTMLDivElement>(threshold = 0.01) {
  const ref = useRef<T | null>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible')
            io.unobserve(entry.target)
          }
        }
      },
      { threshold, rootMargin: '0px 0px -8% 0px' }
    )
    io.observe(el)
    return () => io.disconnect()
  }, [threshold])

  return ref
}
