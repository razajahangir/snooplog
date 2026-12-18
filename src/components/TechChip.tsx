import { Boxes, Brain, Code2, Cloud, Database, LayoutTemplate, Server, Wrench, X, type LucideIcon } from 'lucide-react'
import { versionColor } from '../lib/versions'
import type { StackItem } from '../types'

const CATEGORY_ICON: Record<string, LucideIcon> = {
  Language: Code2,
  Frontend: LayoutTemplate,
  Backend: Server,
  Database: Database,
  Infra: Cloud,
  'AI & agents': Brain,
  Tooling: Wrench,
}

/** Catalog items get their category's icon; custom items get a generic one. They are otherwise identical. */
export function TechIcon({ item, className = 'h-3.5 w-3.5' }: { item: StackItem; className?: string }) {
  const Icon = item.catalogId ? (CATEGORY_ICON[item.category] ?? Boxes) : Boxes
  return <Icon className={`${className} shrink-0 opacity-70`} aria-hidden />
}

/**
 * A stack chip. `version` > 1 tints it with the plan version that added it (same colours as the plan text).
 * With `onClick` it is a button (opens the edit popover).
 */
export function TechChip({
  item,
  version = 1,
  dim = false,
  onRemove,
  onClick,
  buttonRef,
}: {
  item: StackItem
  version?: number
  dim?: boolean
  onRemove?: () => void
  onClick?: () => void
  buttonRef?: React.Ref<HTMLButtonElement>
}) {
  const c = versionColor(version)
  const tinted = version > 1
  const label = (
    <>
      <TechIcon item={item} />
      <span className="truncate">{item.name}</span>
    </>
  )
  const title = `${item.name} · ${item.category}${item.why ? ` · ${item.why}` : ''}${tinted ? ` · added in v${version}` : ''}`
  return (
    <span
      className={`inline-flex min-h-11 max-w-full items-center rounded-full border text-[12px] font-medium transition-opacity md:h-7 md:min-h-0 ${
        tinted ? '' : 'border-line bg-surface text-foreground'
      } ${dim ? 'opacity-30' : ''}`}
      style={tinted ? { background: c.bg, borderColor: c.bar, color: c.fg } : undefined}
      title={title}
    >
      {onClick ? (
        <button
          ref={buttonRef}
          type="button"
          onClick={onClick}
          aria-label={`Edit ${item.name}`}
          className={`inline-flex h-full min-w-0 items-center gap-1.5 rounded-full pl-2.5 hover:bg-foreground/5 ${onRemove ? 'pr-1' : 'pr-2.5'}`}
        >
          {label}
        </button>
      ) : (
        <span className={`inline-flex min-w-0 items-center gap-1.5 pl-2.5 ${onRemove ? 'pr-1' : 'pr-2.5'}`}>{label}</span>
      )}
      {onRemove && (
        <button
          type="button"
          aria-label={`Remove ${item.name}`}
          onClick={onRemove}
          className="mr-1 grid h-9 w-9 shrink-0 place-items-center rounded-full opacity-70 hover:bg-foreground/10 hover:opacity-100 md:h-8 md:w-8"
        >
          <X className="h-3 w-3" />
        </button>
      )}
    </span>
  )
}
