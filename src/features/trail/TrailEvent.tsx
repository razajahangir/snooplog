import { VersionChip } from '../../components/VersionChip'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import type { Actor, Card, TrailEvent as TrailEventType } from '../../types'

function dotColor(e: TrailEventType, kind: string | undefined) {
  if (e.type === 'blocker' || e.type === 'locked_move') return 'var(--danger)'
  if (e.type === 'decision') return 'var(--foreground)'
  if (e.type === 'claimed' || e.type === 'branch_pushed') return 'var(--brand)'
  if (e.type === 'card_moved') return 'var(--lane-todo)'
  if (kind === 'human') return 'var(--lane-backlog)'
  return 'var(--lane-review)'
}

export function TrailEvent({
  event: e,
  who,
  card,
  latest,
  onOpen,
}: {
  event: TrailEventType
  who: Actor | undefined
  card: Card | undefined
  latest: boolean
  onOpen: () => void
}) {
  return (
    <li className="relative mb-3 pl-6">
      <span
        className="absolute top-4 -left-[5px] h-2.5 w-2.5 rounded-full ring-2 ring-background"
        style={{ background: dotColor(e, who?.kind) }}
      />
      <button
        type="button"
        className={`w-full min-w-0 rounded-[12px] border bg-surface p-3.5 text-left transition-colors hover:bg-hover ${
          e.type === 'blocker' || e.type === 'locked_move' ? 'border-danger' : latest ? 'border-brand' : 'border-line'
        }`}
        onClick={onOpen}
      >
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            {e.type === 'decision' && <DecisionBody event={e} who={who} card={card} />}
            {e.type === 'blocker' && <BlockerBody event={e} who={who} card={card} />}
            {e.type === 'claimed' && <ClaimedBody event={e} who={who} card={card} />}
            {e.type !== 'decision' && e.type !== 'blocker' && e.type !== 'claimed' && (
              <OtherBody event={e} who={who} card={card} />
            )}
          </div>
          <span className="shrink-0 font-mono text-[11px] text-subtle">{relativeTime(e.at)}</span>
        </div>
      </button>
    </li>
  )
}

function DecisionBody({ event: e, who, card }: { event: TrailEventType; who: Actor | undefined; card: Card | undefined }) {
  return (
    <>
      <p className="mb-1 flex flex-wrap items-center gap-1.5 text-[12px] text-muted">
        <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-foreground">Decision</span>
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
  )
}

function BlockerBody({ event: e, who, card }: { event: TrailEventType; who: Actor | undefined; card: Card | undefined }) {
  return (
    <>
      <p className="mb-1 flex flex-wrap items-center gap-1.5 text-[12px] text-muted">
        <span className="rounded-full bg-danger-soft px-2 py-0.5 text-[11px] font-medium text-danger">Blocker</span>
        <span className="font-medium text-foreground">{who?.name}</span>
        {card && (
          <span>
            asked on <span className="font-mono text-[11px]">{prettyKey(card.key)}</span>
          </span>
        )}
      </p>
      <p className="text-[14.5px] font-medium break-words text-foreground">{e.summary}</p>
    </>
  )
}

function ClaimedBody({ event: e, who, card }: { event: TrailEventType; who: Actor | undefined; card: Card | undefined }) {
  return (
    <>
      <p className="text-[13px]">
        <span className="font-medium text-brand">{who?.name}</span>
        <span className="text-muted"> claimed </span>
        {card && <span className="font-mono text-[12px] text-foreground">{prettyKey(card.key)}</span>}
      </p>
      {e.detail && <p className="mt-1 text-[14.5px] font-medium">{e.detail}</p>}
    </>
  )
}

function OtherBody({ event: e, who, card }: { event: TrailEventType; who: Actor | undefined; card: Card | undefined }) {
  return (
    <>
      <p className="flex flex-wrap items-center gap-1.5 text-[13px]">
        {e.type === 'plan_version' && e.version && <VersionChip version={e.version} />}
        <span className={`font-medium ${who?.kind === 'agent' ? 'text-brand' : 'text-foreground'}`}>{who?.name}</span>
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
  )
}
