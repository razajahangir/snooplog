import { useState } from 'react'
import { Modal } from './Modal'
import { useApp } from '../store/app'
import type { LaneId } from '../types'

export function NewCardModal({
  open,
  boardId,
  laneId,
  laneName,
  onClose,
}: {
  open: boolean
  boardId: string | undefined
  laneId: LaneId | undefined
  laneName: string
  onClose: () => void
}) {
  const addCard = useApp((s) => s.addCard)
  const [title, setTitle] = useState('')

  return (
    <Modal open={open} onClose={onClose} title="New card">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!title.trim() || !boardId) return
          void addCard(boardId, title.trim(), laneId)
          setTitle('')
          onClose()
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
            onClick={onClose}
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
  )
}
