import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { EmptyState } from '../../components/EmptyState'
import { CardDrawer } from '../card/CardDrawer'
import { useApp } from '../../store/app'
import { TrailEvent } from './TrailEvent'
import { TrailFilters } from './TrailFilters'
import { TrailSidebar } from './TrailSidebar'

export function TrailPage() {
  const { boardId = '' } = useParams()
  const events = useApp((s) => s.events).filter((e) => e.boardId === boardId)
  const cards = useApp((s) => s.cards).filter((c) => c.boardId === boardId)
  const comments = useApp((s) => s.comments)
  const actors = useApp((s) => s.actors)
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

  function openCard(cardId: string, commentId: string | null) {
    setHighlight(commentId)
    setParams({ card: cardId })
  }

  return (
    <div className="mx-auto flex max-w-6xl items-start gap-8">
      <div className="min-w-0 flex-1 pb-16">
        <h1 className="page-title mb-4">Trail</h1>
        <TrailFilters
          kind={kind}
          actorFilter={actorFilter}
          cardFilter={cardFilter}
          decisionN={decisionN}
          blockerN={blockerN}
          agents={agents}
          humans={humans}
          cards={cards}
          onKind={setKind}
          onActor={setActorFilter}
          onCard={setCardFilter}
        />

        {filtered.length === 0 ? (
          <EmptyState
            title="Nothing to sniff yet"
            body="No events match these filters."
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
            {filtered.map((e, i) => (
              <TrailEvent
                key={e.id}
                event={e}
                who={actors.find((a) => a.id === e.actorId)}
                card={cards.find((c) => c.id === e.cardId)}
                latest={i === 0 && e.type === 'claimed'}
                onOpen={() => {
                  if (e.cardId) openCard(e.cardId, e.commentId)
                }}
              />
            ))}
          </ol>
        )}
      </div>

      <TrailSidebar
        done={done}
        decisionN={decisionN}
        openBlockers={openBlockers}
        pinned={pinned}
        cards={cards}
        onOpen={openCard}
      />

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
