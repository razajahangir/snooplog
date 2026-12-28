import { ArrowLeft, LayoutGrid, PanelLeft } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { NavLink } from 'react-router-dom'
import { brand } from '../brand'
import { connectionLabel, isKeyConnected } from '../lib/connection'
import { useApp } from '../store/app'
import { GlassPanel } from './GlassPanel'
import { Logo } from './Logo'
import { SidebarLogoToggle } from './SidebarLogoToggle'
import { BOARD_DOT, BOARD_NAV, boardPath, itemClass } from './sidebarNav'
import { VersionChip } from './VersionChip'

const sectionLabel = 'mb-2 px-2.5 text-[12px] font-medium text-subtle'

function useSidebarData(boardId: string | undefined, now: number) {
  const boards = useApp((s) => s.boards)
  const actors = useApp((s) => s.actors)
  const plans = useApp((s) => s.plans)
  const cards = useApp((s) => s.cards)
  const apiKeys = useApp((s) => s.apiKeys)
  const liveKeys = apiKeys.filter((k) => isKeyConnected(k, now))
  const boardAgents = actors.filter((a) => liveKeys.some((k) => k.boardId === boardId && k.actorId === a.id))
  const allAgents = actors.filter((a) => liveKeys.some((k) => k.actorId === a.id))
  const boardKeys = apiKeys.filter((k) => k.boardId === boardId && !k.revokedAt)
  const latestKey = [...boardKeys].sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0]
  return {
    boards,
    cards,
    boardAgents,
    allAgents,
    boardKeys,
    latestKey,
    latestPlan: boardId ? plans[boardId]?.versions.at(-1)?.version : undefined,
    connected: boardAgents.length > 0,
    anyConnected: allAgents.length > 0,
  }
}

