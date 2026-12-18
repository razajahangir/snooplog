import { Search, X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { LANES } from '../types'
import { useApp } from '../store/app'
import { GlassPanel } from './GlassPanel'

export function CommandPalette() {
  const open = useApp((s) => s.paletteOpen)
  const setOpen = useApp((s) => s.setPaletteOpen)
  const boards = useApp((s) => s.boards)
  const cards = useApp((s) => s.cards)
  const events = useApp((s) => s.events)
  const addCard = useApp((s) => s.addCard)
  const moveCard = useApp((s) => s.moveCard)
  const focused = useApp((s) => s.focusedCardId)
  const [q, setQ] = useState('')
  const [i, setI] = useState(0)
  const nav = useNavigate()

  const items = useMemo(() => {
    const query = q.trim().toLowerCase()
    const list: { id: string; label: string; run: () => void }[] = []
    boards.forEach((b) => {
      if (!query || b.name.toLowerCase().includes(query))
        list.push({ id: `b-${b.id}`, label: `Board · ${b.name}`, run: () => nav(`/b/${b.id}`) })
    })
    cards.forEach((c) => {
      if (!query || `${c.key} ${c.title}`.toLowerCase().includes(query))
        list.push({
          id: `c-${c.id}`,
          label: `Card · ${c.key} ${c.title}`,
          run: () => nav(`/b/${c.boardId}?card=${c.id}`),
        })
    })
    events.slice(0, 40).forEach((e) => {
      if (!query || e.summary.toLowerCase().includes(query))
        list.push({
          id: `e-${e.id}`,
          label: `Trail · ${e.summary}`,
          run: () => nav(`/b/${e.boardId}/trail${e.cardId ? `?card=${e.cardId}` : ''}`),
        })
    })
    if (query.startsWith('create ') || query.startsWith('n ')) {
      const title = q.replace(/^(create|n)\s+/i, '').trim()
      const boardId = boards[0]?.id
      if (boardId && title)
        list.unshift({
          id: 'create',
          label: `Create card “${title}”`,
          run: () => {
            void addCard(boardId, title)
          },
        })
    }
    const held = cards.some((c) => c.id === focused && c.claimedBy)
    LANES.forEach((lane, idx) => {
      if (!held && focused && (!query || lane.name.toLowerCase().includes(query) || String(idx + 1) === query))
        list.unshift({
          id: `lane-${lane.id}`,
          label: `Move focused card to ${lane.name}`,
          run: () => {
            void moveCard(focused, lane.id, 0)
          },
        })
    })
    return list.slice(0, 24)
  }, [q, boards, cards, events, nav, addCard, moveCard, focused])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setOpen(!open)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, setOpen])

  // Reset the highlighted row whenever the palette opens (adjusting state during render, not in an effect).
  const [wasOpen, setWasOpen] = useState(open)
  if (wasOpen !== open) {
    setWasOpen(open)
    setI(0)
  }

  if (!open || typeof document === 'undefined') return null

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-start justify-center p-4 pt-[12vh]">
      <button
        type="button"
        tabIndex={-1}
        className="absolute inset-0 bg-[#151a17]/14 backdrop-blur-[8px]"
        aria-label="Dismiss"
        onClick={() => setOpen(false)}
      />
      <div className="relative w-full max-w-lg">
        <GlassPanel
          modal
          role="dialog"
          aria-modal="true"
          aria-label="Search or jump to"
          className="w-full overflow-hidden rounded-[24px]"
        >
        <div className="flex items-center gap-2 border-b border-line px-3.5">
          <Search className="h-4 w-4 shrink-0 text-subtle" aria-hidden />
          <input
            autoFocus
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setI(0)
            }}
            placeholder="Jump to a board, card, or trail event"
            className="w-full bg-transparent py-3 text-[16px] outline-none focus-visible:outline-none md:text-[15px]"
            onKeyDown={(e) => {
              if (e.key === 'Escape') setOpen(false)
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setI((n) => Math.min(items.length - 1, n + 1))
              }
              if (e.key === 'ArrowUp') {
                e.preventDefault()
                setI((n) => Math.max(0, n - 1))
              }
              if (e.key === 'Enter' && items[i]) {
                items[i].run()
                setOpen(false)
                setQ('')
              }
            }}
          />
          <button
            type="button"
            aria-label="Close search"
            onClick={() => setOpen(false)}
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-muted transition-colors hover:bg-hover hover:text-foreground sm:h-7 sm:w-7"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <ul className="max-h-80 overflow-y-auto p-1">
          {items.length === 0 && <li className="px-3 py-6 text-center text-[13px] text-muted">Nothing to sniff yet</li>}
          {items.map((item, idx) => (
            <li key={item.id}>
              <button
                type="button"
                className={`min-h-11 w-full rounded-[12px] px-3 py-2 text-left text-[13px] break-words ${idx === i ? 'bg-hover' : ''}`}
                onMouseEnter={() => setI(idx)}
                onClick={() => {
                  item.run()
                  setOpen(false)
                  setQ('')
                }}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
        </GlassPanel>
      </div>
    </div>,
    document.body,
  )
}
