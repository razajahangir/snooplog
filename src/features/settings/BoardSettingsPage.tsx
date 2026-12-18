import { Archive, ArchiveRestore, ImagePlus, Pencil, Tag, Trash2, X } from 'lucide-react'
import { BoardRuleSetSection } from './RuleSetSection'
import { useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Modal } from '../../components/Modal'
import { Switch } from '../../components/Switch'
import { useApp } from '../../store/app'
import { LABEL_COLORS, type LabelColor } from '../../types'

type SettingsTab = 'general' | 'workflow' | 'rules' | 'danger'

const TABS: { id: SettingsTab; label: string }[] = [
  { id: 'general', label: 'General' },
  { id: 'workflow', label: 'Workflow' },
  { id: 'rules', label: 'Rule set' },
  { id: 'danger', label: 'Danger' },
]

function loadImage(url: string) {
  return new Promise<HTMLImageElement>((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('Could not read that image.'))
    img.src = url
  })
}

async function fileToBackground(file: File) {
  if (!file.type.startsWith('image/')) throw new Error('Choose an image file.')
  if (file.size > 8_000_000) throw new Error('Image is larger than 8 MB.')
  const url = URL.createObjectURL(file)
  try {
    const img = await loadImage(url)
    const scale = Math.min(1, 1600 / Math.max(img.width, img.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(img.width * scale))
    canvas.height = Math.max(1, Math.round(img.height * scale))
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('Could not read that image.')
    ctx.fillStyle = '#f3efe4'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    return canvas.toDataURL('image/jpeg', 0.82)
  } finally {
    URL.revokeObjectURL(url)
  }
}

export function BoardSettingsPage() {
  const { boardId = '' } = useParams()
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const patchBoard = useApp((s) => s.patchBoard)
  const addLabel = useApp((s) => s.addLabel)
  const removeLabel = useApp((s) => s.removeLabel)
  const renameLabel = useApp((s) => s.renameLabel)
  const toast = useApp((s) => s.toast)
  const archiveBoard = useApp((s) => s.archiveBoard)
  const deleteBoard = useApp((s) => s.deleteBoard)
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [confirmName, setConfirmName] = useState('')
  const [working, setWorking] = useState(false)

  const tab: SettingsTab = TABS.find((t) => t.id === params.get('tab'))?.id ?? 'general'
  const selectTab = (id: SettingsTab) => {
    const next = new URLSearchParams(params)
    if (id === 'general') next.delete('tab')
    else next.set('tab', id)
    setParams(next, { replace: true })
  }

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

  const [newLabel, setNewLabel] = useState('')
  const [readingImage, setReadingImage] = useState(false)
  const [editId, setEditId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [newColor, setNewColor] = useState<LabelColor>('green')

  const boardLabels = board?.labels ?? []

  return (
    <div className="mx-auto max-w-2xl space-y-5 pb-12">
      <div>
        <h1 className="page-title">Settings</h1>
        <p className="mt-1 text-[13px] text-muted">Look, labels, and rules for this board.</p>
      </div>

      <div
        role="tablist"
        aria-label="Board settings sections"
        className="no-scrollbar inline-flex max-w-full gap-1 overflow-x-auto rounded-full border border-white/40 bg-white/25 p-1"
      >
        {TABS.map((t) => {
          const active = t.id === tab
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              id={`settings-tab-${t.id}`}
              aria-selected={active}
              aria-controls={`settings-panel-${t.id}`}
              onClick={() => selectTab(t.id)}
              className={`inline-flex min-h-11 shrink-0 items-center rounded-full px-3.5 text-[13px] transition-colors md:min-h-0 md:h-8 md:px-3.5 md:text-[12.5px] ${
                active
                  ? 'bg-white/75 font-semibold text-foreground shadow-[0_1px_2px_rgba(21,26,23,0.06),inset_0_1px_0_rgba(255,255,255,0.8)]'
                  : 'font-medium text-muted hover:bg-white/30 hover:text-foreground'
              }`}
            >
              {t.label}
            </button>
          )
        })}
      </div>

      <div
        role="tabpanel"
        id={`settings-panel-${tab}`}
        aria-labelledby={`settings-tab-${tab}`}
        className="space-y-5"
      >
      {tab === 'general' && (
        <>
          <section className="rounded-[16px] border border-line bg-surface p-4 md:p-5">
            <div className="mb-2 flex items-center gap-2">
              <ImagePlus className="h-4 w-4 text-subtle" />
              <h2 className="text-[14px] font-semibold">Background</h2>
            </div>
            <p className="mb-3 text-[12px] text-muted">
              Optional photo behind the glass. Cards stay on solid paper so the type stays readable.
            </p>
            {board?.backgroundImage && (
              <img
                src={board.backgroundImage}
                alt=""
                className="mb-3 h-28 w-full rounded-[12px] border border-line object-cover"
              />
            )}
            <div className="flex flex-wrap gap-2">
              <label className="inline-flex min-h-11 cursor-pointer items-center rounded-[12px] bg-primary px-3.5 text-[13px] font-medium text-primary-fg hover:opacity-90 md:text-[12px]">
                {readingImage ? 'Reading image…' : board?.backgroundImage ? 'Replace image' : 'Choose image'}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  className="sr-only"
                  disabled={readingImage}
                  onChange={(e) => {
                    const file = e.target.files?.[0]
                    e.target.value = ''
                    if (!file) return
                    setReadingImage(true)
                    void fileToBackground(file)
                      .then((url) => patchBoard(boardId, { backgroundImage: url }))
                      .then(() => toast('Background image set'))
                      .catch((err: unknown) => toast(err instanceof Error ? err.message : 'Could not use that image', 'warn'))
                      .finally(() => setReadingImage(false))
                  }}
                />
              </label>
              {board?.backgroundImage && (
                <button
                  type="button"
                  onClick={() => void patchBoard(boardId, { backgroundImage: null })}
                  className="inline-flex min-h-11 items-center rounded-[12px] border border-line px-3.5 text-[13px] text-foreground hover:bg-hover md:text-[12px]"
                >
                  Remove image
                </button>
              )}
            </div>
          </section>

          <section className="rounded-[16px] border border-line bg-surface p-4 md:p-5">
            <div className="mb-3 flex items-center gap-2">
              <Tag className="h-4 w-4 text-subtle" />
              <h2 className="text-[14px] font-semibold">Labels</h2>
            </div>
            <p className="mb-3 text-[12px] text-muted">
              Agents and API keys use these to pick the right cards.
            </p>
            <div className="mb-4 flex flex-wrap gap-2">
              {boardLabels.length === 0 && <p className="text-[12px] text-subtle">No labels yet.</p>}
              {boardLabels.map((lb) => (
                <span
                  key={lb.id}
                  className="inline-flex min-h-11 items-center gap-1 rounded-full py-1 pr-1 pl-3 text-[12px] font-medium md:min-h-0"
                  style={{ background: LABEL_COLORS[lb.color].bg, color: LABEL_COLORS[lb.color].fg }}
                >
                  {editId === lb.id ? (
                    <input
                      autoFocus
                      value={editName}
                      maxLength={24}
                      aria-label={`Rename label ${lb.name}`}
                      onChange={(e) => setEditName(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Escape') setEditId(null)
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          void renameLabel(boardId, lb.id, editName).then((ok) => ok && setEditId(null))
                        }
                      }}
                      onBlur={() => setEditId(null)}
                      className="w-24 rounded-full bg-surface px-2 py-0.5 text-[12px] text-foreground outline-none ring-1 ring-foreground/40"
                    />
                  ) : (
                    <>
                      {lb.name}
                      <button
                        type="button"
                        aria-label={`Rename label ${lb.name}`}
                        title="Rename label"
                        className="grid h-9 w-9 place-items-center rounded-full hover:bg-foreground/10 md:h-8 md:w-8"
                        onClick={() => {
                          setEditId(lb.id)
                          setEditName(lb.name)
                        }}
                      >
                        <Pencil className="h-3 w-3" />
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    aria-label={`Delete label ${lb.name}`}
                    title="Delete label (removes it from all cards)"
                    className="grid h-9 w-9 place-items-center rounded-full hover:bg-foreground/10 md:h-8 md:w-8"
                    onClick={() => void removeLabel(boardId, lb.id)}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
            <form
              className="flex flex-wrap items-center gap-2 border-t border-line pt-3"
              onSubmit={(e) => {
                e.preventDefault()
                void addLabel(boardId, newLabel, newColor).then((ok) => {
                  if (ok) setNewLabel('')
                })
              }}
            >
              <input
                value={newLabel}
                onChange={(e) => setNewLabel(e.target.value)}
                maxLength={24}
                placeholder="New label, e.g. backend"
                aria-label="New label name"
                className="field min-w-[160px] flex-1"
              />
              <div className="flex items-center gap-1.5" role="radiogroup" aria-label="Label color">
                {(Object.keys(LABEL_COLORS) as LabelColor[]).map((c) => (
                  <button
                    key={c}
                    type="button"
                    role="radio"
                    aria-checked={newColor === c}
                    aria-label={c}
                    onClick={() => setNewColor(c)}
                    className={`h-11 w-11 rounded-full border-2 md:h-6 md:w-6 ${newColor === c ? 'border-foreground' : 'border-transparent'}`}
                    style={{ background: LABEL_COLORS[c].dot }}
                  />
                ))}
              </div>
              <button
                type="submit"
                disabled={!newLabel.trim()}
                className="inline-flex min-h-11 items-center rounded-[12px] bg-primary px-3.5 text-[13px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-60 md:min-h-0 md:py-2 md:text-[12px]"
              >
                Add label
              </button>
            </form>
          </section>
        </>
      )}

      {tab === 'workflow' && (
        <>
          <section className="rounded-[16px] border border-line bg-surface p-4 md:px-5 md:py-4">
            <p className="text-[13px] font-medium text-foreground">Git remote</p>
            <p className="mt-0.5 text-[12px] text-muted">
              Used to check that a card&apos;s branch exists before it is stored. Leave empty to only check the name format.
            </p>
            <form
              className="mt-3 flex flex-col gap-2 sm:flex-row"
              onSubmit={(e) => {
                e.preventDefault()
                const value = new FormData(e.currentTarget).get('gitRemote')
                const gitRemote = typeof value === 'string' && value.trim() ? value.trim() : null
                void patchBoard(boardId, { gitRemote })
              }}
            >
              <input
                key={`${boardId}-${board?.gitRemote ?? ''}`}
                name="gitRemote"
                defaultValue={board?.gitRemote ?? ''}
                placeholder="https://github.com/you/repo.git"
                className="field flex-1"
              />
              <button type="submit" className="inline-flex min-h-11 items-center justify-center rounded-[12px] bg-primary px-3.5 text-[13px] font-medium text-primary-fg hover:opacity-90 md:min-h-0 md:py-2 md:text-[12px]">
                Save
              </button>
            </form>
          </section>

          <section className="flex flex-col gap-3 rounded-[16px] border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4 md:px-5 md:py-4">
            <div className="min-w-0">
              <p className="text-[13px] font-medium text-foreground">
                Allow agent to move cards from Backlog to To do
              </p>
              <p className="mt-0.5 text-[12px] text-muted">
                Off by default so humans control what enters the queue. Locked attempts are logged in the Trail.
              </p>
            </div>
            <Switch
              checked={Boolean(board?.allowBacklogToTodo)}
              onChange={(next) => void patchBoard(boardId, { allowBacklogToTodo: next })}
              label="Allow agent to move cards from Backlog to To do"
            />
          </section>

          <section className="flex flex-col gap-3 rounded-[16px] border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4 md:px-5 md:py-4">
            <div className="min-w-0">
              <p className="text-[13px] font-medium text-foreground">Agents pull plan updates automatically</p>
              <p className="mt-0.5 text-[12px] text-muted">
                On, they apply new plan and comment pings. Off, they ask you first and the update stays pending.
              </p>
            </div>
            <Switch
              checked={board?.agentAutoPull !== false}
              onChange={(next) => void patchBoard(boardId, { agentAutoPull: next })}
              label="Agents pull plan updates automatically"
            />
          </section>
        </>
      )}

      {tab === 'rules' && boardId && <BoardRuleSetSection boardId={boardId} />}

      {tab === 'danger' && board && (
        <section className="rounded-[16px] border border-line bg-surface p-4 md:p-5">
          <h2 className="text-[14px] font-semibold">Archive or delete</h2>
          <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
            <div>
              <p className="text-[13px] font-medium text-foreground">
                {board.archivedAt ? 'This board is archived' : 'Archive this board'}
              </p>
              <p className="mt-0.5 text-[12px] text-muted">
                {board.archivedAt
                  ? 'It is hidden from your boards. Restore it to bring it back.'
                  : 'Hides it from your boards. Cards, plan and trail are kept, and you can restore it any time.'}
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
          <div className="mt-4 flex flex-col gap-3 border-t border-line pt-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
            <div>
              <p className="text-[13px] font-medium text-foreground">Delete this board</p>
              <p className="mt-0.5 text-[12px] text-muted">
                Permanently removes its cards, comments, plan, trail and API keys. This cannot be undone.
              </p>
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
      )}
      </div>

      <Modal open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Delete board">
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (!board || confirmName !== board.name) return
            void run(async () => {
              await deleteBoard(board.id)
              setConfirmOpen(false)
              toast('Board deleted')
              nav('/')
            }, 'Could not delete the board.')
          }}
        >
          <p className="text-[13px] text-muted">
            This permanently deletes <span className="font-medium text-foreground">{board?.name}</span> and everything in
            it. Type the board name to confirm.
          </p>
          <input
            autoFocus
            value={confirmName}
            onChange={(e) => setConfirmName(e.target.value)}
            placeholder={board?.name}
            aria-label="Board name"
            className="field"
          />
          <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={() => setConfirmOpen(false)}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-white/50 px-4 text-[13px] font-medium text-muted transition-colors hover:bg-white/80 hover:text-foreground sm:min-w-[96px]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={working || !board || confirmName !== board.name}
              className="inline-flex min-h-11 items-center justify-center rounded-full bg-danger px-5 text-[13px] font-medium text-white hover:opacity-90 disabled:opacity-40 sm:min-w-[160px]"
            >
              {working ? 'Deleting…' : 'Delete forever'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
