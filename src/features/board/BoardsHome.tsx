import { Plus } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { brand } from '../../brand'
import { EmptyState } from '../../components/EmptyState'
import { Modal } from '../../components/Modal'
import { BOARD_BACKGROUNDS, LANES, type BoardBackground } from '../../types'
import { connectedAgents, connectionLabel } from '../../lib/connection'
import { useApp } from '../../store/app'

export function BoardsHome() {
  const ready = useApp((s) => s.ready)
  const boards = useApp((s) => s.boards)
  const cards = useApp((s) => s.cards)
  const archiveBoard = useApp((s) => s.archiveBoard)
  const [showArchived, setShowArchived] = useState(false)
  const active = boards.filter((b) => !b.archivedAt)
  const archived = boards.filter((b) => b.archivedAt)
  const actors = useApp((s) => s.actors)
  const apiKeys = useApp((s) => s.apiKeys)
  const addBoard = useApp((s) => s.addBoard)
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [bg, setBg] = useState<BoardBackground>('warm')
  const toast = useApp((s) => s.toast)
  const [busy, setBusy] = useState(false)
  // One key per create attempt: a double click or a retry sends the same key, so the server makes one board.
  const attemptKey = useRef(crypto.randomUUID())

  return (
    <div className="mx-auto max-w-5xl pb-16">
      {(!ready || boards.length > 0) && (
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="page-title">Boards</h1>
            <p className="mt-1 text-[13px] text-muted">Pick a scent trail. {brand.tagline}</p>
          </div>
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="inline-flex min-h-11 items-center gap-1.5 rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg hover:opacity-90"
          >
            <Plus className="h-3.5 w-3.5" />
            New board
          </button>
        </div>
      )}

      {!ready ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="skel h-48" />
          <div className="skel h-48" />
          <div className="skel h-48" />
        </div>
      ) : boards.length === 0 ? (
        <EmptyState
          title="Nothing to sniff yet"
          body="Start a board and agents can pick up cards through MCP."
          action={
            <button
              type="button"
              className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg"
              onClick={() => setOpen(true)}
            >
              New board
            </button>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {active.map((b) => {
            const bc = cards.filter((c) => c.boardId === b.id)
            const agent = connectedAgents(apiKeys, actors, b.id)[0]
            return (
              <button
                key={b.id}
                type="button"
                onClick={() => nav(`/b/${b.id}`)}
                className="group overflow-hidden rounded-[16px] border border-line bg-surface text-left transition-colors hover:border-subtle"
              >
                <div
                  data-bg={b.background}
                  className="relative h-24 border-b border-line bg-cover bg-center"
                  style={
                    b.backgroundImage ? { backgroundImage: `url("${b.backgroundImage}")` } : undefined
                  }
                >
                  <span className="absolute top-3 right-3 inline-flex items-center gap-1.5 rounded-full bg-surface px-2.5 py-0.5 text-[11px] text-muted">
                    <span className={`h-1.5 w-1.5 rounded-full ${agent ? 'bg-brand' : 'bg-subtle'}`} />
                    {agent ? connectionLabel(connectedAgents(apiKeys, actors, b.id)) : 'Idle'}
                  </span>
                </div>
                <div className="p-4">
                  <div className="flex items-baseline justify-between gap-2">
                    <p className="min-w-0 truncate font-serif text-[18px] leading-tight font-medium text-foreground">{b.name}</p>
                    <span className="font-mono text-[11px] text-subtle">{bc.length} cards</span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {LANES.map((l) => (
                      <span
                        key={l.id}
                        className="inline-flex items-center gap-1 rounded-full bg-bubble px-2 py-0.5 text-[11px] text-muted"
                      >
                        <span className="h-1.5 w-1.5 rounded-full" style={{ background: `var(--lane-${l.id})` }} />
                        {l.name}{' '}
                        <span className="font-mono text-subtle">{bc.filter((c) => c.laneId === l.id).length}</span>
                      </span>
                    ))}
                  </div>
                </div>
              </button>
            )
          })}

          <button
            type="button"
            onClick={() => setOpen(true)}
            className="flex min-h-[210px] flex-col items-center justify-center gap-2 rounded-[16px] border border-dashed border-subtle bg-panel text-[13px] font-medium text-muted transition-colors hover:border-brand hover:bg-hover hover:text-foreground"
          >
            <span className="grid h-9 w-9 place-items-center rounded-full bg-bubble text-foreground">
              <Plus className="h-4 w-4" />
            </span>
            New board
          </button>
        </div>
      )}

      {ready && archived.length > 0 && (
        <div className="mt-8">
          <button
            type="button"
            onClick={() => setShowArchived((v) => !v)}
            className="inline-flex min-h-11 items-center text-[13px] font-medium text-muted hover:text-foreground"
          >
            {showArchived ? 'Hide' : 'Show'} archived ({archived.length})
          </button>
          {showArchived && (
            <ul className="mt-3 divide-y divide-line rounded-[16px] border border-line bg-surface">
              {archived.map((b) => (
                <li key={b.id} className="flex items-center justify-between gap-3 px-4 py-3">
                  <button
                    type="button"
                    onClick={() => nav(`/b/${b.id}`)}
                    className="min-w-0 truncate text-left text-[13px] text-foreground hover:underline"
                  >
                    {b.name}
                  </button>
                  <button
                    type="button"
                    onClick={() => void archiveBoard(b.id, false).catch(() => {})}
                    className="inline-flex h-11 shrink-0 items-center rounded-full border border-line px-3 text-[12px] text-muted hover:bg-hover hover:text-foreground"
                  >
                    Restore
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="New board">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!name.trim() || busy) return
            setBusy(true)
            addBoard(name.trim(), bg, attemptKey.current)
              .then((b) => {
                attemptKey.current = crypto.randomUUID()
                setOpen(false)
                setName('')
                nav(`/b/${b.id}`)
              })
              .catch((err: unknown) => {
                toast(err instanceof Error ? err.message : 'Could not create the board.', 'warn')
              })
              .finally(() => setBusy(false))
          }}
        >
          <div>
            <label htmlFor="board-name" className="mb-1.5 block text-[12px] font-medium text-muted">
              Board name
            </label>
            <input
              id="board-name"
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Payments v2"
              className="field"
            />
          </div>
          <div>
            <span className="mb-2 block text-[12px] font-medium text-muted">Background wash</span>
            <div className="flex gap-2.5">
              {BOARD_BACKGROUNDS.map((id) => (
                <button
                  key={id}
                  type="button"
                  data-bg={id}
                  onClick={() => setBg(id)}
                  className={`h-11 w-11 rounded-full border transition-transform ${
                    bg === id ? 'border-brand ring-2 ring-brand' : 'border-line hover:border-subtle'
                  }`}
                  aria-label={id}
                />
              ))}
            </div>
          </div>
          <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-white/50 px-4 text-[13px] font-medium text-muted transition-colors hover:bg-white/80 hover:text-foreground sm:min-w-[96px]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-primary px-5 text-[13px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-60 sm:min-w-[140px]"
            >
              {busy ? 'Creating…' : 'Create board'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
