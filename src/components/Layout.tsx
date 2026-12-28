import { useCallback, useEffect, useLayoutEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useParams } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import { brand } from '../brand'
import { applyBoardChrome, defaultTheme } from '../themes'
import { AccountMenu } from './AccountMenu'
import { CommandPalette } from './CommandPalette'
import { DesktopSidebar, MobileSidebar } from './Sidebar'
import { SidebarLogoToggle } from './SidebarLogoToggle'
import { NewCardModal } from './NewCardModal'
import { Toasts } from './Toasts'
import { useApp } from '../store/app'
import { LANES } from '../types'
import { ErrorBoundary } from './ErrorBoundary'
import { NotFound } from './NotFound'
import { BOARD_NAV, boardPath } from './sidebarNav'
import { useLayoutShortcuts } from './useLayoutShortcuts'

function commandShortcut() {
  if (typeof navigator === 'undefined') return 'Ctrl+K'
  const platform = `${navigator.platform ?? ''} ${navigator.userAgent ?? ''}`
  return /Mac|iPhone|iPad|iPod/.test(platform) ? '⌘K' : 'Ctrl+K'
}

function readSidebarOpen() {
  try {
    return localStorage.getItem('snooplog.sidebar') !== 'collapsed'
  } catch {
    return true
  }
}

export function Layout() {
  const { boardId } = useParams()
  const boards = useApp((s) => s.boards)
  const ready = useApp((s) => s.ready)
  const setPalette = useApp((s) => s.setPaletteOpen)
  const watchBoard = useApp((s) => s.watchBoard)
  const board = boards.find((b) => b.id === boardId)
  const loc = useLocation()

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

  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(t)
  }, [])

  const [newOpen, setNewOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(readSidebarOpen)
  const onBoard = Boolean(boardId && loc.pathname === `/b/${boardId}`)
  const laneId = LANES.find((l) => l.id === new URLSearchParams(loc.search).get('status'))?.id
  const laneName = LANES.find((l) => l.id === laneId)?.name ?? 'Backlog'

  useEffect(() => {
    document.title = board?.name ? `${board.name} · Snooplog` : 'Snooplog'
    return () => {
      document.title = 'Snooplog'
    }
  }, [board?.name])

  const toggleSidebar = useCallback(() => {
    setSidebarOpen((prev) => {
      const next = !prev
      try {
        localStorage.setItem('snooplog.sidebar', next ? 'open' : 'collapsed')
      } catch {
        // ignore storage errors
      }
      return next
    })
  }, [])

  const openNewCard = useCallback(() => setNewOpen(true), [])
  useLayoutShortcuts({ boardId, onToggleSidebar: toggleSidebar, onNewCard: openNewCard })

  const [menuPath, setMenuPath] = useState(loc.pathname)
  if (menuPath !== loc.pathname) {
    setMenuPath(loc.pathname)
    setMenuOpen(false)
  }

  return (
    <div className="flex h-svh w-full overflow-hidden">
      <DesktopSidebar boardId={boardId} now={now} open={sidebarOpen} onToggle={toggleSidebar} />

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
              {BOARD_NAV.map((item) => (
                <NavLink
                  key={item.label}
                  to={boardPath(boardId, item.to)}
                  end={item.end}
                  className={({ isActive }) =>
                    `inline-flex min-h-11 shrink-0 items-center rounded-full px-3 text-[13px] transition-colors ${
                      isActive ? 'bg-brand-soft font-medium text-foreground' : 'text-muted hover:bg-hover'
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

      <MobileSidebar boardId={boardId} now={now} open={menuOpen} onClose={() => setMenuOpen(false)} />
      <CommandPalette />
      <Toasts />
      <NewCardModal
        open={newOpen}
        boardId={boardId}
        laneId={laneId}
        laneName={laneName}
        onClose={() => setNewOpen(false)}
      />
    </div>
  )
}
