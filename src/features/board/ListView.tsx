import { ChevronLeft, ChevronRight, GitBranch, Lock, Plus } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { LabelChip } from '../../components/LabelChip'
import { ModuleDot } from '../../components/ModuleChip'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { useApp } from '../../store/app'
import { LANES, type Card, type LaneId } from '../../types'
import { getCardInfo } from './cardInfo'

const PAGE_SIZE = 8
const COLS = 'lg:grid-cols-[minmax(0,1fr)_140px_170px_180px]'

function pageWindow(current: number, total: number): (number | '…')[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const out: (number | '…')[] = [1]
  const from = Math.max(2, current - 1)
  const to = Math.min(total - 1, current + 1)
  if (from > 2) out.push('…')
  for (let i = from; i <= to; i++) out.push(i)
  if (to < total - 1) out.push('…')
  out.push(total)
  return out
}

export function ListView({ boardId, cards, onOpen }: { boardId: string; cards: Card[]; onOpen: (id: string) => void }) {
  const actors = useApp((s) => s.actors)
  const comments = useApp((s) => s.comments)
  const modules = useApp((s) => s.modules)
  const deps = useApp((s) => s.dependencies)
  const moveCard = useApp((s) => s.moveCard)
  const addCard = useApp((s) => s.addCard)
  const focusedId = useApp((s) => s.focusedCardId)
  const setFocused = useApp((s) => s.setFocusedCard)
  const ready = useApp((s) => s.ready)
  const [params, setParams] = useSearchParams()
  const [page, setPage] = useState(1)
  const [adding, setAdding] = useState(false)
  const [title, setTitle] = useState('')
  const tabsRef = useRef<HTMLDivElement | null>(null)

  const explicit = LANES.find((l) => l.id === params.get('status'))?.id
  const occupied = LANES.find((l) => cards.some((c) => c.laneId === l.id))?.id
  const tab: LaneId = explicit ?? occupied ?? 'backlog'
  const tabName = LANES.find((l) => l.id === tab)?.name ?? ''

  // Land on a lane that has cards. An explicit tab in the URL stays put, including an empty one.
  useEffect(() => {
    if (!ready || params.get('status')) return
    const next = new URLSearchParams(params)
    next.set('status', occupied ?? 'backlog')
    setParams(next, { replace: true })
  }, [ready, occupied, params, setParams])

  const byLane = useMemo(() => {
    const map = Object.fromEntries(LANES.map((l) => [l.id, [] as Card[]])) as Record<LaneId, Card[]>
    cards.forEach((c) => map[c.laneId].push(c))
    return map
  }, [cards])

  useEffect(() => {
    tabsRef.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ inline: 'center', block: 'nearest' })
  }, [tab])

  const rows = byLane[tab]
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE))
  const current = Math.min(page, pages)
  const start = (current - 1) * PAGE_SIZE
  const visible = rows.slice(start, start + PAGE_SIZE)

  function selectTab(id: LaneId) {
    const next = new URLSearchParams(params)
    next.set('status', id)
    setParams(next, { replace: true })
    setPage(1)
    setAdding(false)
  }

  return (
    <div className="min-w-0 flex-1 overflow-y-auto px-4 pt-3 pb-28 md:px-6">
      <div className="mx-auto max-w-[1100px]">
        {/* One tab per status */}
        <div
          ref={tabsRef}
          className="no-scrollbar flex gap-1 overflow-x-auto border-b border-line"
          role="tablist"
          aria-label="Card status"
        >
          {LANES.map((lane) => {
            const active = lane.id === tab
            return (
              <button
                key={lane.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => selectTab(lane.id)}
                className={`-mb-px inline-flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-[13.5px] transition-colors ${
                  active
                    ? 'border-foreground font-semibold text-foreground'
                    : 'border-transparent font-medium text-muted hover:text-foreground'
                }`}
              >
                <span className="h-2 w-2 rounded-full" style={{ background: `var(--lane-${lane.id})` }} />
                {lane.name}
                <span
                  className={`rounded-full px-2 py-[1px] font-mono text-[11px] ${
                    byLane[lane.id].length > 0 && lane.id === 'blocked'
                      ? 'bg-danger font-semibold text-white'
                      : byLane[lane.id].length > 0 && lane.id === 'review'
                        ? 'bg-brand font-semibold text-brand-fg'
                        : active
                          ? 'bg-primary text-primary-fg'
                          : 'bg-bubble text-muted'
                  }`}
                  title={
                    lane.id === 'blocked' && byLane[lane.id].length > 0
                      ? 'Waiting for your reply'
                      : lane.id === 'review' && byLane[lane.id].length > 0
                        ? 'Waiting for your review'
                        : undefined
                  }
                >
                  {byLane[lane.id].length}
                </span>
              </button>
            )
          })}
        </div>

        <div className="mt-4 flex items-center justify-between gap-3">
          {rows.length > 0 ? (
            <p className="text-[12px] text-muted">
              {start + 1}–{start + visible.length} of {rows.length} in {tabName}
            </p>
          ) : (
            <span />
          )}
          <button
            type="button"
            onClick={() => {
              setAdding(true)
              setTitle('')
            }}
            className="inline-flex h-11 items-center gap-1.5 rounded-full border border-line bg-surface px-3.5 text-[13px] font-medium text-foreground hover:bg-hover md:h-8 md:text-[12px]"
          >
            <Plus className="h-3.5 w-3.5" />
            Add card
          </button>
        </div>

        {adding && (
          <form
            className="mt-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (!title.trim()) return
              void addCard(boardId, title.trim(), tab)
              setTitle('')
              setAdding(false)
              setPage(1)
            }}
          >
            <input
              autoFocus
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={(e) => e.key === 'Escape' && setAdding(false)}
              onBlur={() => !title.trim() && setAdding(false)}
              placeholder={`New card in ${tabName}, then Enter`}
              aria-label={`New card in ${tabName}`}
              className="field"
            />
          </form>
        )}

        <div className="mt-3 overflow-hidden rounded-[12px] border border-line bg-surface" role="tabpanel">
          <div
            className={`hidden gap-4 border-b border-line bg-bubble px-4 py-2 text-[12px] font-medium text-muted lg:grid ${COLS}`}
          >
            <span>Task</span>
            <span>Status</span>
            <span>Claimed by</span>
            <span>Labels</span>
          </div>

          {rows.length === 0 && <p className="px-4 py-10 text-center text-[13px] text-subtle">Nothing here yet.</p>}

          {visible.map((card) => {
            const mod = card.moduleId ? modules.find((m) => m.id === card.moduleId) : undefined
            const { agent, state, done } = getCardInfo(card, actors, comments, cards, deps)
            return (
              <div
                key={card.id}
                onClick={() => {
                  setFocused(card.id)
                  onOpen(card.id)
                }}
                className={`flex cursor-pointer flex-col justify-center gap-3 border-b border-line px-4 py-3.5 last:border-b-0 hover:bg-hover lg:grid lg:items-center lg:gap-4 lg:py-2.5 ${COLS} ${
                  focusedId === card.id ? 'bg-hover' : ''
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
                    {mod && (
                      <p className="mt-1 inline-flex items-center gap-1.5 text-[12px] text-subtle" title={`Module: ${mod.name}`}>
                        <ModuleDot module={mod} />
                        <span className="truncate">{mod.name}</span>
                      </p>
                    )}
                    {state && (
                      <p
                        className={`mt-1.5 flex min-w-0 items-center gap-1.5 text-[12px] ${
                          state.kind === 'blocker' ? 'text-foreground' : 'text-subtle'
                        }`}
                      >
                        {state.kind === 'blocker' && (
                          <>
                            <span className="shrink-0 rounded-full bg-danger-soft px-2 py-[1px] text-[11px] font-medium text-danger">
                              Blocker
                            </span>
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

                <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center lg:contents">
                  <div className="relative" onClick={(e) => e.stopPropagation()}>
                    <span
                      className="pointer-events-none absolute top-1/2 left-3 h-2 w-2 -translate-y-1/2 rounded-full"
                      style={{ background: `var(--lane-${card.laneId})` }}
                    />
                    <select
                      value={card.laneId}
                      aria-label={`Status of ${prettyKey(card.key)}`}
                      disabled={Boolean(card.claimedBy)}
                      title={card.claimedBy ? 'Release the claim to change status' : undefined}
                      onChange={(e) => void moveCard(card.id, e.target.value as LaneId, 0)}
                      className="field field-pill w-full max-w-full lg:w-[132px] disabled:opacity-60"
                      style={{ paddingLeft: 28 }}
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
          })}
        </div>

        {pages > 1 && (
          <nav className="mt-4 flex items-center justify-between gap-3" aria-label="Pagination">
            <button
              type="button"
              disabled={current === 1}
              onClick={() => setPage(current - 1)}
              className="inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-[10px] border border-line bg-surface px-3 text-[13px] text-foreground hover:bg-hover disabled:opacity-50 disabled:hover:bg-surface md:h-9"
            >
              <ChevronLeft className="h-4 w-4" />
              <span className="hidden sm:inline">Previous</span>
            </button>
            <div className="flex items-center gap-1">
              {pageWindow(current, pages).map((p, i) =>
                p === '…' ? (
                  <span key={`gap-${i}`} className="px-1 text-subtle">
                    …
                  </span>
                ) : (
                  <button
                    key={p}
                    type="button"
                    aria-current={p === current ? 'page' : undefined}
                    onClick={() => setPage(p)}
                    className={`h-11 min-w-11 rounded-[10px] border px-2 font-mono text-[13px] md:h-9 md:min-w-9 ${
                      p === current
                        ? 'border-primary bg-primary text-primary-fg'
                        : 'border-line bg-surface text-foreground hover:bg-hover'
                    }`}
                  >
                    {p}
                  </button>
                ),
              )}
            </div>
            <button
              type="button"
              disabled={current === pages}
              onClick={() => setPage(current + 1)}
              className="inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-[10px] border border-line bg-surface px-3 text-[13px] text-foreground hover:bg-hover disabled:opacity-50 disabled:hover:bg-surface md:h-9"
            >
              <span className="hidden sm:inline">Next</span>
              <ChevronRight className="h-4 w-4" />
            </button>
          </nav>
        )}
      </div>
    </div>
  )
}
