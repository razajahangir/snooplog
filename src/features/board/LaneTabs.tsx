import { useEffect, useRef } from 'react'
import { LANES, type Card, type LaneId } from '../../types'

export function LaneTabs({
  tab,
  byLane,
  onSelect,
}: {
  tab: LaneId
  byLane: Record<LaneId, Card[]>
  onSelect: (id: LaneId) => void
}) {
  const tabsRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const list = tabsRef.current
    if (!list) return
    const scrollSelected = () => {
      const selected = list.querySelector<HTMLElement>('[aria-selected="true"]')
      if (!selected) return
      const listRect = list.getBoundingClientRect()
      const selectedRect = selected.getBoundingClientRect()
      const delta = selectedRect.left - listRect.left - (list.clientWidth - selectedRect.width) / 2
      list.scrollLeft += delta
    }
    scrollSelected()
    const frame = requestAnimationFrame(scrollSelected)
    const observer = new ResizeObserver(scrollSelected)
    observer.observe(list)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
    }
  }, [tab])

  return (
    <div
      ref={tabsRef}
      className="no-scrollbar flex gap-1 overflow-x-auto border-b border-line"
      role="tablist"
      aria-label="Card status"
    >
      {LANES.map((lane) => {
        const active = lane.id === tab
        const count = byLane[lane.id].length
        return (
          <button
            key={lane.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onSelect(lane.id)}
            className={`-mb-px inline-flex min-h-11 shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-[13.5px] transition-colors ${
              active ? 'border-brand font-semibold text-foreground' : 'border-transparent font-medium text-muted hover:text-foreground'
            }`}
          >
            <span className="h-2 w-2 rounded-full" style={{ background: `var(--lane-${lane.id})` }} />
            {lane.name}
            <span
              className={`rounded-full px-2 py-[1px] font-mono text-[11px] ${
                count > 0 && lane.id === 'blocked'
                  ? 'bg-danger font-semibold text-primary-fg'
                  : count > 0 && lane.id === 'review'
                    ? 'bg-brand font-semibold text-brand-fg'
                    : active
                      ? 'bg-primary text-primary-fg'
                      : 'bg-bubble text-muted'
              }`}
              title={
                lane.id === 'blocked' && count > 0
                  ? 'Waiting for your reply'
                  : lane.id === 'review' && count > 0
                    ? 'Waiting for your review'
                    : undefined
              }
            >
              {count}
            </span>
          </button>
        )
      })}
    </div>
  )
}
