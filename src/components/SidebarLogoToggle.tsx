import { PanelLeft } from 'lucide-react'
import { LogoMark } from './Logo'

export function SidebarLogoToggle({
  onClick,
  label,
  icon = false,
}: {
  onClick: () => void
  label: string
  icon?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={`${label} ([)`}
      className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-foreground transition-colors hover:bg-hover md:h-9 md:w-9"
    >
      {icon ? (
        <PanelLeft aria-hidden className="h-[18px] w-[18px]" />
      ) : (
        <LogoMark animate={false} className="pointer-events-none h-7 w-7" />
      )}
    </button>
  )
}
