import { Archive, ArchiveRestore, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal } from '../../components/Modal'
import { useApp } from '../../store/app'

export function DangerSettings({ boardId }: { boardId: string }) {
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const toast = useApp((s) => s.toast)
  const archiveBoard = useApp((s) => s.archiveBoard)
  const deleteBoard = useApp((s) => s.deleteBoard)
  const nav = useNavigate()
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [confirmName, setConfirmName] = useState('')
  const [working, setWorking] = useState(false)

  const run = async (job: () => Promise<void>, failed: string) => {
    setWorking(true)
    try {
      await job()
    } catch (err) {
      toast(err instanceof Error ? err.message : failed, 'warn')
    } finally {
      setWorking(false)
    }
  }

  if (!board) return null

  return (
    <>
      <section className="rounded-[16px] border border-line bg-surface p-4">
        <h2 className="text-[14px] font-semibold">Archive or delete</h2>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
          <div>
            <p className="text-[13px] font-medium text-foreground">
              {board.archivedAt ? 'This board is archived' : 'Archive this board'}
            </p>
            <p className="mt-0.5 text-[12px] text-muted">
              {board.archivedAt ? 'Restore it to bring it back.' : 'Hides it from your boards. You can restore it later.'}
            </p>
          </div>
          <button
            type="button"
            disabled={working}
            onClick={() =>
              void run(async () => {
                const archive = !board.archivedAt
                await archiveBoard(board.id, archive)
                toast(archive ? 'Board archived' : 'Board restored')
                if (archive) nav('/')
              }, 'Could not update the board.')
            }
            className="inline-flex min-h-11 shrink-0 items-center justify-center gap-1.5 self-start rounded-full border border-line px-3.5 text-[13px] font-medium text-foreground hover:bg-hover disabled:opacity-60 sm:self-auto md:min-h-0 md:py-2 md:text-[12px]"
          >
            {board.archivedAt ? <ArchiveRestore className="h-3.5 w-3.5" /> : <Archive className="h-3.5 w-3.5" />}
            {board.archivedAt ? 'Restore' : 'Archive'}
          </button>
        </div>
        <div className="mt-3 flex flex-col gap-3 border-t border-line pt-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
          <div>
            <p className="text-[13px] font-medium text-foreground">Delete this board</p>
            <p className="mt-0.5 text-[12px] text-muted">Removes cards, comments, plan, trail, and keys. This cannot be undone.</p>
          </div>
          <button
            type="button"
            onClick={() => {
              setConfirmName('')
              setConfirmOpen(true)
            }}
            className="inline-flex min-h-11 shrink-0 items-center justify-center gap-1.5 self-start rounded-full border border-danger px-3.5 text-[13px] font-medium text-danger hover:bg-hover sm:self-auto md:min-h-0 md:py-2 md:text-[12px]"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </button>
        </div>
      </section>

      <Modal open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Delete board">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (confirmName !== board.name) return
            void run(async () => {
              await deleteBoard(board.id)
              setConfirmOpen(false)
              toast('Board deleted')
              nav('/')
            }, 'Could not delete the board.')
          }}
        >
          <p className="text-[13px] text-muted">
            This permanently deletes <span className="font-medium text-foreground">{board.name}</span> and everything in
            it. Type the board name to confirm.
          </p>
          <input
            autoFocus
            value={confirmName}
            onChange={(e) => setConfirmName(e.target.value)}
            placeholder={board.name}
            aria-label="Board name"
            className="field"
          />
          <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={() => setConfirmOpen(false)}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-veil/50 px-4 text-[13px] font-medium text-muted transition-colors hover:bg-veil/80 hover:text-foreground sm:min-w-[96px]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={working || confirmName !== board.name}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-danger px-5 text-[13px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-40 sm:min-w-[160px]"
            >
              {working ? 'Deleting…' : 'Delete forever'}
            </button>
          </div>
        </form>
      </Modal>
    </>
  )
}
