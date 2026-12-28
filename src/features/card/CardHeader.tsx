import { Trash2, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { prettyKey } from '../../lib/format'
import type { Card, Comment, Dependency } from '../../types'
import { CARD_TABS, type CardTab } from './cardTabs'
import { fitTitle } from './useDrawerChrome'

export function CardHeader({
  card,
  onTitle,
  onDelete,
  onClose,
}: {
  card: Card
  onTitle: (title: string) => void
  onDelete: () => void
  onClose: () => void
}) {
  const titleRef = useRef<HTMLTextAreaElement | null>(null)
  useEffect(() => {
    fitTitle(titleRef.current)
  }, [card.id, card.title])

  return (
    <header className="flex items-start gap-3 border-b border-line px-4 py-3 md:px-6 md:py-4">
      <div className="min-w-0 flex-1">
        <span className="font-mono text-[11px] text-subtle">{prettyKey(card.key)}</span>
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
        <textarea
          ref={titleRef}
          value={card.title}
          onChange={(e) => {
            fitTitle(e.currentTarget)
            onTitle(e.target.value)
          }}
          aria-label="Card title"
          rows={1}
          className="mt-0.5 w-full resize-none overflow-hidden bg-transparent text-[16px] leading-snug font-semibold tracking-[-0.01em] break-words text-foreground md:text-[17px]"
        />
      </div>
      {(card.laneId === 'backlog' || card.laneId === 'todo') && (
        <button
          type="button"
          onClick={onDelete}
          className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-danger md:h-8 md:w-8"
          aria-label="Delete card"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      )}
      <button
        type="button"
        onClick={onClose}
        className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-foreground md:h-8 md:w-8"
        aria-label="Close"
      >
        <X className="h-4 w-4" />
      </button>
    </header>
  )
}

export function CardTabs({
  card,
  comments,
  deps,
  tab,
  openBlocker,
  onTab,
}: {
  card: Card
  comments: Comment[]
  deps: Dependency[]
  tab: CardTab
  openBlocker: boolean
  onTab: (tab: CardTab) => void
}) {
  return (
    <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-line px-3 no-scrollbar md:px-4" role="tablist" aria-label="Card sections">
      {CARD_TABS.map(([id, label]) => {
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
            onClick={() => onTab(id)}
            className={`-mb-px inline-flex min-h-11 shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-[13px] transition-colors md:min-h-0 ${
              tab === id ? 'border-brand font-semibold text-foreground' : 'border-transparent font-medium text-muted hover:text-foreground'
            }`}
          >
            {label}
            {count > 0 && (
              <span
                className={`rounded-full px-1.5 py-[1px] font-mono text-[11px] ${
                  alert ? 'bg-danger text-primary-fg' : 'bg-bubble text-muted'
                }`}
              >
                {count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
