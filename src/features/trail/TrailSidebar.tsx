import { prettyKey } from '../../lib/format'
import type { Card, Comment } from '../../types'

export function TrailSidebar({
  done,
  decisionN,
  openBlockers,
  pinned,
  cards,
  onOpen,
}: {
  done: number
  decisionN: number
  openBlockers: number
  pinned: Comment[]
  cards: Card[]
  onOpen: (cardId: string, commentId: string) => void
}) {
  return (
    <aside className="sticky top-0 hidden w-[268px] shrink-0 space-y-3 lg:block">
      <div className="rounded-[16px] border border-line bg-surface p-4">
        <p className="mb-3.5 text-[16px] leading-tight font-semibold tracking-[-0.01em]">This project so far</p>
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
        <p className="mb-3 text-[16px] leading-tight font-semibold tracking-[-0.01em]">Pinned decisions</p>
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
                      if (card) onOpen(card.id, c.id)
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
  )
}
