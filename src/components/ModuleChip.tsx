import { MODULE_COLORS, type Module } from '../types'

export function ModuleDot({ module, className = '' }: { module: Pick<Module, 'color'>; className?: string }) {
  return <span className={`h-2 w-2 shrink-0 rounded-full ${className}`} style={{ background: MODULE_COLORS[module.color] }} />
}

export function ModuleChip({ module, className = '' }: { module: Module; className?: string }) {
  return (
    <span
      className={`inline-flex max-w-full items-center gap-1.5 rounded-full border border-line bg-surface px-2 py-[1px] text-[11px] font-medium text-foreground ${className}`}
      title={`Module: ${module.name}`}
    >
      <ModuleDot module={module} />
      <span className="truncate">{module.name}</span>
    </span>
  )
}