function SidebarBody({ boardId, now }: { boardId: string | undefined; now: number }) {
  const { boards, cards, boardAgents, allAgents, boardKeys, latestKey, latestPlan, connected, anyConnected } =
    useSidebarData(boardId, now)

  return (
    <>
      {!boardId && (
        <>
          <p className={sectionLabel}>Boards</p>
          <nav className="flex flex-col gap-1">
            {boards.filter((b) => !b.archivedAt).map((b) => (
              <NavLink key={b.id} to={`/b/${b.id}`} className={({ isActive }) => itemClass(isActive)}>
                <span className="grid h-4 w-4 shrink-0 place-items-center">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: BOARD_DOT[b.background] ?? 'var(--brand)' }} />
                </span>
                <span className="min-w-0 flex-1 truncate">{b.name}</span>
                <span className="font-mono text-[11px] font-normal text-subtle">
                  {cards.filter((c) => c.boardId === b.id).length}
                </span>
              </NavLink>
            ))}
          </nav>
        </>
      )}

      {boardId && (
        <>
          <p className={sectionLabel}>This board</p>
          <nav className="flex flex-col gap-1">
            {BOARD_NAV.map((item) => (
              <NavLink
                key={item.label}
                to={boardPath(boardId, item.to)}
                end={item.end}
                className={({ isActive }) => itemClass(isActive)}
              >
                <item.icon className="h-4 w-4 shrink-0" style={{ color: item.color }} />
                <span className="min-w-0 flex-1 truncate">{item.label}</span>
                {item.to === 'plan' && latestPlan && <VersionChip version={latestPlan} />}
                {!item.to && (
                  <span className="font-mono text-[11px] font-normal text-subtle">
                    {cards.filter((c) => c.boardId === boardId).length}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        </>
      )}

      <div className="mt-auto pt-5">
        <div className="rounded-[16px] border border-white/30 bg-white/25 p-3">
          <p className="flex items-center gap-2 text-[12px] font-medium text-foreground">
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                boardId ? (connected ? 'bg-brand' : 'bg-subtle') : anyConnected ? 'bg-brand' : 'bg-subtle'
              }`}
            />
            {connectionLabel(boardId ? boardAgents : allAgents)}
          </p>
          {boardId && latestKey ? (
            <p className="mt-1.5 font-mono text-[11px] leading-relaxed text-subtle">
              {boardKeys.length} {boardKeys.length === 1 ? 'key' : 'keys'} · sl_live_••••{latestKey.last4}
            </p>
          ) : (
            <p className="mt-1 text-[11px] text-subtle">
              {boardId ? (
                <NavLink to={`/b/${boardId}/settings?tab=agent`} className="text-brand hover:underline">
                  Generate MCP key →
                </NavLink>
              ) : (
                brand.tagline
              )}
            </p>
          )}
        </div>
      </div>
    </>
  )
}

function BackLink({ onClick }: { onClick?: () => void }) {
  return (
    <NavLink
      to="/"
      end
      onClick={onClick}
      className="flex min-h-11 shrink-0 items-center gap-2 px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-white/20 md:h-10 md:min-h-0"
    >
      <ArrowLeft className="h-4 w-4 shrink-0" style={{ color: 'var(--brand)' }} />
      Back to boards
    </NavLink>
  )
}

export function DesktopSidebar({
  boardId,
  now,
  open,
  onToggle,
}: {
  boardId: string | undefined
  now: number
  open: boolean
  onToggle: () => void
}) {
  const { boardAgents, allAgents, connected, anyConnected } = useSidebarData(boardId, now)

  return (
    <aside
      aria-label="Sidebar navigation"
      className={`app-chrome hidden h-full shrink-0 flex-col overflow-hidden border-r border-white/45 bg-white/32 backdrop-blur-[24px] saturate-[1.2] transition-[width] duration-200 ease-out md:flex ${
        open ? 'w-[232px]' : 'w-[52px]'
      }`}
    >
      {open ? (
        <div className="flex h-full w-[232px] shrink-0 flex-col">
          <div className="flex h-[52px] shrink-0 items-center justify-between px-3">
            <NavLink to="/" end className="rounded-[10px] px-1.5 py-1 transition-colors hover:bg-white/25">
              <Logo />
            </NavLink>
            <button
              type="button"
              onClick={onToggle}
              aria-label="Close sidebar"
              title="Close sidebar ([)"
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-muted transition-colors hover:bg-white/25 hover:text-foreground md:h-8 md:w-8"
            >
              <PanelLeft className="h-[18px] w-[18px]" />
            </button>
          </div>
          {boardId && <BackLink />}
          <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-3 pt-3 pb-4">
            <SidebarBody boardId={boardId} now={now} />
          </div>
        </div>
      ) : (
        <CollapsedRail
          boardId={boardId}
          connected={connected}
          anyConnected={anyConnected}
          status={connectionLabel(boardId ? boardAgents : allAgents)}
          onToggle={onToggle}
        />
      )}
    </aside>
  )
}

function CollapsedRail({
  boardId,
  connected,
  anyConnected,
  status,
  onToggle,
}: {
  boardId: string | undefined
  connected: boolean
  anyConnected: boolean
  status: string
  onToggle: () => void
}) {
  return (
    <div className="flex h-full w-[52px] shrink-0 flex-col items-center">
      <div className="flex h-[52px] shrink-0 items-center justify-center">
        <SidebarLogoToggle icon onClick={onToggle} label="Open sidebar" />
      </div>
      <div className="flex flex-1 flex-col items-center gap-1 py-2">
        <NavLink
          to="/"
          end
          aria-label={boardId ? 'Back to boards' : 'All boards'}
          title={boardId ? 'Back to boards' : 'All boards'}
          className={({ isActive }) =>
            `grid h-11 w-11 place-items-center rounded-full transition-colors ${
              isActive ? 'bg-brand-soft text-foreground' : 'text-muted hover:bg-hover hover:text-foreground'
            }`
          }
        >
          {boardId ? (
            <ArrowLeft className="h-[17px] w-[17px]" style={{ color: 'var(--brand)' }} />
          ) : (
            <LayoutGrid className="h-[17px] w-[17px]" style={{ color: 'var(--lane-todo)' }} />
          )}
        </NavLink>
        {boardId && (
          <>
            <div className="my-1.5 h-px w-6 bg-white/35" />
            {BOARD_NAV.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.label}
                  to={boardPath(boardId, item.to)}
                  end={item.end}
                  aria-label={item.label}
                  title={item.label}
                  className={({ isActive }) =>
                    `grid h-11 w-11 place-items-center rounded-full transition-colors ${
                      isActive ? 'bg-brand-soft text-foreground' : 'text-muted hover:bg-hover hover:text-foreground'
                    }`
                  }
                >
                  <Icon className="h-[17px] w-[17px]" style={{ color: item.color }} />
                </NavLink>
              )
            })}
          </>
        )}
      </div>
      <div className="pb-4">
        <NavLink
          to={boardId ? `/b/${boardId}/settings?tab=agent` : '/'}
          title={status}
          aria-label="Agent status"
          className="grid h-11 w-11 place-items-center rounded-full transition-colors hover:bg-white/20"
        >
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              boardId ? (connected ? 'bg-brand' : 'bg-subtle') : anyConnected ? 'bg-brand' : 'bg-subtle'
            }`}
          />
        </NavLink>
      </div>
    </div>
  )
}

export function MobileSidebar({
  boardId,
  now,
  open,
  onClose,
}: {
  boardId: string | undefined
  now: number
  open: boolean
  onClose: () => void
}) {
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <motion.button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-[#151a17]/14 backdrop-blur-[8px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.aside
            className="relative flex h-full w-[272px] max-w-[82vw] flex-col p-2.5"
            initial={{ x: '-100%' }}
            animate={{ x: 0 }}
            exit={{ x: '-100%' }}
            transition={{ type: 'spring', stiffness: 380, damping: 36 }}
          >
            <GlassPanel modal className="flex h-full min-h-0 w-full flex-col overflow-hidden rounded-[26px]">
              <div className="flex h-[52px] shrink-0 items-center justify-between border-b border-line/70 px-3">
                <NavLink to="/" end onClick={onClose} className="rounded-[10px] px-1.5 py-1">
                  <Logo />
                </NavLink>
                <button
                  type="button"
                  onClick={onClose}
                  aria-label="Close sidebar"
                  className="grid h-11 w-11 place-items-center rounded-full text-muted hover:bg-hover hover:text-foreground"
                >
                  <PanelLeft className="h-[18px] w-[18px]" />
                </button>
              </div>
              {boardId && (
                <NavLink
                  to="/"
                  end
                  onClick={onClose}
                  className="flex min-h-11 shrink-0 items-center gap-2 border-b border-line/70 px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-hover"
                >
                  <ArrowLeft className="h-4 w-4 shrink-0" style={{ color: 'var(--brand)' }} />
                  Back to boards
                </NavLink>
              )}
              <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-3.5 pt-3 pb-4">
                <SidebarBody boardId={boardId} now={now} />
              </div>
            </GlassPanel>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  )
}
