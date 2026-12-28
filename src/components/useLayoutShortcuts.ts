import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useApp } from '../store/app'
import { LANES } from '../types'

export function useLayoutShortcuts({
  boardId,
  onToggleSidebar,
  onNewCard,
}: {
  boardId: string | undefined
  onToggleSidebar: () => void
  onNewCard: () => void
}) {
  const navTo = useNavigate()
  const setPalette = useApp((s) => s.setPaletteOpen)
  const moveCard = useApp((s) => s.moveCard)
  const focused = useApp((s) => s.focusedCardId)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null
      const tag = el?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      if (el?.isContentEditable || el?.closest?.('.cm-editor')) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key === '[') {
        e.preventDefault()
        onToggleSidebar()
      }
      if (e.key === 'n' && boardId) {
        e.preventDefault()
        onNewCard()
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
  }, [boardId, focused, moveCard, navTo, onNewCard, onToggleSidebar, setPalette])
}
