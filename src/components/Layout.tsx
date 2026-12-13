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
  SquarePen,
} from 'lucide-react'
import { brand } from '../brand'
import { applyBoardChrome, getTheme, useTheme } from '../themes'
import { connectionLabel, isKeyConnected } from '../lib/connection'
import { AccountMenu } from './AccountMenu'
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

const itemClass = (isActive: boolean) =>
  `flex h-10 items-center gap-2.5 rounded-[10px] border px-2.5 text-[13px] transition-colors md:h-9 ${
    isActive
      ? 'border-line bg-surface font-semibold text-foreground'
      : 'border-transparent text-muted hover:bg-hover hover:text-foreground'
  }`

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
  const { theme: appTheme } = useTheme()
  // Follow the open board's live trail; leaving the board (or signing out) closes the stream.
  useEffect(() => {
    if (!ready) return
    watchBoard(boardId ?? null)
  }, [ready, boardId, watchBoard])
  const boardThemeId = board?.themeId
  const boardImage = board?.backgroundImage ?? null
  useLayoutEffect(() => {
    const root = document.documentElement
    if (boardId) root.dataset.boardChrome = '1'
    else delete root.dataset.boardChrome
    applyBoardChrome(boardId ? getTheme(boardThemeId ?? null) : appTheme, boardId ? boardImage : null)
    return () => {
      delete root.dataset.boardChrome
      applyBoardChrome(appTheme, null)
    }
  }, [appTheme, boardId, boardImage, boardThemeId])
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
        void moveCard(focused, LANES[Number(e.key) - 1].id, 0)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [boardId, focused, moveCard, navTo, setPalette])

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
        <div className="rounded-[12px] border border-line bg-surface p-3">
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
    <div className="flex min-h-svh">
      <aside
        aria-label="Sidebar navigation"
        className={`sticky top-0 z-20 hidden h-svh shrink-0 flex-col overflow-hidden border-r border-line bg-panel transition-[width] duration-200 ease-out md:flex ${
          sidebarOpen ? 'w-[232px]' : 'w-[52px]'
        }`}
      >
        {sidebarOpen ? (
          <div className="flex h-full w-[232px] shrink-0 flex-col">
            <div className="flex h-[52px] shrink-0 items-center justify-between border-b border-line px-3">
              <NavLink to="/" end className="rounded-[10px] px-1.5 py-1 transition-colors hover:bg-hover">
                <Logo />
              </NavLink>
              <button
                type="button"
                onClick={toggleSidebar}
                aria-label="Close sidebar"
                title="Close sidebar ([)"
                className="grid h-8 w-8 shrink-0 place-items-center rounded-[10px] text-muted transition-colors hover:bg-hover hover:text-foreground"
              >
                <PanelLeft className="h-[18px] w-[18px]" />
              </button>
            </div>
            {boardId && (
              <NavLink
                to="/"
                end
                className="flex h-10 shrink-0 items-center gap-2 border-b border-line px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-hover"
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
              <button
                type="button"
                onClick={toggleSidebar}
                aria-label="Open sidebar"
                title="Open sidebar ([)"
                className="group relative grid h-9 w-9 place-items-center rounded-[10px] transition-colors hover:bg-hover"
              >
                <span className="transition-opacity group-hover:opacity-0 group-focus-visible:opacity-0">
                  <LogoMark className="h-7 w-7" />
                </span>
                <PanelLeft className="absolute h-[18px] w-[18px] text-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
              </button>
            </div>

            <div className="flex flex-1 flex-col items-center gap-1 py-2">
              <NavLink
                to="/"
                end
                aria-label={boardId ? 'Back to boards' : 'All boards'}
                title={boardId ? 'Back to boards' : 'All boards'}
                className={({ isActive }) =>
                  `grid h-9 w-9 place-items-center rounded-[10px] transition-colors ${
                    isActive ? 'bg-hover text-foreground' : 'text-muted hover:bg-hover hover:text-foreground'
                  }`
                }
              >
                {boardId ? <ArrowLeft className="h-[17px] w-[17px]" /> : <LayoutGrid className="h-[17px] w-[17px]" />}
              </NavLink>

              {boardId && (
                <button
                  type="button"
                  onClick={() => setNewOpen(true)}
                  aria-label="New card"
                  title="New card (N)"
                  className="grid h-9 w-9 place-items-center rounded-[10px] text-muted transition-colors hover:bg-hover hover:text-foreground"
                >
                  <SquarePen className="h-[17px] w-[17px]" />
                </button>
              )}

              <button
                type="button"
                onClick={() => setPalette(true)}
                aria-label="Search"
                title="Search (⌘K)"
                className="grid h-9 w-9 place-items-center rounded-[10px] text-muted transition-colors hover:bg-hover hover:text-foreground"
              >
                <Search className="h-[17px] w-[17px]" />
              </button>

              {boardId && (
                <>
                  <div className="my-1.5 h-px w-6 bg-line" />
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
                          `grid h-9 w-9 place-items-center rounded-[10px] transition-colors ${
                            isActive
                              ? 'bg-hover text-foreground'
                              : 'text-muted hover:bg-hover hover:text-foreground'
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
                className="grid h-9 w-9 place-items-center rounded-[10px] transition-colors hover:bg-hover"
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

      <AnimatePresence>
        {menuOpen && (
          <div className="fixed inset-0 z-40 md:hidden">
            <motion.button
              type="button"
              aria-label="Close navigation"
              className="absolute inset-0 bg-foreground/40"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMenuOpen(false)}
            />
            <motion.aside
              className="drawer-glass relative flex h-full w-[272px] max-w-[82vw] flex-col"
              initial={{ x: '-100%' }}
              animate={{ x: 0 }}
              exit={{ x: '-100%' }}
              transition={{ type: 'spring', stiffness: 380, damping: 36 }}
            >
              <div className="flex h-[52px] shrink-0 items-center justify-between border-b border-line px-3">
                <NavLink to="/" end onClick={() => setMenuOpen(false)} className="rounded-[10px] px-1.5 py-1">
                  <Logo />
                </NavLink>
                <button
                  type="button"
                  onClick={() => setMenuOpen(false)}
                  aria-label="Close sidebar"
                  className="grid h-8 w-8 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-foreground"
                >
                  <PanelLeft className="h-[18px] w-[18px]" />
                </button>
              </div>
              {boardId && (
                <NavLink
                  to="/"
                  end
                  onClick={() => setMenuOpen(false)}
                  className="flex h-10 shrink-0 items-center gap-2 border-b border-line px-3.5 text-[13px] font-medium text-foreground transition-colors hover:bg-hover"
                >
                  <ArrowLeft className="h-4 w-4 shrink-0" />
                  Back to boards
                </NavLink>
              )}
              <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-3.5 pt-3 pb-4">{sidebarContent}</div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-[52px] shrink-0 items-center gap-2 border-b border-line bg-panel px-3 md:gap-2.5 md:px-5">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label="Open sidebar"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-[10px] text-muted hover:bg-hover hover:text-foreground md:hidden"
          >
            <PanelLeft className="h-[18px] w-[18px]" />
          </button>

          <NavLink
            to="/"
            className="shrink-0 md:hidden"
            aria-label="Boards"
          >
            <Logo compact />
          </NavLink>

          <div className="flex min-w-0 items-center gap-2">
            <p className="truncate text-[15px] font-medium sm:text-[16px]">
              {board?.name ?? brand.name}
            </p>
          </div>

          <div className="ml-auto flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => setPalette(true)}
              aria-label="Search or jump to"
              className="flex h-8 items-center gap-2 rounded-full border border-line bg-surface px-2.5 text-[12px] text-subtle transition-colors hover:bg-hover sm:px-3 lg:min-w-[210px]"
            >
              <Search className="h-3.5 w-3.5 shrink-0" />
              <span className="hidden lg:inline">Search or jump to…</span>
              <kbd className="ml-auto hidden font-mono text-[11px] sm:inline">⌘K</kbd>
            </button>

            {boardId && (
              <button
                type="button"
                onClick={() => setNewOpen(true)}
                aria-label="New card"
                className="inline-flex h-8 items-center gap-1 rounded-full bg-primary px-2.5 text-[12px] font-medium text-primary-fg transition-opacity hover:opacity-90 sm:px-3"
              >
                <Plus className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">New card</span>
              </button>
            )}

            <AccountMenu />
          </div>
        </header>

        {boardId && (
          <nav className="no-scrollbar flex gap-1.5 overflow-x-auto border-b border-line bg-panel px-3 py-2 md:hidden">
            {nav.map((item) => (
              <NavLink
                key={item.label}
                to={item.to ? `/b/${boardId}/${item.to}` : `/b/${boardId}`}
                end={item.end}
                className={({ isActive }) =>
                  `shrink-0 rounded-full px-3 py-1 text-[12px] transition-colors ${
                    isActive ? 'bg-primary font-medium text-primary-fg' : 'bg-bubble text-muted'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}

        <main className={`min-w-0 flex-1 ${onBoard ? 'p-0' : 'px-3.5 py-5 md:px-8 md:py-6'}`}>
          <ErrorBoundary key={loc.pathname}>
            {boardId && ready && !board ? <NotFound what="board" /> : <Outlet />}
          </ErrorBoundary>
        </main>
      </div>

      <CommandPalette />
      <Toasts />

      <Modal open={newOpen} onClose={() => setNewOpen(false)} title="New card">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (!title.trim() || !boardId) return
            void addCard(boardId, title.trim())
            setTitle('')
            setNewOpen(false)
          }}
        >
          <input
            autoFocus
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="What should we sniff out?"
            className="field mb-3"
          />
          <button
            type="submit"
            className="w-full rounded-[12px] bg-primary py-2.5 text-[13px] font-medium text-primary-fg transition-opacity hover:opacity-90"
          >
            Add to Backlog
          </button>
        </form>
      </Modal>
    </div>
  )
}
