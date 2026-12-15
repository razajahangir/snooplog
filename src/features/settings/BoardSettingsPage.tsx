import { Archive, ArchiveRestore, ImagePlus, Pencil, Tag, Trash2, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Modal } from '../../components/Modal'
import { Switch } from '../../components/Switch'
import { useApp } from '../../store/app'
import { getTheme, themes, type Theme } from '../../themes'
import { LABEL_COLORS, type LabelColor } from '../../types'

const lightThemes = themes.filter((t) => t.mode === 'light')
const darkThemes = themes.filter((t) => t.mode === 'dark')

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
    ctx.fillStyle = '#f7f5ef'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    return canvas.toDataURL('image/jpeg', 0.82)
  } finally {
    URL.revokeObjectURL(url)
  }
}

function ThemeChoice({
  theme,
  selected,
  onSelect,
}: {
  theme: Theme
  selected: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={`overflow-hidden rounded-[12px] border text-left transition-colors ${
        selected ? 'border-foreground ring-1 ring-foreground' : 'border-line hover:border-subtle'
      }`}
    >
      <span
        className="flex h-14 items-end gap-1.5 border-b border-line p-2"
        style={{ background: theme.tokens.background }}
      >
        <span className="h-6 flex-1 rounded-[6px] border" style={{ background: theme.tokens.surface, borderColor: theme.tokens.line }} />
        <span className="h-6 w-6 rounded-[6px]" style={{ background: theme.tokens.brand }} />
        <span className="h-6 w-6 rounded-[6px]" style={{ background: theme.tokens.primary }} />
      </span>
      <span className="block px-2.5 py-2">
        <span className="block text-[13px] font-medium text-foreground">{theme.name}</span>
        <span className="mt-0.5 block text-[11px] leading-snug text-subtle">{theme.blurb}</span>
      </span>
    </button>
  )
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

  const [newLabel, setNewLabel] = useState('')
  const [readingImage, setReadingImage] = useState(false)
  const [editId, setEditId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [newColor, setNewColor] = useState<LabelColor>('green')

  const boardLabels = board?.labels ?? []
  const theme = getTheme(board?.themeId ?? null)

  return (
    <div className="mx-auto max-w-2xl space-y-5 pb-16">
      <div>
        <h1 className="page-title">Settings</h1>
        <p className="mt-1 text-[13px] text-muted">Look, labels, and rules for this board.</p>
      </div>

      <section className="rounded-[16px] border border-line bg-surface p-5">
        <h2 className="text-[14px] font-semibold">Theme</h2>
        <p className="mt-1 mb-4 text-[12px] text-muted">Used while this board is open. Boards home stays on its own theme.</p>
        <p className="mb-2 text-[12px] font-medium text-muted">Light</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {lightThemes.map((item) => (
            <ThemeChoice
              key={item.id}
              theme={item}
              selected={theme.id === item.id}
              onSelect={() => void patchBoard(boardId, { themeId: item.id })}
            />
          ))}
        </div>
        <p className="mt-4 mb-2 text-[12px] font-medium text-muted">Dark</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {darkThemes.map((item) => (
            <ThemeChoice
              key={item.id}
              theme={item}
              selected={theme.id === item.id}
              onSelect={() => void patchBoard(boardId, { themeId: item.id })}
            />
          ))}
        </div>

        {theme.image && (
          <div className="mt-5 border-t border-line pt-4">
            <div className="mb-2 flex items-center gap-2">
              <ImagePlus className="h-4 w-4 text-subtle" />
              <h3 className="text-[13px] font-medium text-foreground">Background image</h3>
            </div>
            <p className="mb-3 text-[12px] text-muted">
              Sits behind this board on Paper Mint. Cards stay on solid paper so the type stays readable.
            </p>
            {board?.backgroundImage && (
              <img
                src={board.backgroundImage}
                alt=""
                className="mb-3 h-28 w-full rounded-[12px] border border-line object-cover"
              />
            )}
            <div className="flex flex-wrap gap-2">
              <label className="inline-flex cursor-pointer items-center rounded-[12px] bg-primary px-3.5 py-2 text-[12px] font-medium text-primary-fg hover:opacity-90">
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
                  className="rounded-[12px] border border-line px-3.5 py-2 text-[12px] text-foreground hover:bg-hover"
                >
                  Remove image
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      <section className="rounded-[16px] border border-line bg-surface p-5">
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
              className="inline-flex items-center gap-1 rounded-full py-1 pr-1 pl-3 text-[12px] font-medium"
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
                    className="grid h-5 w-5 place-items-center rounded-full hover:bg-foreground/10"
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
                className="grid h-5 w-5 place-items-center rounded-full hover:bg-foreground/10"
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
                className={`h-6 w-6 rounded-full border-2 ${newColor === c ? 'border-foreground' : 'border-transparent'}`}
                style={{ background: LABEL_COLORS[c].dot }}
              />
            ))}
          </div>
          <button
            type="submit"
            disabled={!newLabel.trim()}
            className="rounded-[12px] bg-primary px-3.5 py-2 text-[12px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-60"
          >
            Add label
          </button>
        </form>
      </section>

      <section className="rounded-[16px] border border-line bg-surface px-5 py-4">
        <p className="text-[13px] font-medium text-foreground">Git remote</p>
        <p className="mt-0.5 text-[12px] text-muted">
          Used to check that a card&apos;s branch exists before it is stored. Leave empty to only check the name format.
        </p>
        <form
          className="mt-3 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            const value = new FormData(e.currentTarget).get('gitRemote')
            const gitRemote = typeof value === 'string' && value.trim() ? value.trim() : null
            void patchBoard(boardId, { gitRemote })
          }}
        >
          <input
            name="gitRemote"
            defaultValue={board?.gitRemote ?? ''}
            placeholder="https://github.com/you/repo.git"
            className="field flex-1"
          />
          <button type="submit" className="rounded-[12px] bg-primary px-3.5 py-2 text-[12px] font-medium text-primary-fg hover:opacity-90">
            Save
          </button>
        </form>
      </section>

      <section className="flex items-center justify-between gap-4 rounded-[16px] border border-line bg-surface px-5 py-4">
        <div>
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

      {board && (
        <section className="rounded-[16px] border border-line bg-surface p-5">
          <h2 className="text-[14px] font-semibold">Archive or delete</h2>
          <div className="mt-4 flex items-center justify-between gap-4">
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
              className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line px-3.5 py-2 text-[12px] font-medium text-foreground hover:bg-hover disabled:opacity-60"
            >
              {board.archivedAt ? <ArchiveRestore className="h-3.5 w-3.5" /> : <Archive className="h-3.5 w-3.5" />}
              {board.archivedAt ? 'Restore' : 'Archive'}
            </button>
          </div>
          <div className="mt-4 flex items-center justify-between gap-4 border-t border-line pt-4">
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
              className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-danger px-3.5 py-2 text-[12px] font-medium text-danger hover:bg-hover"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete
            </button>
          </div>
        </section>
      )}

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
          <button
            type="submit"
            disabled={working || !board || confirmName !== board.name}
            className="w-full rounded-[12px] bg-danger py-2.5 text-[13px] font-medium text-white hover:opacity-90 disabled:opacity-40"
          >
            {working ? 'Deleting…' : 'Delete board forever'}
          </button>
        </form>
      </Modal>
    </div>
  )
}
