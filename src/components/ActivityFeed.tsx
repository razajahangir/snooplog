import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { X } from 'lucide-react'
import { shortTime } from '../lib/time'
import { useApp } from '../store/app'
import { VersionChip } from './VersionChip'

export function ActivityFeed({ boardId }: { boardId: string }) {
  const open = useApp((s) => s.activityOpen)
  const setOpen = useApp((s) => s.setActivityOpen)
  const [mobileOpen, setMobileOpen] = useState(false)
  const events = useApp((s) => s.events)
    .filter((e) => e.boardId === boardId)
    .slice(0, 4)
  const actors = useApp((s) => s.actors)
  const nav = useNavigate()

  const list = (
    <ul className="space-y-2">
      {events.map((e) => {
        const who = actors.find((a) => a.id === e.actorId)
        return (
          <li key={e.id}>
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false)
                if (e.cardId) nav(`/b/${boardId}?card=${e.cardId}`)
                else nav(`/b/${boardId}/trail`)
              }}
              className="flex w-full items-baseline gap-2.5 rounded-[8px] px-1 py-0.5 text-left text-[12px] leading-snug hover:bg-hover"
            >
              <span className="w-7 shrink-0 font-mono text-[11px] text-subtle">{shortTime(e.at)}</span>
              <span className="min-w-0 flex-1 truncate text-muted">
                {e.type === 'decision' ? (
                  <>
                    <strong className="font-medium text-foreground">Decision</strong> · {e.summary}
                  </>
                ) : e.type === 'blocker' ? (
                  <>
                    <strong className="font-medium text-danger">Blocker</strong> · {e.summary}
                  </>
                ) : (
                  <>
                    {e.type === 'plan_version' && e.version && <VersionChip version={e.version} className="mr-1.5" />}
                    <strong className="font-medium text-foreground">{who?.name}</strong> {e.summary}
                  </>
                )}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )

  return (
    <>
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="drawer-glass fixed right-4 bottom-4 z-20 hidden items-center gap-2 rounded-full px-3.5 py-2 text-[12px] font-medium text-foreground hover:bg-hover lg:inline-flex"
        >
          <span className="h-1.5 w-1.5 rounded-full bg-brand" />
          Live activity
        </button>
      ) : (
        <aside className="drawer-glass fixed right-4 bottom-4 z-20 hidden w-[308px] rounded-[16px] p-3.5 lg:block">
          <div className="mb-2.5 flex items-center gap-2 text-[12px]">
            <span className="h-1.5 w-1.5 rounded-full bg-brand" />
            <span className="font-medium text-foreground">Live activity</span>
            <Link to={`/b/${boardId}/trail`} className="ml-auto text-[11px] text-muted hover:text-foreground">
              Trail →
            </Link>
            <button
              type="button"
              className="rounded-full p-0.5 text-subtle hover:bg-hover hover:text-foreground"
              onClick={() => setOpen(false)}
              aria-label="Hide activity"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          {list}
        </aside>
      )}

      <div className="fixed right-3 bottom-3 z-20 lg:hidden">
        {!mobileOpen ? (
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="drawer-glass inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-[12px] font-medium text-foreground"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-brand" />
            Live
          </button>
        ) : (
          <aside className="drawer-glass w-[min(320px,calc(100vw-1.5rem))] rounded-[16px] p-3.5">
            <div className="mb-2.5 flex items-center gap-2 text-[12px]">
              <span className="h-1.5 w-1.5 rounded-full bg-brand" />
              <span className="font-medium text-foreground">Live activity</span>
              <Link
                to={`/b/${boardId}/trail`}
                onClick={() => setMobileOpen(false)}
                className="ml-auto text-[11px] text-muted hover:text-foreground"
              >
                Trail →
              </Link>
              <button
                type="button"
                className="rounded-full p-0.5 text-subtle hover:bg-hover hover:text-foreground"
                onClick={() => setMobileOpen(false)}
                aria-label="Hide activity"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {list}
          </aside>
        )}
      </div>
    </>
  )
}
