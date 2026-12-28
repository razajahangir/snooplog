import { ExternalLink, GitBranch, Lock } from 'lucide-react'
import { LabelChip } from '../../components/LabelChip'
import { ModuleDot } from '../../components/ModuleChip'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { useApp } from '../../store/app'
import { LANES, type Card, type LaneId } from '../../types'
import { getCardInfo } from './cardInfo'

const COLS = 'lg:grid-cols-[minmax(0,1fr)_140px_170px_180px]'

export function CardRow({
  card,
  cards,
  focused,
  onOpen,
}: {
  card: Card
  cards: Card[]
  focused: boolean
  onOpen: (id: string) => void
}) {
  const actors = useApp((s) => s.actors)
  const comments = useApp((s) => s.comments)
  const modules = useApp((s) => s.modules)
  const deps = useApp((s) => s.dependencies)
  const moveCard = useApp((s) => s.moveCard)
  const setFocused = useApp((s) => s.setFocusedCard)
  const mod = card.moduleId ? modules.find((m) => m.id === card.moduleId) : undefined
  const { agent, state, done } = getCardInfo(card, actors, comments, cards, deps)

  return (
    <div
      onClick={() => {
        setFocused(card.id)
        onOpen(card.id)
      }}
      className={`flex cursor-pointer flex-col justify-center gap-2 border-b border-line px-4 py-2.5 last:border-b-0 hover:bg-hover lg:grid lg:items-center lg:gap-4 lg:py-2 ${COLS} ${
        focused ? 'bg-hover' : ''
      }`}
    >
      <button
        type="button"
        onFocus={() => setFocused(card.id)}
        onClick={(e) => {
          e.stopPropagation()
          setFocused(card.id)
          onOpen(card.id)
        }}
        className="grid min-w-0 grid-cols-[auto_minmax(0,1fr)] items-start gap-x-2 gap-y-1 rounded-[6px] text-left"
      >
        <span className="pt-0.5 font-mono text-[11px] text-subtle">{prettyKey(card.key)}</span>
        <div className="min-w-0">
          <p className={`text-[14px] leading-snug break-words ${done ? 'text-muted' : 'text-foreground'}`}>{card.title}</p>
          {(card.later || card.ownerTask) && (
            <p className="mt-1 flex flex-wrap gap-1">
              {card.later && (
                <span className="rounded-full bg-bubble px-2 py-[1px] text-[11px] font-medium text-muted">Later</span>
              )}
              {card.ownerTask && (
                <span className="rounded-full bg-bubble px-2 py-[1px] text-[11px] font-medium text-muted">Owner's task</span>
              )}
            </p>
          )}
          {card.laneId === 'review' && (card.reviewNote || card.reviewUrl) && (
            <p className="mt-1.5 flex min-w-0 flex-col gap-0.5 text-[12px] text-subtle">
              {card.reviewNote && <span className="truncate text-foreground">{card.reviewNote}</span>}
              {card.reviewUrl && (
                <a
                  href={card.reviewUrl}
                  target="_blank"
                  rel="noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="inline-flex min-w-0 items-center gap-1 truncate text-brand hover:underline"
                >
                  <ExternalLink className="h-3 w-3 shrink-0" />
                  <span className="truncate">{card.reviewUrl}</span>
                </a>
              )}
            </p>
          )}
          {mod && (
            <p className="mt-1 inline-flex items-center gap-1.5 text-[12px] text-subtle" title={`Module: ${mod.name}`}>
              <ModuleDot module={mod} />
              <span className="truncate">{mod.name}</span>
            </p>
          )}
          {state && (
            <p className={`mt-1.5 flex min-w-0 items-center gap-1.5 text-[12px] ${state.kind === 'blocker' ? 'text-foreground' : 'text-subtle'}`}>
              {state.kind === 'blocker' && (
                <>
                  <span className="shrink-0 rounded-full bg-danger-soft px-2 py-[1px] text-[11px] font-medium text-danger">Blocker</span>
                  <span className="truncate">{state.text}</span>
                </>
              )}
              {state.kind === 'waiting' && (
                <>
                  <Lock className="h-3 w-3 shrink-0" />
                  <span className="truncate">Waiting on {state.keys.join(', ')}</span>
                </>
              )}
              {state.kind === 'branch' && (
                <>
                  <GitBranch className="h-3 w-3 shrink-0" />
                  <span className="truncate font-mono text-[11px]">{state.branch}</span>
                </>
              )}
            </p>
          )}
        </div>
      </button>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 lg:contents">
        <div className="relative" onClick={(e) => e.stopPropagation()}>
          <span
            className="pointer-events-none absolute top-1/2 left-3 h-2 w-2 -translate-y-1/2 rounded-full"
            style={{ background: `var(--lane-${card.laneId})` }}
          />
          <select
            value={card.laneId}
            aria-label={`Status of ${prettyKey(card.key)}`}
            onChange={(e) => void moveCard(card.id, e.target.value as LaneId, 0)}
            className="field field-pill w-auto min-w-[132px] max-w-full text-foreground lg:w-[132px]"
            style={{
              paddingLeft: 28,
              backgroundColor: `color-mix(in srgb, var(--lane-${card.laneId}) 10%, var(--surface))`,
              borderColor: `color-mix(in srgb, var(--lane-${card.laneId}) 28%, var(--line))`,
              color: 'var(--foreground)',
            }}
          >
            {LANES.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-0 text-[13px]">
          {agent ? (
            <span className="flex items-center gap-2 text-foreground">
              <span
                className={`grid h-5 min-w-5 shrink-0 place-items-center rounded-[6px] px-0.5 font-mono text-[11px] font-medium ${
                  agent.kind === 'agent' ? 'bg-primary text-primary-fg' : 'border border-line bg-bubble text-foreground'
                }`}
              >
                {agent.initials}
              </span>
              <span className="min-w-0 leading-tight">
                <span className="block truncate">{agent.name}</span>
                {card.claimedAt && (
                  <span className="block truncate text-[11px] text-subtle">Claimed {relativeTime(card.claimedAt)}</span>
                )}
              </span>
            </span>
          ) : (
            <span className="text-subtle">Unclaimed</span>
          )}
        </div>

        <div className="flex min-w-0 flex-wrap gap-1">
          {card.labels.map((l) => (
            <LabelChip key={l.id} label={l} compact />
          ))}
        </div>
      </div>
    </div>
  )
}

export { COLS as CARD_ROW_COLS }
