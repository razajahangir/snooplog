import { Glass, type GlassOptics } from '@samasante/liquid-glass'
import { useEffect, useState, type HTMLAttributes, type ReactNode } from 'react'
import { useParams } from 'react-router-dom'
import { useApp } from '../store/app'
import { useTheme } from '../themes'

const OPTICS: Partial<GlassOptics> = {
  frost: 22,
  dispersion: 0.1,
  bend: 0.38,
  bendWidth: 0.14,
  curvature: 0.24,
  depth: 0.52,
  sheen: 0.58,
  sheenWidth: 12,
  glow: 0.12,
  saturate: 1.18,
  brightness: 0.1,
  sheenDark: false,
  specular: 0.82,
}

const MODAL_OPTICS: Partial<GlassOptics> = {
  frost: 36,
  dispersion: 0.08,
  bend: 0.22,
  bendWidth: 0.1,
  curvature: 0.2,
  depth: 0.45,
  sheen: 0.72,
  sheenWidth: 10,
  glow: 0.18,
  saturate: 1.28,
  brightness: 0.22,
  sheenDark: false,
  specular: 0.92,
}

/** The lens adds white light by default, which would wash out light text on dark glass. */
const DARK_LIGHTING: Partial<GlassOptics> = { sheen: 0.16, glow: 0.04, brightness: 0, specular: 0.2 }

function useReducedTransparency() {
  const [reduce, setReduce] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-transparency: reduce)').matches,
  )
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-transparency: reduce)')
    const onChange = () => setReduce(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return reduce
}

function useBoardPhoto() {
  const { boardId } = useParams()
  return useApp((s) => s.boards.find((b) => b.id === boardId)?.backgroundImage ?? null)
}

/** Theme-tinted liquid glass for chrome. Layout lives on the inner box so the lens can fit it. */
export function GlassPanel({
  children,
  className = '',
  large = false,
  opaque = false,
  modal = false,
  style,
  ...rest
}: HTMLAttributes<HTMLDivElement> & {
  large?: boolean
  opaque?: boolean
  modal?: boolean
  children?: ReactNode
}) {
  const dark = useTheme((s) => s.mode === 'dark')
  const reduce = useReducedTransparency()
  const photo = useBoardPhoto()

  if (reduce || opaque) {
    return (
      <div className={`drawer-glass ${modal ? 'modal-glass' : ''} ${className}`} style={style} {...rest}>
        {children}
      </div>
    )
  }

  const optics = modal ? MODAL_OPTICS : OPTICS
  const refract = large && photo ? <img src={photo} alt="" /> : undefined

  return (
    <Glass
      className={`block h-full min-h-0 w-full min-w-0 ${modal ? 'modal-glass-frame' : ''}`}
      style={{ background: modal ? 'var(--glass-modal-tint)' : 'var(--glass-tint)' }}
      optics={dark ? { ...optics, ...DARK_LIGHTING } : optics}
      refract={refract}
      behind="var(--background)"
    >
      <div
        className={`relative h-full min-h-0 w-full min-w-0 ${modal ? 'modal-glass' : ''} ${className}`}
        style={style}
        {...rest}
      >
        {children}
      </div>
    </Glass>
  )
}
