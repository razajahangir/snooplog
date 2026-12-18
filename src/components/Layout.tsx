import { useEffect, useLayoutEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import {
  Activity,
  ArrowLeft,
  BarChart3,
  FileText,
  List,
  LayoutGrid,
  PanelLeft,
  Plug,
  Plus,
  Search,
  Settings,
} from 'lucide-react'
import { brand } from '../brand'
import { applyBoardChrome, defaultTheme } from '../themes'
import { connectionLabel, isKeyConnected } from '../lib/connection'
import { AccountMenu } from './AccountMenu'
import { GlassPanel } from './GlassPanel'
import { Logo, LogoMark } from './Logo'
import { CommandPalette } from './CommandPalette'
import { Toasts } from './Toasts'
import { Modal } from './Modal'
import { useApp } from '../store/app'
import { LANES } from '../types'
import { ErrorBoundary } from './ErrorBoundary'
import { NotFound } from './NotFound'
import { VersionChip } from './VersionChip'

const nav = [
  { to: '', label: 'Cards', end: true, icon: List },
  { to: 'plan', label: 'Plan', icon: FileText },
  { to: 'trail', label: 'Trail', icon: Activity },
  { to: 'report', label: 'Report', icon: BarChart3 },
  { to: 'settings', label: 'Agent', icon: Plug },
  { to: 'board', label: 'Settings', icon: Settings },
]

function commandShortcut() {
  if (typeof navigator === 'undefined') return 'Ctrl+K'
  const platform = `${navigator.platform ?? ''} ${navigator.userAgent ?? ''}`
  return /Mac|iPhone|iPad|iPod/.test(platform) ? '⌘K' : 'Ctrl+K'
}

const itemClass = (isActive: boolean) =>
  `flex min-h-11 items-center gap-2.5 rounded-full px-2.5 text-[13px] transition-colors md:min-h-0 md:h-9 ${
    isActive
      ? 'bg-white/45 font-semibold text-foreground shadow-[inset_0_1px_0_rgba(255,255,255,0.55)]'
      : 'text-muted hover:bg-white/20 hover:text-foreground'
  }`

function SidebarLogoToggle({
  onClick,
  label,
  icon = false,
}: {
  onClick: () => void
  label: string
  icon?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={`${label} ([)`}
      className="grid h-11 w-11 shrink-0 place-items-center rounded-[10px] text-foreground transition-colors hover:bg-hover md:h-9 md:w-9"
    >
      {icon ? (
        <PanelLeft aria-hidden className="h-[18px] w-[18px]" />
      ) : (
        <LogoMark animate={false} className="pointer-events-none h-7 w-7" />
      )}
    </button>
  )
}

const sectionLabel = 'mb-2 px-2.5 text-[12px] font-medium text-subtle'

const DOT: Record<string, string> = {
  warm: 'var(--brand)',
  mint: 'var(--lane-todo)',
  dusk: 'var(--lane-backlog)',
  peach: 'var(--lane-in_progress)',
  paper: 'var(--subtle)',
}

export function Layout() {
  const { boardId } = useParams()
  const boards = useApp((s) => s.boards)
  const ready = useApp((s) => s.ready)
  const actors = useApp((s) => s.actors)
  const plans = useApp((s) => s.plans)
  const cards = useApp((s) => s.cards)
  const apiKeys = useApp((s) => s.apiKeys)
  const setPalette = useApp((s) => s.setPaletteOpen)
  const addCard = useApp((s) => s.addCard)
  const moveCard = useApp((s) => s.moveCard)
  const focused = useApp((s) => s.focusedCardId)
  const watchBoard = useApp((s) => s.watchBoard)
  const board = boards.find((b) => b.id === boardId)
  // Follow the open board's live trail; leaving the board (or signing out) closes the stream.
  useEffect(() => {
    if (!ready) return
    watchBoard(boardId ?? null)
  }, [ready, boardId, watchBoard])
  const boardImage = board?.backgroundImage ?? null
  useLayoutEffect(() => {
    const root = document.documentElement
    if (boardId) root.dataset.boardChrome = '1'
    else delete root.dataset.boardChrome
    applyBoardChrome(defaultTheme, boardId ? boardImage : null, boardId ? (board?.background ?? null) : null)
    return () => {
      delete root.dataset.boardChrome
      applyBoardChrome(defaultTheme, null)
    }
  }, [boardId, boardImage, board?.background])
  // Re-evaluated every 30s: "connected" means a key was used in the last 5 minutes.
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(t)
  }, [])
  const liveKeys = apiKeys.filter((k) => isKeyConnected(k, now))
  const boardAgents = actors.filter((a) => liveKeys.some((k) => k.boardId === boardId && k.actorId === a.id))
  const allAgents = actors.filter((a) => liveKeys.some((k) => k.actorId === a.id))
  const boardKeys = apiKeys.filter((k) => k.boardId === boardId && !k.revokedAt)
  const latestKey = [...boardKeys].sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0]
  const latestPlan = boardId ? plans[boardId]?.versions.at(-1)?.version : undefined
  const loc = useLocation()
  const navTo = useNavigate()
  const onBoard = Boolean(boardId && loc.pathname === `/b/${boardId}`)
  const connected = boardAgents.length > 0
  const [newOpen, setNewOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(() => {
    try {
      return localStorage.getItem('snooplog.sidebar') !== 'collapsed'
    } catch {
      return true
    }
  })
  const [title, setTitle] = useState('')
  const anyConnected = allAgents.length > 0
  const laneId = LANES.find((l) => l.id === new URLSearchParams(loc.search).get('status'))?.id
  const laneName = LANES.find((l) => l.id === laneId)?.name ?? 'Backlog'
  useEffect(() => {
    document.title = board?.name ? `${board.name} · Snooplog` : 'Snooplog'
    return () => {
      document.title = 'Snooplog'
    }
  }, [board?.name])

  function toggleSidebar() {
    setSidebarOpen((prev) => {
      const next = !prev
      try {
        localStorage.setItem('snooplog.sidebar', next ? 'open' : 'collapsed')
      } catch {
        // ignore storage errors
      }
      return next
    })
  }

  // Close the mobile menu after navigating (adjusting state during render, not in an effect).
  const [menuPath, setMenuPath] = useState(loc.pathname)
  if (menuPath !== loc.pathname) {
    setMenuPath(loc.pathname)
    setMenuOpen(false)
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null
      const tag = el?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      // The plan editor (CodeMirror) is a contenteditable div: typing there must not trigger shortcuts.
      if (el?.isContentEditable || el?.closest?.('.cm-editor')) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key === '[') {
        e.preventDefault()
        toggleSidebar()
      }
      if (e.key === 'n' && boardId) {
        e.preventDefault()
        setNewOpen(true)
      }
      if (e.key === '/') {
        e.preventDefault()
        setPalette(true)
      }
      if (e.key === 't' && boardId) navTo(`/b/${boardId}/trail`)
      if (e.key === 'e' && focused && boardId) navTo(`/b/${boardId}?card=${focused}`)
      if (['1', '2', '3', '4', '5', '6'].includes(e.key) && focused) {
        const held = cards.some((c) => c.id === focused && c.claimedBy)
        if (!held) void moveCard(focused, LANES[Number(e.key) - 1].id, 0)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [boardId, cards, focused, moveCard, navTo, setPalette])

  const sidebarContent = (
    <>
      {!boardId && (
        <>
          <p className={sectionLabel}>Boards</p>
          <nav className="flex flex-col gap-1">
            {boards.filter((b) => !b.archivedAt).map((b) => (
              <NavLink key={b.id} to={`/b/${b.id}`} className={({ isActive }) => itemClass(isActive)}>
                <span className="grid h-4 w-4 shrink-0 place-items-center">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: DOT[b.background] ?? 'var(--brand)' }} />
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
            {nav.map((item) => (
              <NavLink
                key={item.label}
                to={item.to ? `/b/${boardId}/${item.to}` : `/b/${boardId}`}
                end={item.end}
                className={({ isActive }) => itemClass(isActive)}
              >
                <item.icon className="h-4 w-4 shrink-0" />
                <span className="min-w-0 flex-1 truncate">{item.label}</span>
                {item.to === 'plan' && latestPlan && (
                  <VersionChip version={latestPlan} />
                )}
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
                <NavLink to={`/b/${boardId}/settings`} className="text-brand hover:underline">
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

  return (
    <div className="flex h-svh w-full overflow-hidden">
      <aside
        aria-label="Sidebar navigation"
        className={`app-chrome hidden h-full shrink-0 flex-col overflow-hidden border-r border-white/45 bg-white/32 backdrop-blur-[24px] saturate-[1.2] transition-[width] duration-200 ease-out md:flex ${
          sidebarOpen ? 'w-[232px]' : 'w-[52px]'
        }`}
      >
        {sidebarOpen ? (
          <div className="flex h-full w-[232px] shrink-0 flex-col">
            <div className="flex h-[52px] shrink-0 items-center justify-between px-3">
              <NavLink to="/" end className="rounded-[10px] px-1.5 py-1 transition-colors hover:bg-white/25">
                <Logo />
              </NavLink>
              <button
                type="button"
                onClick={toggleSidebar}
                aria-label="Close sidebar"
                title="Close sidebar ([)"
                className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-muted transition-colors hover:bg-white/25 hover:text-foreground md:h-8 md:w-8"
              >
                <PanelLeft className="h-[18px] w-[18px]" />
              </button>
            </div>
            {boardId && (
              <NavLink
                to="/"
                end
                className="flex min-h-11 shrink-0 items-center gap-2 px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-white/20 md:h-10 md:min-h-0"
              >
                <ArrowLeft className="h-4 w-4 shrink-0" />
                Back to boards
              </NavLink>
            )}
            <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-3 pt-3 pb-4">{sidebarContent}</div>
          </div>
        ) : (
          <div className="flex h-full w-[52px] shrink-0 flex-col items-center">
            <div className="flex h-[52px] shrink-0 items-center justify-center">
              <SidebarLogoToggle icon onClick={toggleSidebar} label="Open sidebar" />
            </div>

            <div className="flex flex-1 flex-col items-center gap-1 py-2">
              <NavLink
                to="/"
                end
                aria-label={boardId ? 'Back to boards' : 'All boards'}
                title={boardId ? 'Back to boards' : 'All boards'}
                className={({ isActive }) =>
                  `grid h-11 w-11 place-items-center rounded-full transition-colors ${
                    isActive ? 'bg-white/45 text-foreground' : 'text-muted hover:bg-white/20 hover:text-foreground'
                  }`
                }
              >
                {boardId ? <ArrowLeft className="h-[17px] w-[17px]" /> : <LayoutGrid className="h-[17px] w-[17px]" />}
              </NavLink>

              {boardId && (
                <>
                  <div className="my-1.5 h-px w-6 bg-white/35" />
                  {nav.map((item) => {
                    const Icon = item.icon
                    return (
                      <NavLink
                        key={item.label}
                        to={item.to ? `/b/${boardId}/${item.to}` : `/b/${boardId}`}
                        end={item.end}
                        aria-label={item.label}
                        title={item.label}
                        className={({ isActive }) =>
                          `grid h-11 w-11 place-items-center rounded-full transition-colors ${
                            isActive
                              ? 'bg-white/45 text-foreground'
                              : 'text-muted hover:bg-white/20 hover:text-foreground'
                          }`
                        }
                      >
                        <Icon className="h-[17px] w-[17px]" />
                      </NavLink>
                    )
                  })}
                </>
              )}
            </div>

            <div className="pb-4">
              <NavLink
                to={boardId ? `/b/${boardId}/settings` : '/'}
                title={connectionLabel(boardId ? boardAgents : allAgents)}
                aria-label="Agent status"
                className="grid h-11 w-11 place-items-center rounded-full transition-colors hover:bg-white/20"
              >
                <span
                  className={`h-2.5 w-2.5 rounded-full ${
                    boardId
                      ? connected
                        ? 'bg-brand'
                        : 'bg-subtle'
                      : anyConnected
                        ? 'bg-brand'
                        : 'bg-subtle'
                  }`}
                />
              </NavLink>
            </div>
          </div>
        )}
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <div className="app-chrome shrink-0 border-b border-white/40 bg-white/24 backdrop-blur-[20px] saturate-[1.18]">
          <header className="flex min-h-[56px] items-center gap-2 px-3 py-1 md:h-[52px] md:min-h-0 md:gap-2.5 md:px-5 md:py-0">
            <div className="shrink-0 md:hidden">
              <SidebarLogoToggle onClick={() => setMenuOpen(true)} label="Open sidebar" />
            </div>

            <div className="flex min-w-0 items-center gap-2">
              {onBoard ? (
                <h1 className="truncate text-[15px] font-medium sm:text-[16px]">{board?.name ?? brand.name}</h1>
              ) : (
                <p className="truncate text-[15px] font-medium sm:text-[16px]">{board?.name ?? brand.name}</p>
              )}
            </div>

            <div className="ml-auto flex shrink-0 items-center gap-1.5 sm:gap-2">
              <button
                type="button"
                onClick={() => setPalette(true)}
                aria-label="Search or jump to"
                className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/35 text-[12px] text-subtle transition-colors hover:bg-white/50 md:flex md:h-8 md:w-auto md:items-center md:gap-2 md:px-3 lg:min-w-[210px]"
              >
                <Search className="h-3.5 w-3.5 shrink-0" />
                <span className="hidden lg:inline">Search or jump to…</span>
                <kbd className="ml-auto hidden font-mono text-[11px] md:inline">{commandShortcut()}</kbd>
              </button>

              {boardId && (
                <button
                  type="button"
                  onClick={() => setNewOpen(true)}
                  aria-label="New card"
                  className="inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-full bg-primary px-3 text-[12px] font-medium text-primary-fg transition-opacity hover:opacity-90 md:h-8 sm:px-3"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">New card</span>
                </button>
              )}

              <AccountMenu />
            </div>
          </header>

          {boardId && (
            <nav className="no-scrollbar flex gap-1 overflow-x-auto px-3 pb-2 md:hidden">
              {nav.map((item) => (
                <NavLink
                  key={item.label}
                  to={item.to ? `/b/${boardId}/${item.to}` : `/b/${boardId}`}
                  end={item.end}
                  className={({ isActive }) =>
                    `inline-flex min-h-11 shrink-0 items-center rounded-full px-3 text-[13px] transition-colors ${
                      isActive
                        ? 'bg-white/55 font-medium text-foreground shadow-[inset_0_1px_0_rgba(255,255,255,0.65)]'
                        : 'text-muted hover:bg-white/25'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          )}
        </div>

        <main className={`min-h-0 min-w-0 flex-1 overflow-y-auto ${onBoard ? 'p-0' : 'px-3.5 py-5 md:px-8 md:py-6'}`}>
          <ErrorBoundary key={loc.pathname}>
            {boardId && ready && !board ? <NotFound what="board" /> : <Outlet />}
          </ErrorBoundary>
        </main>
      </div>

      <AnimatePresence>
        {menuOpen && (
          <div className="fixed inset-0 z-40 md:hidden">
            <motion.button
              type="button"
              aria-label="Close navigation"
              className="absolute inset-0 bg-[#151a17]/14 backdrop-blur-[8px]"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMenuOpen(false)}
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
                <NavLink to="/" end onClick={() => setMenuOpen(false)} className="rounded-[10px] px-1.5 py-1">
                  <Logo />
                </NavLink>
                <button
                  type="button"
                  onClick={() => setMenuOpen(false)}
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
                  onClick={() => setMenuOpen(false)}
                  className="flex min-h-11 shrink-0 items-center gap-2 border-b border-line/70 px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-hover"
                >
                  <ArrowLeft className="h-4 w-4 shrink-0" />
                  Back to boards
                </NavLink>
              )}
              <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-3.5 pt-3 pb-4">{sidebarContent}</div>
              </GlassPanel>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <CommandPalette />
      <Toasts />

      <Modal open={newOpen} onClose={() => setNewOpen(false)} title="New card">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (!title.trim() || !boardId) return
            void addCard(boardId, title.trim(), laneId)
            setTitle('')
            setNewOpen(false)
          }}
        >
          <label htmlFor="new-card-title" className="mb-1.5 block text-[12px] font-medium text-muted">
            Title
          </label>
          <input
            id="new-card-title"
            autoFocus
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="What should we sniff out?"
            className="field mb-5"
          />
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={() => setNewOpen(false)}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-white/50 px-4 text-[13px] font-medium text-muted transition-colors hover:bg-white/80 hover:text-foreground sm:min-w-[96px]"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-primary px-5 text-[13px] font-medium text-primary-fg transition-opacity hover:opacity-90 sm:min-w-[140px]"
            >
              Add to {laneName}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
