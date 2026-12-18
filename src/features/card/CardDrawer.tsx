import { Check, Copy, GitBranch, Lock, Send, Trash2, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { openDependencies } from '../../lib/deps'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { LANES, type Actor, type Card, type Label, type LaneId } from '../../types'
import { useApp } from '../../store/app'
import { GlassPanel } from '../../components/GlassPanel'
import { AcceptanceList } from './AcceptanceList'
import { ContextTab } from './ContextTab'

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
const NO_LABELS: Label[] = []

type Tab = 'overview' | 'brief' | 'context' | 'thread'
const TABS: [Tab, string][] = [
  ['overview', 'Overview'],
  ['brief', 'Brief'],
  ['context', 'Context'],
  ['thread', 'Thread'],
]

export function CardDrawer({
  cardId,
  focusReply = false,
  onClose,
}: {
  cardId: string | null
  focusReply?: boolean
  onClose: () => void
}) {
  const card = useApp((s) => s.cards.find((c) => c.id === cardId))
  const comments = useApp((s) => s.comments)
    .filter((c) => c.cardId === cardId)
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
  const actors = useApp((s) => s.actors)
  const post = useApp((s) => s.postComment)
  const patch = useApp((s) => s.patchCard)
  const moveCard = useApp((s) => s.moveCard)
  const claimCard = useApp((s) => s.claimCard)
  const removeCard = useApp((s) => s.removeCard)
  const toggleLabel = useApp((s) => s.toggleLabel)
  const boardLabels = useApp((s) => s.boards.find((b) => b.id === card?.boardId)?.labels ?? NO_LABELS)
  const toast = useApp((s) => s.toast)
  const allCards = useApp((s) => s.cards)
  const deps = useApp((s) => s.dependencies)
  const resolveBlocker = useApp((s) => s.resolveBlocker)
  const highlightId = useApp((s) => s.highlightCommentId)
  const setHighlight = useApp((s) => s.setHighlightComment)
  const highlight = highlightId && comments.some((c) => c.id === highlightId) ? highlightId : null

  const [draft, setDraft] = useState('')
  const [kind, setKind] = useState<'message' | 'blocker' | 'decision'>('message')
  const [why, setWhy] = useState('')
  const [copied, setCopied] = useState(false)
  const [tabState, setTabState] = useState<{ id: string | null; tab: Tab } | null>(null)
  const tab: Tab = tabState && tabState.id === cardId ? tabState.tab : focusReply || highlight ? 'thread' : 'overview'
  const openBlocker = card?.laneId !== 'done' && comments.some((c) => c.kind === 'blocker' && !c.resolvedAt)
  const replyRef = useRef<HTMLInputElement | null>(null)
  const highlightRef = useRef<HTMLDivElement | null>(null)
  const drawerRef = useRef<HTMLElement | null>(null)
  const titleRef = useRef<HTMLTextAreaElement | null>(null)

  useEffect(() => {
    if (highlight && tab === 'thread') highlightRef.current?.scrollIntoView({ block: 'center' })
  }, [highlight, tab])

  useEffect(() => {
    if (!card) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        setHighlight(null)
        onClose()
        return
      }
      if (e.key !== 'Tab' || !drawerRef.current) return
      const nodes = [...drawerRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
        (el) => el.tabIndex !== -1 && !el.hasAttribute('disabled') && !el.closest('[inert]'),
      )
      if (nodes.length === 0) return
      const first = nodes[0]
      const last = nodes[nodes.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      document.body.style.overflow = prev
      window.removeEventListener('keydown', onKey)
    }
  }, [card, onClose, setHighlight])

  useEffect(() => {
    if (focusReply && card) {
      window.setTimeout(() => replyRef.current?.focus(), 180)
    }
  }, [focusReply, card])

  useEffect(() => {
    const el = titleRef.current
    if (!el) return
    el.style.height = '0px'
    el.style.height = `${el.scrollHeight}px`
  }, [card?.id, card?.title])

  function close() {
    setHighlight(null)
    onClose()
  }

  const agents = actors.filter((a) => a.kind === 'agent')
  const claimed = actors.find((a) => a.id === card?.claimedBy)
  const locked = Boolean(card?.claimedBy)
  const waitingOn = card ? openDependencies(deps, allCards, card.id) : []

  if (typeof document === 'undefined') return null

  return createPortal(
    <AnimatePresence>
      {card && (
        <div className="fixed inset-0 z-40 flex items-end justify-center md:items-center md:p-6">
          <motion.button
            type="button"
            tabIndex={-1}
            aria-label="Close card"
            className="absolute inset-0 bg-[#151a17]/14 backdrop-blur-[8px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={close}
          />
          <motion.aside
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-label={`${prettyKey(card.key)} details`}
            className="relative flex max-h-[min(94svh,100%)] w-full max-w-[720px] flex-col md:max-h-[min(88svh,720px)]"
            initial={{ y: 48, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 32, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <GlassPanel
              opaque
              modal
              className="flex max-h-full min-h-0 w-full flex-col overflow-hidden rounded-t-[24px] bg-surface pb-[env(safe-area-inset-bottom)] md:rounded-[26px]"
            >
            <div className="flex justify-center pt-2 md:hidden" aria-hidden>
              <span className="h-1 w-10 rounded-full bg-line" />
            </div>
            <header className="flex items-start gap-3 border-b border-line px-4 py-3 md:px-6 md:py-5">
              <div className="min-w-0 flex-1">
                <span className="font-mono text-[11px] text-subtle">{prettyKey(card.key)}</span>
                <textarea
                  ref={titleRef}
                  value={card.title}
                  onChange={(e) => {
                    const el = e.currentTarget
                    el.style.height = '0px'
                    el.style.height = `${el.scrollHeight}px`
                    void patch(card.id, { title: e.target.value })
                  }}
                  readOnly={locked}
                  aria-label="Card title"
                  rows={1}
                  className={`mt-0.5 w-full resize-none overflow-hidden bg-transparent font-serif text-[18px] leading-snug font-medium break-words text-foreground md:text-[20px] ${locked ? 'cursor-default' : ''}`}
                />
              </div>
              {locked && (
                <button
                  type="button"
                  onClick={() => void claimCard(card.id, null)}
                  className="inline-flex h-11 shrink-0 items-center rounded-full border border-line px-3 text-[12px] font-medium text-foreground hover:bg-hover md:h-8"
                >
                  Release claim
                </button>
              )}
              {(card.laneId === 'backlog' || card.laneId === 'todo') && !locked && (
                <button
                  type="button"
                  onClick={() => {
                    if (!window.confirm(`Delete ${prettyKey(card.key)}? This cannot be undone.`)) return
                    void removeCard(card.id).then(close)
                  }}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-danger md:h-8 md:w-8"
                  aria-label="Delete card"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
              <button
                type="button"
                onClick={close}
                className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-foreground md:h-8 md:w-8"
                aria-label="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </header>

            <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-line px-3 no-scrollbar md:px-4" role="tablist" aria-label="Card sections">
              {TABS.map(([id, label]) => {
                const count =
                  id === 'brief'
                    ? card.acceptance.length
                    : id === 'context'
                      ? deps.filter((d) => d.cardId === card.id).length + card.links.length + (card.branch ? 1 : 0)
                      : id === 'thread'
                        ? comments.length
                        : 0
                const alert = id === 'thread' && openBlocker
                return (
                  <button
                    key={id}
                    type="button"
                    role="tab"
                    aria-selected={tab === id}
                    onClick={() => setTabState({ id: cardId, tab: id })}
                    className={`-mb-px inline-flex min-h-11 shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-[13px] transition-colors md:min-h-0 ${
                      tab === id
                        ? 'border-foreground font-semibold text-foreground'
                        : 'border-transparent font-medium text-muted hover:text-foreground'
                    }`}
                  >
                    {label}
                    {count > 0 && (
                      <span
                        className={`rounded-full px-1.5 py-[1px] font-mono text-[11px] ${
                          alert ? 'bg-danger text-white' : 'bg-bubble text-muted'
                        }`}
                      >
                        {count}
                      </span>
                    )}
                  </button>
                )
              })}
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 md:px-6 md:py-6" role="tabpanel">
              {locked && tab !== 'thread' && (
                <p className="mb-5 rounded-[12px] border border-line bg-bubble px-3.5 py-3 text-[13px] leading-snug text-muted">
                  Claimed by <span className="font-medium text-foreground">{claimed?.name ?? 'an agent'}</span>
                  {card.claimedAt ? ` · ${relativeTime(card.claimedAt)}` : ''}. Release the claim to edit.
                </p>
              )}
              <div className={locked && tab !== 'thread' && tab !== 'overview' ? 'opacity-60' : undefined} inert={locked && tab !== 'thread' && tab !== 'overview' ? true : undefined}>
              {tab === 'overview' && (
                <div className="space-y-7">
                  <div>
                    <MetaLabel>Description</MetaLabel>
                    <textarea
                      rows={4}
                      readOnly={locked}
                      value={card.description}
                      onChange={(e) => void patch(card.id, { description: e.target.value })}
                      placeholder="Add context so humans and agents know the intent…"
                      className={`field ${locked ? 'cursor-default' : ''}`}
                    />
                  </div>
                  <div className={locked ? 'opacity-60' : undefined} inert={locked ? true : undefined}>
                  <OverviewFields
                    card={card}
                    agents={agents}
                    locked={locked}
                    boardLabels={boardLabels}
                    waitingOn={waitingOn}
                    copied={copied}
                    onMove={(lane) => void moveCard(card.id, lane, 0)}
                    onClaim={(id) => void claimCard(card.id, id)}
                    onToggleLabel={(lb) => void toggleLabel(card.id, lb)}
                    onCopyBranch={() => {
                      void navigator.clipboard.writeText(card.branch ?? '')
                      setCopied(true)
                      toast('Branch copied')
                      window.setTimeout(() => setCopied(false), 1800)
                    }}
                  />
                  </div>
                </div>
              )}
              {tab === 'brief' && (
                <AcceptanceList items={card.acceptance} onChange={(acceptance) => void patch(card.id, { acceptance })} />
              )}
              {tab === 'context' && <ContextTab card={card} />}
              {tab === 'thread' && (
              <div>
                <div className="mb-2.5 flex items-center justify-between">
                  <span className="text-[12px] font-semibold text-foreground">Thread</span>
                  <span className="font-mono text-[11px] text-subtle">{comments.length} messages</span>
                </div>
                <div className="space-y-2.5">
                  {comments.length === 0 && (
                    <p className="rounded-[12px] border border-dashed border-line px-3 py-4 text-center text-[12px] text-subtle">
                      No notes yet. Decisions and blockers posted here appear in the Trail.
                    </p>
                  )}
                  {comments.map((m) => {
                    const who = actors.find((a) => a.id === m.actorId)
                    const isAgent = who?.kind === 'agent'
                    const open = m.kind === 'blocker' && !m.resolvedAt
                    const resolver = actors.find((a) => a.id === m.resolvedBy)
                    return (
                      <div
                        key={m.id}
                        ref={m.id === highlight ? highlightRef : undefined}
                        className={`rounded-[12px] border px-3 py-2.5 text-[13px] ${m.id === highlight ? 'ring-2 ring-brand' : ''} ${
                          open
                            ? 'border-danger bg-surface'
                            : isAgent
                              ? 'ml-4 border-line bg-code'
                              : 'mr-4 border-line bg-bubble'
                        }`}
                      >
                        <div className="mb-1 flex items-center gap-1.5 text-[11px] text-subtle">
                          <span
                            className={`grid h-5 w-5 place-items-center rounded-full font-mono text-[10px] font-medium ${
                              isAgent ? 'bg-primary text-primary-fg' : 'bg-surface text-foreground'
                            }`}
                          >
                            {who?.initials ?? '?'}
                          </span>
                          <span className={`font-medium ${isAgent ? 'text-brand' : 'text-foreground'}`}>{who?.name}</span>
                          <span className="font-mono">{relativeTime(m.createdAt)}</span>
                          {m.kind === 'blocker' && (
                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                                open ? 'bg-danger-soft text-danger' : 'bg-bubble text-muted'
                              }`}
                            >
                              {open ? 'Blocker' : 'Blocker · resolved'}
                            </span>
                          )}
                          {m.kind === 'decision' && (
                            <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-foreground">
                              Decision
                            </span>
                          )}
                        </div>
                        <p className={`leading-snug break-words ${open || m.kind !== 'blocker' ? 'text-foreground' : 'text-muted'}`}>{m.body}</p>
                        {m.kind === 'decision' && m.reason && (
                          <p className="mt-1 text-[12px] leading-snug text-muted">
                            <span className="font-medium">Why:</span> {m.reason}
                          </p>
                        )}
                        {m.kind === 'blocker' && m.resolvedAt && (
                          <p className="mt-1.5 text-[11px] text-subtle">
                            Resolved by {resolver?.name ?? 'someone'} · {relativeTime(m.resolvedAt)}
                          </p>
                        )}
                        {open && (
                          <button
                            type="button"
                            onClick={() => void resolveBlocker(m.id)}
                            className="mt-2 inline-flex min-h-11 items-center gap-1.5 rounded-full border border-line bg-surface px-3.5 text-[13px] font-medium text-foreground hover:bg-hover md:min-h-0 md:h-7 md:text-[12px]"
                          >
                            Mark resolved
                          </button>
                        )}
                        {open && (
                          <form
                            className="mt-2.5 flex flex-col gap-1.5 sm:flex-row"
                            onSubmit={(e) => {
                              e.preventDefault()
                              const data = new FormData(e.currentTarget)
                              const reply = String(data.get('reply') ?? '').trim()
                              if (reply) {
                                void post(card.id, reply, 'message')
                                toast('Reply sent to agent')
                              }
                              e.currentTarget.reset()
                            }}
                          >
                            <input
                              ref={replyRef}
                              name="reply"
                              placeholder="Reply to unblock agent…"
                              className="field"
                            />
                            <button
                              type="submit"
                              className="inline-flex min-h-11 items-center justify-center rounded-[10px] bg-primary px-3 text-[13px] font-medium text-primary-fg md:min-h-0 md:px-3 md:py-1.5 md:text-[12px]"
                            >
                              Reply
                            </button>
                          </form>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
              )}
              </div>
            </div>

            {tab === 'thread' && (
            <form
              className="border-t border-line px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
              onSubmit={(e) => {
                e.preventDefault()
                if (!draft.trim()) return
                void post(card.id, draft.trim(), kind, why)
                setDraft('')
                setWhy('')
              }}
            >
              <div className="mb-2 flex gap-1.5 text-[11px]">
                {(['message', 'decision', 'blocker'] as const).map((k) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setKind(k)}
                    className={`inline-flex min-h-11 items-center rounded-full px-3.5 capitalize transition-colors md:min-h-0 md:px-2.5 md:py-0.5 ${
                      kind === k ? 'bg-primary font-medium text-primary-fg' : 'bg-bubble text-muted hover:bg-hover'
                    }`}
                  >
                    {k}
                  </button>
                ))}
              </div>
              {kind === 'decision' && (
                <input
                  value={why}
                  onChange={(e) => setWhy(e.target.value)}
                  placeholder="Why?"
                  aria-label="Why?"
                  maxLength={200}
                  className="field mb-2"
                />
              )}
              <div className="flex gap-2">
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder={
                    kind === 'decision'
                      ? 'What was decided…'
                      : kind === 'blocker'
                        ? 'Describe what is blocked…'
                        : 'Leave a note…'
                  }
                  className="field"
                />
                <button
                  type="submit"
                  aria-label="Send"
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] bg-primary text-primary-fg hover:opacity-90 md:h-9 md:w-9"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </div>
            </form>
            )}
            </GlassPanel>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  )
}

function MetaLabel({ children }: { children: React.ReactNode }) {
  return <span className="mb-2 block text-[12px] font-medium text-muted">{children}</span>
}

function OverviewFields({
  card,
  agents,
  boardLabels,
  waitingOn,
  copied,
  locked,
  onMove,
  onClaim,
  onToggleLabel,
  onCopyBranch,
}: {
  card: Card
  agents: Actor[]
  boardLabels: Label[]
  waitingOn: Card[]
  copied: boolean
  locked: boolean
  onMove: (lane: LaneId) => void
  onClaim: (id: string | null) => void
  onToggleLabel: (lb: Label) => void
  onCopyBranch: () => void
}) {
  return (
    <div className="space-y-7">
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 sm:gap-x-8">
        <label className="block min-w-0">
          <MetaLabel>Status</MetaLabel>
          <select
            value={card.laneId}
            disabled={locked}
            title={locked ? 'Release the claim to change status' : undefined}
            onChange={(e) => onMove(e.target.value as LaneId)}
            className="field"
          >
            {LANES.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </label>

        <label className="block min-w-0">
          <MetaLabel>Claimed by</MetaLabel>
          <select
            value={card.claimedBy ?? ''}
            disabled={locked}
            title={locked ? 'Release the claim to choose someone else' : undefined}
            onChange={(e) => onClaim(e.target.value || null)}
            className="field"
          >
            <option value="">Unclaimed</option>
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div>
        <MetaLabel>Labels</MetaLabel>
        {boardLabels.length === 0 ? (
          <p className="text-[13px] text-subtle">No labels on this board yet.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {boardLabels.map((lb) => {
              const active = card.labels.some((l) => l.id === lb.id)
              return (
                <button
                  key={lb.id}
                  type="button"
                  onClick={() => onToggleLabel(lb)}
                  className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] transition-colors md:min-h-0 md:py-1.5 md:text-[12px] ${
                    active
                      ? 'border-brand bg-brand-soft font-medium text-foreground'
                      : 'border-line bg-surface text-subtle hover:bg-hover'
                  }`}
                >
                  {lb.name}
                </button>
              )
            })}
          </div>
        )}
      </div>

      {waitingOn.length > 0 && (
        <div>
          <MetaLabel>Waiting on</MetaLabel>
          <ul className="space-y-2">
            {waitingOn.map((c) => (
              <li
                key={c.id}
                className="flex flex-wrap items-start gap-x-3 gap-y-1 rounded-[12px] border border-line bg-panel px-3.5 py-3"
              >
                <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-subtle" />
                <span className="shrink-0 font-mono text-[11px] leading-5 text-subtle">{prettyKey(c.key)}</span>
                <span className="min-w-0 flex-1 text-[13px] leading-snug text-foreground">{c.title}</span>
                <span className="w-full text-[11px] text-subtle sm:ml-auto sm:w-auto sm:self-center">
                  {LANES.find((l) => l.id === c.laneId)?.name}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {card.branch && (
        <div>
          <MetaLabel>Git branch</MetaLabel>
          <div className="flex items-center gap-3 rounded-[12px] border border-line bg-code px-3.5 py-3 font-mono text-[12px] text-foreground">
            <GitBranch className="h-4 w-4 shrink-0 text-subtle" />
            <span className="min-w-0 flex-1 break-all">{card.branch}</span>
            <button
              type="button"
              className="inline-flex min-h-11 shrink-0 items-center gap-1 rounded-full bg-surface px-3 font-sans text-[12px] text-muted hover:bg-hover hover:text-foreground md:min-h-0 md:px-2.5 md:py-1 md:text-[11px]"
              aria-label="Copy branch"
              onClick={onCopyBranch}
            >
              {copied ? <Check className="h-3 w-3 text-brand" /> : <Copy className="h-3 w-3" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
