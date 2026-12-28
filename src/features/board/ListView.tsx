import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useApp } from '../../store/app'
import { LANES, type Card, type LaneId } from '../../types'
import { CARD_ROW_COLS, CardRow } from './CardRow'
import { LaneTabs } from './LaneTabs'
import { ListPager } from './ListPager'

const PAGE_SIZE = 8

export function ListView({ cards, onOpen }: { cards: Card[]; onOpen: (id: string) => void }) {
  const focusedId = useApp((s) => s.focusedCardId)
  const ready = useApp((s) => s.ready)
  const [params, setParams] = useSearchParams()
  const [page, setPage] = useState(1)

  const explicit = LANES.find((l) => l.id === params.get('status'))?.id
  const occupied = LANES.find((l) => cards.some((c) => c.laneId === l.id))?.id
  const tab: LaneId = explicit ?? occupied ?? 'backlog'
  const tabName = LANES.find((l) => l.id === tab)?.name ?? ''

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
  }

  return (
    <div className="min-w-0 flex-1 overflow-y-auto px-4 pt-3 pb-8 md:px-6 lg:pb-28">
      <div className="mx-auto max-w-[1100px]">
        <LaneTabs tab={tab} byLane={byLane} onSelect={selectTab} />

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          {rows.length > 0 ? (
            <p className="text-[12px] text-muted">
              {start + 1}–{start + visible.length} of {rows.length} in {tabName}
            </p>
          ) : (
            <span />
          )}
          <div id="live-activity-anchor" className="lg:hidden" />
        </div>

        <div className="mt-2 overflow-hidden rounded-[12px] border border-line bg-surface" role="tabpanel">
          <div className={`hidden gap-4 border-b border-line bg-bubble px-4 py-2 text-[12px] font-medium text-muted lg:grid ${CARD_ROW_COLS}`}>
            <span>Task</span>
            <span>Status</span>
            <span>Claimed by</span>
            <span>Labels</span>
          </div>

          {rows.length === 0 && <p className="px-4 py-10 text-center text-[13px] text-subtle">Nothing here yet.</p>}

          {visible.map((card) => (
            <CardRow key={card.id} card={card} cards={cards} focused={focusedId === card.id} onOpen={onOpen} />
          ))}
        </div>

        <ListPager current={current} pages={pages} onPage={setPage} />
      </div>
    </div>
  )
}
