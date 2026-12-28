import { Activity, BarChart3, FileText, List, Settings } from 'lucide-react'

export const BOARD_NAV: {
  to: string
  label: string
  end?: boolean
  icon: typeof List
}[] = [
  { to: '', label: 'Cards', end: true, icon: List },
  { to: 'plan', label: 'Plan', icon: FileText },
  { to: 'trail', label: 'Trail', icon: Activity },
  { to: 'report', label: 'Report', icon: BarChart3 },
  { to: 'settings', label: 'Settings', icon: Settings },
]

export const itemClass = (isActive: boolean) =>
  `flex min-h-11 items-center gap-2.5 rounded-full px-2.5 text-[13px] transition-colors md:min-h-0 md:h-9 ${
    isActive ? 'bg-hover font-semibold text-foreground' : 'text-muted hover:bg-hover hover:text-foreground'
  }`

export const BOARD_DOT: Record<string, string> = {
  warm: 'var(--lane-in_progress)',
  mint: 'var(--brand)',
  dusk: 'var(--lane-review)',
  peach: 'var(--lane-blocked)',
  paper: 'var(--subtle)',
}

export function boardPath(boardId: string, to: string) {
  return to ? `/b/${boardId}/${to}` : `/b/${boardId}`
}
