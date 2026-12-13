import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ActivityFeed } from '../../components/ActivityFeed'
import { EmptyState } from '../../components/EmptyState'
import { useApp } from '../../store/app'
import { CardDrawer } from '../card/CardDrawer'
import { ListView } from './ListView'

export function BoardPage() {
  const { boardId = '' } = useParams()
  const allCards = useApp((s) => s.cards)
  const cards = allCards.filter((c) => c.boardId === boardId).sort((a, b) => a.position - b.position)
  const addCard = useApp((s) => s.addCard)
  const ready = useApp((s) => s.ready)
  const [params, setParams] = useSearchParams()
  const nav = useNavigate()
  const openId = params.get('card')
  const focusReply = params.get('reply') === '1'

  if (!ready) {
    return (
      <div className="mx-auto max-w-[1280px] space-y-3 px-4 pt-6 md:px-6">
        <div className="skel h-10" />
        <div className="skel h-[52vh]" />
      </div>
    )
  }

  if (cards.length === 0) {
    return (
      <div className="grid h-[calc(100svh-8rem)] place-items-center px-4 md:h-[calc(100svh-6rem)]">
        <EmptyState
          title="Nothing to sniff yet"
          body="Add your first card, or ask your agent to create cards from the plan."
          action={
            <div className="mt-1 flex flex-wrap justify-center gap-2">
              <button
                type="button"
                className="rounded-full bg-primary px-4 py-2 text-[13px] font-medium text-primary-fg hover:opacity-90"
                onClick={() => void addCard(boardId, 'Set up project scaffolding', 'todo')}
              >
                + Add first card
              </button>
              <button
                type="button"
                className="rounded-full border border-line bg-surface px-4 py-2 text-[13px] text-muted hover:bg-hover"
                onClick={() => nav(`/b/${boardId}/plan`)}
              >
                Open plan
              </button>
            </div>
          }
        />
      </div>
    )
  }

  return (
    <div className="relative flex h-[calc(100svh-6.25rem)] flex-col md:h-[calc(100svh-3.35rem)]">
      <ListView
        boardId={boardId}
        cards={cards}
        onOpen={(id) => {
          const next = new URLSearchParams(params)
          next.set('card', id)
          setParams(next)
        }}
      />
      <ActivityFeed boardId={boardId} />
      <CardDrawer
        cardId={openId}
        focusReply={focusReply}
        onClose={() => {
          const next = new URLSearchParams(params)
          next.delete('card')
          next.delete('reply')
          setParams(next)
        }}
      />
    </div>
  )
}
