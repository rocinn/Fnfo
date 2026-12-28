import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

export interface LightboxPhoto {
  src: string
  alt: string
  caption: string
}

interface LightboxProps {
  photo: LightboxPhoto | null
  onClose: () => void
}

/** 单图查看弹窗：无分页；支持鼠标滚轮直接缩放、放大后拖拽平移、双击复位，ESC / 点背景关闭 */
export default function Lightbox({ photo, onClose }: LightboxProps) {
  const open = photo !== null
  const [scale, setScale] = useState(1)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const scaleRef = useRef(1)
  const offsetRef = useRef({ x: 0, y: 0 })
  const dragRef = useRef<{ startX: number; startY: number; baseX: number; baseY: number } | null>(null)
  const [dragging, setDragging] = useState(false)

  // 切换图片或关闭时复位缩放与位移
  useEffect(() => {
    scaleRef.current = 1
    offsetRef.current = { x: 0, y: 0 }
    setScale(1)
    setOffset({ x: 0, y: 0 })
    dragRef.current = null
    setDragging(false)
  }, [photo?.src, open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    // 弹窗内滚轮直接缩放图片（无需 Ctrl），并阻止背景页面滚动
    const onWheel = (e: WheelEvent) => {
      e.preventDefault()
      const next = Math.min(6, Math.max(1, scaleRef.current * Math.exp(-e.deltaY * 0.002)))
      scaleRef.current = next
      setScale(next)
      if (next <= 1.001) {
        scaleRef.current = 1
        setScale(1)
        offsetRef.current = { x: 0, y: 0 }
        setOffset({ x: 0, y: 0 })
      }
    }
    document.addEventListener('keydown', onKey)
    window.addEventListener('wheel', onWheel, { passive: false })
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('wheel', onWheel)
      document.body.style.overflow = prevOverflow
    }
  }, [open, onClose])

  if (!photo) return null

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={photo.alt}
      className="fixed inset-0 z-[100] flex flex-col bg-black/85 backdrop-blur-sm"
      onClick={onClose}
    >
      <div className="flex items-center justify-between px-4 py-3 text-white/90">
        <span className="text-xs tracking-wide text-white/60">
          {scale > 1.01 ? `缩放 ${Math.round(scale * 100)}% · ` : ''}滚轮缩放 · 放大后可拖拽 · 双击复位
        </span>
        <button
          type="button"
          onClick={onClose}
          aria-label="关闭"
          className="rounded-full p-2 transition-colors hover:bg-white/10 hover:text-white"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-6 w-6">
            <path d="M18 6 6 18M6 6l12 12" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <div
        className="relative flex min-h-0 flex-1 items-center justify-center overflow-hidden px-4 pb-2"
        onClick={onClose}
      >
        <img
          src={photo.src}
          alt={photo.alt}
          draggable={false}
          className={`max-h-full max-w-full select-none object-contain drop-shadow-2xl ${scale > 1.01 ? (dragging ? 'cursor-grabbing' : 'cursor-grab') : 'cursor-zoom-in'}`}
          style={{
            transform: `translate(${offset.x}px, ${offset.y}px) scale(${scale})`,
            transition: dragging ? 'none' : 'transform 70ms ease-out',
          }}
          onClick={(e) => e.stopPropagation()}
          onDoubleClick={(e) => {
            e.stopPropagation()
            scaleRef.current = 1
            offsetRef.current = { x: 0, y: 0 }
            setScale(1)
            setOffset({ x: 0, y: 0 })
          }}
          onPointerDown={(e) => {
            e.stopPropagation()
            if (scaleRef.current <= 1.001 || e.button !== 0) return
            dragRef.current = { startX: e.clientX, startY: e.clientY, baseX: offsetRef.current.x, baseY: offsetRef.current.y }
            setDragging(true)
            e.currentTarget.setPointerCapture(e.pointerId)
          }}
          onPointerMove={(e) => {
            const d = dragRef.current
            if (!d) return
            const nx = Math.max(-1600, Math.min(1600, d.baseX + (e.clientX - d.startX)))
            const ny = Math.max(-3200, Math.min(3200, d.baseY + (e.clientY - d.startY)))
            offsetRef.current = { x: nx, y: ny }
            setOffset({ x: nx, y: ny })
          }}
          onPointerUp={(e) => {
            if (dragRef.current) {
              dragRef.current = null
              setDragging(false)
              try { e.currentTarget.releasePointerCapture(e.pointerId) } catch { /* ignore */ }
            }
          }}
          onPointerCancel={() => {
            dragRef.current = null
            setDragging(false)
          }}
          onDragStart={(e) => e.preventDefault()}
        />
      </div>

      <figcaption className="px-4 pb-5 pt-3 text-center text-sm text-white/80" onClick={(e) => e.stopPropagation()}>
        {photo.caption}
      </figcaption>
    </div>,
    document.body,
  )
}
