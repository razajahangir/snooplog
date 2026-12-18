import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { brand } from '../../brand'
import { EmptyState } from '../../components/EmptyState'
import { VersionChip } from '../../components/VersionChip'
import { CardDrawer } from '../card/CardDrawer'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { useApp } from '../../store/app'
import type { TrailEvent } from '../../types'

function dotColor(e: TrailEvent, kind: string | undefined) {
  if (e.type === 'blocker' || e.type === 'locked_move') return 'var(--danger)'
  if (e.type === 'decision') return 'var(--foreground)'
  if (e.type === 'claimed' || e.type === 'branch_pushed') return 'var(--brand)'
  if (e.type === 'card_moved') return 'var(--lane-todo)'
  if (kind === 'human') return 'var(--lane-backlog)'
  return 'var(--lane-review)'
}

export function TrailPage() {
  const { boardId = '' } = useParams()
  const events = useApp((s) => s.events).filter((e) => e.boardId === boardId)
  const cards = useApp((s) => s.cards).filter((c) => c.boardId === boardId)
  const comments = useApp((s) => s.comments)
  const actors = useApp((s) => s.actors)
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const [kind, setKind] = useState<'all' | 'decision' | 'blocker'>('all')
  const [actorFilter, setActorFilter] = useState('')
  const [cardFilter, setCardFilter] = useState('')
  const [params, setParams] = useSearchParams()
  const setHighlight = useApp((s) => s.setHighlightComment)
  const open = params.get('card')

  const decisionN = events.filter((e) => e.type === 'decision').length
  const blockerN = events.filter((e) => e.type === 'blocker').length
  const humans = actors.filter((a) => a.kind === 'human')
  const agents = actors.filter((a) => a.kind === 'agent')

  const filtered = events.filter((e) => {
    if (kind !== 'all' && e.type !== kind) return false
    if (actorFilter && e.actorId !== actorFilter) return false
    if (cardFilter && e.cardId !== cardFilter) return false
    return true
  })

  const done = cards.filter((c) => c.laneId === 'done').length
  const openBlockers = comments.filter(
    (c) => c.kind === 'blocker' && !c.resolvedAt && cards.some((card) => card.id === c.cardId && card.laneId !== 'done'),
  ).length
  const pinned = comments.filter((c) => c.pinned && c.kind === 'decision' && cards.some((card) => card.id === c.cardId))

  return (
    <div className="mx-auto flex max-w-6xl items-start gap-8">
      <div className="min-w-0 flex-1 pb-16">
        <h1 className="page-title">Trail</h1>
        <p className="mt-1 mb-5 text-[13px] text-muted">
          {brand.tagline} What happened on {board?.name ?? 'this board'}, who did it, and why.
        </p>

        <div className="mb-5 grid grid-cols-3 gap-2 rounded-[14px] border border-line bg-surface p-3 lg:hidden">
          <div>
            <p className="stat text-[20px]">{done}</p>
            <p className="text-[11px] text-subtle">done</p>
          </div>
          <div>
            <p className="stat text-[20px]">{decisionN}</p>
            <p className="text-[11px] text-subtle">decisions</p>
          </div>
          <div>
            <p className="stat text-[20px]">{openBlockers}</p>
            <p className="text-[11px] text-subtle">blocker{openBlockers === 1 ? '' : 's'}</p>
          </div>
        </div>

        <div className="no-scrollbar mb-6 flex flex-nowrap items-center gap-2 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-visible">
          <button
            type="button"
            onClick={() => setKind('all')}
            className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
              kind === 'all' ? 'bg-primary font-medium text-primary-fg' : 'border border-line bg-surface text-muted hover:bg-hover'
            }`}
          >
            All events
          </button>
          <button
            type="button"
            onClick={() => setKind('decision')}
            className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
              kind === 'decision' ? 'bg-primary font-medium text-primary-fg' : 'border border-line bg-surface text-muted hover:bg-hover'
            }`}
          >
            Decisions · {decisionN}
          </button>
          <button
            type="button"
            onClick={() => setKind('blocker')}
            className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
              kind === 'blocker' ? 'bg-primary font-medium text-primary-fg' : 'border border-line bg-surface text-muted hover:bg-hover'
            }`}
          >
            Blockers · {blockerN}
          </button>
          {agents.map((a) => (
            <button
              key={a.id}
              type="button"
              onClick={() => setActorFilter(actorFilter === a.id ? '' : a.id)}
              className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
                actorFilter === a.id
                  ? 'bg-primary font-medium text-primary-fg'
                  : 'border border-line bg-surface text-muted hover:bg-hover'
              }`}
            >
              Agent: {a.name}
            </button>
          ))}
          {humans.map((a) => (
            <button
              key={a.id}
              type="button"
              onClick={() => setActorFilter(actorFilter === a.id ? '' : a.id)}
              className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:px-3 md:py-1.5 md:text-[12px] ${
                actorFilter === a.id
                  ? 'bg-primary font-medium text-primary-fg'
                  : 'border border-line bg-surface text-muted hover:bg-hover'
              }`}
            >
              Human: {a.name}
            </button>
          ))}
          <select
            value={cardFilter}
            onChange={(e) => setCardFilter(e.target.value)}
            aria-label="Filter by card"
            className="field field-pill shrink-0"
          >
            <option value="">All cards</option>
            {cards.map((c) => (
              <option key={c.id} value={c.id}>
                {prettyKey(c.key)} · {c.title.slice(0, 24)}
              </option>
            ))}
          </select>
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            title="Nothing to sniff yet"
            body="No events match the current filter. Clear the filters to see all activity."
            action={
              (kind !== 'all' || actorFilter || cardFilter) && (
                <button
                  type="button"
                  onClick={() => {
                    setKind('all')
                    setActorFilter('')
                    setCardFilter('')
                  }}
                  className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg"
                >
                  Clear filters
                </button>
              )
            }
          />
        ) : (
          <ol className="relative ml-1.5 border-l border-line">
            {filtered.map((e, i) => {
              const who = actors.find((a) => a.id === e.actorId)
              const card = cards.find((c) => c.id === e.cardId)
              const latest = i === 0 && e.type === 'claimed'
              return (
                <li key={e.id} className="relative mb-3 pl-6">
                  <span
                    className="absolute top-4 -left-[5px] h-2.5 w-2.5 rounded-full ring-2 ring-background"
                    style={{ background: dotColor(e, who?.kind) }}
                  />
                  <button
                    type="button"
                    className={`w-full min-w-0 rounded-[12px] border bg-surface p-3.5 text-left transition-colors hover:bg-hover ${
                      e.type === 'blocker' || e.type === 'locked_move'
                        ? 'border-danger'
                        : latest
                          ? 'border-brand'
                          : 'border-line'
                    }`}
                    onClick={() => {
                      if (e.cardId) {
                        setHighlight(e.commentId)
                        setParams({ card: e.cardId })
                      }
                    }}
                  >
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        {e.type === 'decision' && (
                          <>
                            <p className="mb-1 flex flex-wrap items-center gap-1.5 text-[12px] text-muted">
                              <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-foreground">
                                Decision
                              </span>
                              <span className="font-medium text-foreground">{who?.name}</span>
                              {card && (
                                <span>
                                  on <span className="font-mono text-[11px]">{prettyKey(card.key)}</span>
                                </span>
                              )}
                            </p>
                            <p className="text-[14.5px] font-medium break-words text-foreground">{e.summary}</p>
                            {e.reason && (
                              <p className="mt-2 rounded-[10px] bg-bubble px-3 py-2 text-[12px] leading-relaxed text-muted">
                                <span className="font-medium text-foreground">Why: </span>
                                {e.reason}
                              </p>
                            )}
                          </>
                        )}

                        {e.type === 'blocker' && (
                          <>
                            <p className="mb-1 flex flex-wrap items-center gap-1.5 text-[12px] text-muted">
                              <span className="rounded-full bg-danger-soft px-2 py-0.5 text-[11px] font-medium text-danger">
                                Blocker
                              </span>
                              <span className="font-medium text-foreground">{who?.name}</span>
                              {card && (
                                <span>
                                  asked on <span className="font-mono text-[11px]">{prettyKey(card.key)}</span>
                                </span>
                              )}
                            </p>
                            <p className="text-[14.5px] font-medium break-words text-foreground">{e.summary}</p>
                          </>
                        )}

                        {e.type === 'claimed' && (
                          <>
                            <p className="text-[13px]">
                              <span className="font-medium text-brand">{who?.name}</span>
                              <span className="text-muted"> claimed </span>
                              {card && <span className="font-mono text-[12px] text-foreground">{prettyKey(card.key)}</span>}
                            </p>
                            {e.detail && <p className="mt-1 text-[14.5px] font-medium">{e.detail}</p>}
                          </>
                        )}

                        {e.type !== 'decision' && e.type !== 'blocker' && e.type !== 'claimed' && (
                          <>
                            <p className="flex flex-wrap items-center gap-1.5 text-[13px]">
                              {e.type === 'plan_version' && e.version && <VersionChip version={e.version} />}
                              <span className={`font-medium ${who?.kind === 'agent' ? 'text-brand' : 'text-foreground'}`}>
                                {who?.name}
                              </span>
                              <span className="text-muted">{e.summary}</span>
                              {e.type === 'card_moved' && card?.branch && (
                                <span className="max-w-full break-all rounded-[6px] bg-code px-2 py-0.5 font-mono text-[11px] text-foreground">
                                  {card.branch}
                                </span>
                              )}
                            </p>
                            {e.reason && (
                              <p className="mt-1.5 text-[12px] text-subtle">
                                <span className="font-medium text-muted">Why:</span> {e.reason}
                              </p>
                            )}
                          </>
                        )}
                      </div>
                      <span className="shrink-0 font-mono text-[11px] text-subtle">{relativeTime(e.at)}</span>
                    </div>
                  </button>
                </li>
              )
            })}
          </ol>
        )}
      </div>

      <aside className="sticky top-0 hidden w-[268px] shrink-0 space-y-3 lg:block">
        <div className="rounded-[16px] border border-line bg-surface p-4">
          <p className="mb-3.5 font-serif text-[18px] leading-tight font-medium">This project so far</p>
          <div className="grid grid-cols-2 gap-y-4">
            <div>
              <p className="stat text-[26px]">{done}</p>
              <p className="text-[11px] text-subtle">cards done</p>
            </div>
            <div>
              <p className="stat text-[26px]">{decisionN}</p>
              <p className="text-[11px] text-subtle">decisions</p>
            </div>
            <div>
              <p className="stat text-[26px]">{openBlockers}</p>
              <p className="text-[11px] text-subtle">open blocker{openBlockers === 1 ? '' : 's'}</p>
            </div>
          </div>
        </div>

        <div className="rounded-[16px] border border-line bg-surface p-4">
          <p className="mb-3 font-serif text-[18px] leading-tight font-medium">Pinned decisions</p>
          {pinned.length === 0 ? (
            <p className="text-[12px] text-subtle">Decisions your agent records show up here.</p>
          ) : (
            <ul className="space-y-2.5">
              {pinned.map((c) => {
                const card = cards.find((x) => x.id === c.cardId)
                return (
                  <li key={c.id}>
                    <button
                      type="button"
                      onClick={() => {
                        if (card) {
                          setHighlight(c.id)
                          setParams({ card: card.id })
                        }
                      }}
                      className="w-full rounded-[10px] p-1.5 text-left transition-colors hover:bg-hover"
                    >
                      {card && <p className="font-mono text-[11px] text-subtle">{prettyKey(card.key)}</p>}
                      <p className="text-[13px] leading-snug text-foreground">{c.body}</p>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      </aside>

      <CardDrawer
        cardId={open}
        onClose={() => {
          params.delete('card')
          setParams(params)
        }}
      />
    </div>
  )
}
