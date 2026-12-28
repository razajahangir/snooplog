import { Activity, BarChart3, FileText, List, Settings } from 'lucide-react'

export const BOARD_NAV: {
  to: string
  label: string
  end?: boolean
  icon: typeof List
  color: string
}[] = [
  { to: '', label: 'Cards', end: true, icon: List, color: 'var(--lane-todo)' },
  { to: 'plan', label: 'Plan', icon: FileText, color: 'var(--lane-review)' },
  { to: 'trail', label: 'Trail', icon: Activity, color: 'var(--lane-in_progress)' },
  { to: 'report', label: 'Report', icon: BarChart3, color: 'var(--lane-done)' },
  { to: 'settings', label: 'Settings', icon: Settings, color: 'var(--lane-backlog)' },
]

export const itemClass = (isActive: boolean) =>
  `flex min-h-11 items-center gap-2.5 rounded-full px-2.5 text-[13px] transition-colors md:min-h-0 md:h-9 ${
    isActive ? 'bg-brand-soft font-semibold text-foreground' : 'text-muted hover:bg-hover hover:text-foreground'
  }`

export const BOARD_DOT: Record<string, string> = {
  warm: 'var(--brand)',
  mint: 'var(--lane-todo)',
  dusk: 'var(--lane-backlog)',
  peach: 'var(--lane-in_progress)',
  paper: 'var(--subtle)',
}

export function boardPath(boardId: string, to: string) {
  return to ? `/b/${boardId}/${to}` : `/b/${boardId}`
}
