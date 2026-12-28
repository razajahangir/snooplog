import { prettyKey } from '../../lib/format'
import type { Actor, Card } from '../../types'

const pill = (on: boolean) =>
  `inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
    on ? 'bg-primary font-medium text-primary-fg' : 'border border-line bg-surface text-muted hover:bg-hover'
  }`

export function TrailFilters({
  kind,
  actorFilter,
  cardFilter,
  decisionN,
  blockerN,
  agents,
  humans,
  cards,
  onKind,
  onActor,
  onCard,
}: {
  kind: 'all' | 'decision' | 'blocker'
  actorFilter: string
  cardFilter: string
  decisionN: number
  blockerN: number
  agents: Actor[]
  humans: Actor[]
  cards: Card[]
  onKind: (kind: 'all' | 'decision' | 'blocker') => void
  onActor: (id: string) => void
  onCard: (id: string) => void
}) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2">
      <button type="button" onClick={() => onKind('all')} className={pill(kind === 'all')}>
        All events
      </button>
      <button type="button" onClick={() => onKind('decision')} className={pill(kind === 'decision')}>
        Decisions · {decisionN}
      </button>
      <button type="button" onClick={() => onKind('blocker')} className={pill(kind === 'blocker')}>
        Blockers · {blockerN}
      </button>
      {agents.map((a) => (
        <button key={a.id} type="button" onClick={() => onActor(actorFilter === a.id ? '' : a.id)} className={pill(actorFilter === a.id)}>
          Agent: {a.name}
        </button>
      ))}
      {humans.map((a) => (
        <button key={a.id} type="button" onClick={() => onActor(actorFilter === a.id ? '' : a.id)} className={pill(actorFilter === a.id)}>
          Human: {a.name}
        </button>
      ))}
      <select value={cardFilter} onChange={(e) => onCard(e.target.value)} aria-label="Filter by card" className="field field-pill shrink-0">
        <option value="">All cards</option>
        {cards.map((c) => (
          <option key={c.id} value={c.id}>
            {prettyKey(c.key)} · {c.title.slice(0, 24)}
          </option>
        ))}
      </select>
    </div>
  )
}
