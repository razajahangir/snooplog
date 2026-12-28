import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useNavigate } from 'react-router-dom'
import { X } from 'lucide-react'
import { shortTime } from '../lib/time'
import { useApp } from '../store/app'
import { GlassPanel } from './GlassPanel'
import { VersionChip } from './VersionChip'

export function ActivityFeed({ boardId }: { boardId: string }) {
  const open = useApp((s) => s.activityOpen)
  const setOpen = useApp((s) => s.setActivityOpen)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [mobileAnchor, setMobileAnchor] = useState<HTMLElement | null>(null)
  const events = useApp((s) => s.events)
    .filter((e) => e.boardId === boardId)
    .slice(0, 4)
  const actors = useApp((s) => s.actors)
  const nav = useNavigate()

  useEffect(() => {
    const sync = () => {
      const el = document.getElementById('live-activity-anchor')
      setMobileAnchor((prev) => (prev === el ? prev : el))
    }
    sync()
    const frame = requestAnimationFrame(sync)
    return () => cancelAnimationFrame(frame)
  }, [boardId])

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
              className="flex w-full items-baseline gap-2.5 rounded-[8px] px-1.5 py-1 text-left text-[12px] leading-snug transition-colors hover:bg-white/45"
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

  if (typeof document === 'undefined') return null

  return createPortal(
    <>
      {!open ? (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed right-5 bottom-5 z-20 hidden bg-transparent p-0 lg:inline-flex"
        >
          <GlassPanel className="inline-flex items-center gap-2 rounded-full border border-line px-3.5 py-2 text-[12px] font-medium text-foreground shadow-[0_8px_24px_rgba(21,26,23,0.1)]">
            <span className="h-2 w-2 rounded-full bg-brand" />
            Live activity
          </GlassPanel>
        </button>
      ) : (
        <aside className="fixed right-5 bottom-5 z-20 hidden w-[308px] lg:block">
          <GlassPanel className="w-full rounded-[18px] border border-line p-3.5 shadow-[0_12px_32px_rgba(21,26,23,0.12)]">
            <div className="mb-2.5 flex items-center gap-2 text-[12px]">
              <span className="h-2 w-2 rounded-full bg-brand" />
              <span className="font-medium text-foreground">Live activity</span>
              <Link to={`/b/${boardId}/trail`} className="ml-auto text-[11px] text-muted hover:text-foreground">
                Trail →
              </Link>
              <button
                type="button"
                className="rounded-full p-1 text-subtle transition-colors hover:bg-white/40 hover:text-foreground"
                onClick={() => setOpen(false)}
                aria-label="Hide activity"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {list}
          </GlassPanel>
        </aside>
      )}

      {!mobileOpen && mobileAnchor
        ? createPortal(
            <button type="button" onClick={() => setMobileOpen(true)} className="bg-transparent p-0 lg:hidden">
              <GlassPanel className="inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-surface px-3.5 text-[13px] font-medium text-foreground md:h-8 md:min-h-0 md:text-[12px]">
                <span className="h-2 w-2 rounded-full bg-brand" />
                Live
              </GlassPanel>
            </button>,
            mobileAnchor,
          )
        : null}

      <div className={`fixed right-4 bottom-4 z-20 lg:hidden ${mobileOpen ? '' : 'hidden'}`}>
        {mobileOpen && (
          <aside className="w-[min(320px,calc(100vw-2.5rem))]">
            <GlassPanel className="w-full rounded-[18px] border border-line p-3.5 shadow-[0_12px_32px_rgba(21,26,23,0.12)]">
              <div className="mb-2.5 flex items-center gap-2 text-[12px]">
                <span className="h-2 w-2 rounded-full bg-brand" />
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
                  className="grid h-11 w-11 place-items-center rounded-full text-subtle transition-colors hover:bg-white/40 hover:text-foreground"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Hide activity"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              {list}
            </GlassPanel>
          </aside>
        )}
      </div>
    </>,
    document.body,
  )
}
