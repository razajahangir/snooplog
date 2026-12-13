import { LABEL_COLORS, type Label } from '../types'

export function LabelChip({ label, compact = false }: { label: Label; compact?: boolean }) {
  const c = LABEL_COLORS[label.color] ?? LABEL_COLORS.gray
  return (
    <span
      className={compact ? 'rounded-full px-1.5 py-[1px] text-[11px] leading-[1.4]' : 'rounded-full px-2 py-0.5 text-[11px]'}
      style={{ background: c.bg, color: c.fg }}
    >
      {label.name}
    </span>
  )
}
