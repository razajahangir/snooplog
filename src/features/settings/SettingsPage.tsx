import { useEffect } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { AgentSettings } from './AgentSettings'
import { BoardLookSettings } from './BoardLookSettings'
import { DangerSettings } from './DangerSettings'
import { BoardRuleSetSection } from './RuleSetSection'

type SettingsTab = 'board' | 'agent' | 'rules' | 'danger'

const TABS: { id: SettingsTab; label: string }[] = [
  { id: 'board', label: 'Board' },
  { id: 'agent', label: 'Agent' },
  { id: 'rules', label: 'Rules' },
  { id: 'danger', label: 'Danger' },
]

const LEGACY_TABS: Record<string, SettingsTab> = {
  general: 'board',
  workflow: 'board',
  board: 'board',
  agent: 'agent',
  rules: 'rules',
  danger: 'danger',
}

function tabFromParam(raw: string | null): SettingsTab {
  if (!raw) return 'board'
  return LEGACY_TABS[raw] ?? 'board'
}

export function SettingsPage() {
  const { boardId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const raw = params.get('tab')
  const tab = tabFromParam(raw)

  useEffect(() => {
    if (!raw || raw === tab) return
    const next = new URLSearchParams(params)
    if (tab === 'board') next.delete('tab')
    else next.set('tab', tab)
    setParams(next, { replace: true })
  }, [raw, tab, params, setParams])

  const selectTab = (id: SettingsTab) => {
    const next = new URLSearchParams(params)
    if (id === 'board') next.delete('tab')
    else next.set('tab', id)
    setParams(next, { replace: true })
  }

  return (
    <div className="mx-auto flex h-full min-h-0 max-w-2xl flex-col gap-4">
      <h1 className="page-title shrink-0">Settings</h1>

      <div
        role="tablist"
        aria-label="Settings sections"
        className="no-scrollbar inline-flex max-w-full shrink-0 gap-1 overflow-x-auto rounded-full border border-line bg-surface p-1"
      >
        {TABS.map((t) => {
          const active = t.id === tab
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              id={`settings-tab-${t.id}`}
              aria-selected={active}
              aria-controls={`settings-panel-${t.id}`}
              onClick={() => selectTab(t.id)}
              className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:h-8 md:px-3.5 md:text-[12.5px] ${
                active
                  ? 'bg-brand-soft font-semibold text-foreground'
                  : 'font-medium text-muted hover:bg-hover hover:text-foreground'
              }`}
            >
              {t.label}
            </button>
          )
        })}
      </div>

      <div
        role="tabpanel"
        id={`settings-panel-${tab}`}
        aria-labelledby={`settings-tab-${tab}`}
        className="min-h-0 flex-1 overflow-y-auto"
      >
        {tab === 'board' && <BoardLookSettings boardId={boardId} />}
        {tab === 'agent' && <AgentSettings boardId={boardId} />}
        {tab === 'rules' && boardId && <BoardRuleSetSection boardId={boardId} />}
        {tab === 'danger' && <DangerSettings boardId={boardId} />}
      </div>
    </div>
  )
}
