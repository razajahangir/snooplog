import { Send } from 'lucide-react'
import { useState, type RefObject } from 'react'
import { relativeTime } from '../../lib/time'
import type { Actor, Card, Comment } from '../../types'
import { useApp } from '../../store/app'

export function CardThread({
  card,
  comments,
  actors,
  highlight,
  highlightRef,
  replyRef,
}: {
  card: Card
  comments: Comment[]
  actors: Actor[]
  highlight: string | null
  highlightRef: RefObject<HTMLDivElement | null>
  replyRef: RefObject<HTMLInputElement | null>
}) {
  const post = useApp((s) => s.postComment)
  const resolveBlocker = useApp((s) => s.resolveBlocker)
  const toast = useApp((s) => s.toast)

  return (
    <div>
      <div className="mb-2.5 flex items-center justify-between">
        <span className="text-[12px] font-semibold text-foreground">Thread</span>
        <span className="font-mono text-[11px] text-subtle">
          {comments.length} {comments.length === 1 ? 'message' : 'messages'}
        </span>
      </div>
      <div className="space-y-2.5">
        {comments.length === 0 && (
          <p className="rounded-[12px] border border-dashed border-line px-3 py-4 text-center text-[12px] text-subtle">
            No notes yet. Decisions and blockers posted here appear in the Trail.
          </p>
        )}
        {comments.map((m) => (
          <ThreadMessage
            key={m.id}
            message={m}
            actors={actors}
            highlight={m.id === highlight}
            highlightRef={highlightRef}
            replyRef={replyRef}
            onResolve={() => void resolveBlocker(m.id)}
            onReply={(body) => {
              void post(card.id, body, 'message')
              toast('Reply sent to agent')
            }}
          />
        ))}
      </div>
    </div>
  )
}

function ThreadMessage({
  message: m,
  actors,
  highlight,
  highlightRef,
  replyRef,
  onResolve,
  onReply,
}: {
  message: Comment
  actors: Actor[]
  highlight: boolean
  highlightRef: RefObject<HTMLDivElement | null>
  replyRef: RefObject<HTMLInputElement | null>
  onResolve: () => void
  onReply: (body: string) => void
}) {
  const who = actors.find((a) => a.id === m.actorId)
  const isAgent = who?.kind === 'agent'
  const open = m.kind === 'blocker' && !m.resolvedAt
  const resolver = actors.find((a) => a.id === m.resolvedBy)

  return (
    <div
      ref={highlight ? highlightRef : undefined}
      className={`rounded-[12px] border px-3 py-2.5 text-[13px] ${highlight ? 'ring-2 ring-brand' : ''} ${
        open ? 'border-danger bg-surface' : isAgent ? 'ml-4 border-line bg-code' : 'mr-4 border-line bg-bubble'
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
          <span className="rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-medium text-foreground">Decision</span>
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
          onClick={onResolve}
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
            if (reply) onReply(reply)
            e.currentTarget.reset()
          }}
        >
          <input ref={replyRef} name="reply" placeholder="Reply to unblock agent…" className="field" />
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
}

export function ThreadComposer({ cardId }: { cardId: string }) {
  const post = useApp((s) => s.postComment)
  const [draft, setDraft] = useState('')
  const [kind, setKind] = useState<'message' | 'blocker' | 'decision'>('message')
  const [why, setWhy] = useState('')

  return (
    <form
      className="border-t border-line px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
      onSubmit={(e) => {
        e.preventDefault()
        if (!draft.trim()) return
        void post(cardId, draft.trim(), kind, why)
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
  )
}
