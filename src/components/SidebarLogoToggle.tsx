import { PanelLeft } from 'lucide-react'
import { LogoMark } from './Logo'

/** The puppy as a button that opens the sidebar. With `hoverIcon`, pointing at it shows the open icon instead. */
export function SidebarLogoToggle({
  onClick,
  label,
  hoverIcon = false,
}: {
  onClick: () => void
  label: string
  hoverIcon?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={`${label} ([)`}
      className="group/open grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-foreground transition-colors *:col-start-1 *:row-start-1 hover:bg-hover md:h-9 md:w-9"
    >
      <LogoMark
        animate={false}
        className={`pointer-events-none h-7 w-7 ${
          hoverIcon ? 'transition-opacity group-hover/open:opacity-0 group-focus-visible/open:opacity-0' : ''
        }`}
      />
      {hoverIcon && (
        <PanelLeft
          aria-hidden
          className="h-[18px] w-[18px] opacity-0 transition-opacity group-hover/open:opacity-100 group-focus-visible/open:opacity-100"
        />
      )}
    </button>
  )
}
