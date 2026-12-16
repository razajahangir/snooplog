import { useEffect, useRef, type ReactNode, type RefObject } from 'react'
import { createPortal } from 'react-dom'
import { GlassPanel } from './GlassPanel'

/** A floating panel pinned under an anchor. Rendered in a portal so a modal's own scrolling never clips it. */
export function AnchoredPanel({
  anchor,
  open,
  onClose,
  children,
  align = 'start',
  width,
}: {
  anchor: RefObject<HTMLElement | null>
  open: boolean
  onClose: () => void
  children: ReactNode
  /** `end` lines the panel's right edge up with the anchor's. Use with `width`. */
  align?: 'start' | 'end'
  /** A fixed width instead of the anchor's width. */
  width?: number
}) {
  const ref = useRef<HTMLDivElement | null>(null)
  // Measured while rendering: the panel only exists while open, and the parent re-renders when it opens.
  const r = open ? anchor.current?.getBoundingClientRect() : undefined
  const w = width ?? r?.width ?? 0
  const left = r ? (align === 'end' ? Math.max(8, r.right - w) : r.left) : 0
  const box = r
    ? window.innerHeight - r.bottom < 240 && r.top > window.innerHeight - r.bottom
      ? { left, width: w, bottom: window.innerHeight - r.top + 6, top: undefined }
      : { left, width: w, top: r.bottom + 6, bottom: undefined }
    : null

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node
      if (ref.current?.contains(t) || anchor.current?.contains(t)) return
      onClose()
    }
    window.addEventListener('mousedown', onDown)
    window.addEventListener('resize', onClose)
    return () => {
      window.removeEventListener('mousedown', onDown)
      window.removeEventListener('resize', onClose)
    }
  }, [open, onClose, anchor])

  if (!open || !box) return null
  return createPortal(
    <div
      ref={ref}
      className="fixed z-[80]"
      style={{ left: box.left, width: box.width, top: box.top, bottom: box.bottom }}
    >
      <GlassPanel className="max-h-[240px] overflow-y-auto rounded-[16px] border border-white/50 p-1 shadow-[0_12px_32px_rgba(21,26,23,0.12)]">
        {children}
      </GlassPanel>
    </div>,
    document.body,
  )
}
