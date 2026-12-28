import { Check, Copy, GitBranch, Lock } from 'lucide-react'
import { useState } from 'react'
import { prettyKey } from '../../lib/format'
import { LABEL_COLORS, LANES, type Actor, type Card, type Label, type LaneId } from '../../types'

export function MetaLabel({ children }: { children: React.ReactNode }) {
  return <span className="mb-2 block text-[12px] font-medium text-muted">{children}</span>
}

export function CardOverview({
  card,
  agents,
  boardLabels,
  waitingOn,
  copied,
  onDescription,
  onMove,
  onClaim,
  onToggleLabel,
  onCopyBranch,
  onPatch,
}: {
  card: Card
  agents: Actor[]
  boardLabels: Label[]
  waitingOn: Card[]
  copied: boolean
  onDescription: (description: string) => void
  onMove: (lane: LaneId) => void
  onClaim: (id: string | null) => void
  onToggleLabel: (lb: Label) => void
  onCopyBranch: () => void
  onPatch: (patch: Partial<Card>) => void
}) {
  return (
    <div className="space-y-4">
      <div>
        <MetaLabel>Description</MetaLabel>
        <textarea
          rows={4}
          value={card.description}
          onChange={(e) => onDescription(e.target.value)}
          placeholder="Add context so humans and agents know the intent…"
          className="field resize-none"
        />
      </div>
      <OverviewFields
        card={card}
        agents={agents}
        boardLabels={boardLabels}
        waitingOn={waitingOn}
        copied={copied}
        onMove={onMove}
        onClaim={onClaim}
        onToggleLabel={onToggleLabel}
        onCopyBranch={onCopyBranch}
        onPatch={onPatch}
      />
    </div>
  )
}

function OverviewFields({
  card,
  agents,
  boardLabels,
  waitingOn,
  copied,
  onMove,
  onClaim,
  onToggleLabel,
  onCopyBranch,
  onPatch,
}: {
  card: Card
  agents: Actor[]
  boardLabels: Label[]
  waitingOn: Card[]
  copied: boolean
  onMove: (lane: LaneId) => void
  onClaim: (id: string | null) => void
  onToggleLabel: (lb: Label) => void
  onCopyBranch: () => void
  onPatch: (patch: Partial<Card>) => void
}) {
  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-[12px] border border-line bg-panel p-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:gap-x-4">
          <label className="block min-w-0">
            <MetaLabel>Status</MetaLabel>
            <select
              value={card.laneId}
              onChange={(e) => onMove(e.target.value as LaneId)}
              className="field text-foreground"
              style={{
                backgroundColor: `color-mix(in srgb, var(--lane-${card.laneId}) 18%, var(--surface))`,
                borderColor: `color-mix(in srgb, var(--lane-${card.laneId}) 55%, var(--line))`,
                color: 'var(--foreground)',
              }}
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
                const colors = LABEL_COLORS[lb.color] ?? LABEL_COLORS.gray
                return (
                  <button
                    key={lb.id}
                    type="button"
                    onClick={() => onToggleLabel(lb)}
                    className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] transition-colors md:min-h-0 md:py-1.5 md:text-[12px] ${
                      active ? 'font-medium' : 'bg-surface text-subtle hover:bg-hover'
                    }`}
                    style={
                      active
                        ? { background: colors.bg, color: colors.fg, borderColor: colors.dot }
                        : { borderColor: colors.dot }
                    }
                  >
                    {lb.name}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            aria-pressed={card.later}
            onClick={() => onPatch({ later: !card.later })}
            className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] md:min-h-0 md:py-1.5 md:text-[12px] ${
              card.later ? 'border-brand bg-brand/10 font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'
            }`}
          >
            Later
          </button>
          <button
            type="button"
            aria-pressed={card.ownerTask}
            onClick={() => onPatch({ ownerTask: !card.ownerTask })}
            className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] md:min-h-0 md:py-1.5 md:text-[12px] ${
              card.ownerTask ? 'border-brand bg-brand/10 font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'
            }`}
          >
            Owner's task
          </button>
        </div>
      </div>

      {(card.laneId === 'review' || card.reviewNote || card.reviewUrl) && (
        <ReviewFields key={card.id} card={card} onPatch={onPatch} />
      )}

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

function ReviewFields({ card, onPatch }: { card: Card; onPatch: (patch: Partial<Card>) => void }) {
  const [note, setNote] = useState(card.reviewNote ?? '')
  const [url, setUrl] = useState(card.reviewUrl ?? '')
  return (
    <div className="space-y-3">
      <label className="block">
        <MetaLabel>What to check</MetaLabel>
        <input
          value={note}
          onChange={(e) => setNote(e.target.value)}
          onBlur={() => onPatch({ reviewNote: note.trim() || null })}
          placeholder="One line for the human reviewer"
          className="field"
        />
      </label>
      <label className="block">
        <MetaLabel>Review link</MetaLabel>
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onBlur={() => {
            const clean = url.trim()
            if (!clean || clean.startsWith('http://') || clean.startsWith('https://')) {
              onPatch({ reviewUrl: clean || null })
            }
          }}
          placeholder="https://"
          className="field"
        />
      </label>
    </div>
  )
}
