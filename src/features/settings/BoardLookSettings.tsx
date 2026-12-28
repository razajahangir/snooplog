import { ImagePlus, Pencil, Tag, X } from 'lucide-react'
import { useState } from 'react'
import { Switch } from '../../components/Switch'
import { useApp } from '../../store/app'
import { LABEL_COLORS, type LabelColor } from '../../types'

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

export function BoardLookSettings({ boardId }: { boardId: string }) {
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const patchBoard = useApp((s) => s.patchBoard)
  const addLabel = useApp((s) => s.addLabel)
  const removeLabel = useApp((s) => s.removeLabel)
  const renameLabel = useApp((s) => s.renameLabel)
  const toast = useApp((s) => s.toast)
  const [newLabel, setNewLabel] = useState('')
  const [readingImage, setReadingImage] = useState(false)
  const [editId, setEditId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [newColor, setNewColor] = useState<LabelColor>('green')
  const boardLabels = board?.labels ?? []

  return (
    <div className="space-y-3">
      <section className="rounded-[16px] border border-line bg-surface p-4">
        <div className="mb-2 flex items-center gap-2">
          <ImagePlus className="h-4 w-4 text-subtle" />
          <h2 className="text-[14px] font-semibold">Background</h2>
        </div>
        <p className="mb-3 text-[12px] text-muted">Optional photo. Cards stay on solid paper.</p>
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

      <section className="rounded-[16px] border border-line bg-surface p-4">
        <div className="mb-3 flex items-center gap-2">
          <Tag className="h-4 w-4 text-subtle" />
          <h2 className="text-[14px] font-semibold">Labels</h2>
        </div>
        <div className="mb-3 flex flex-wrap gap-2">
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
          className="flex flex-col gap-3 border-t border-line pt-3"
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
            className="field w-full"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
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
          </div>
        </form>
      </section>

      <section className="rounded-[16px] border border-line bg-surface p-4">
        <p className="text-[13px] font-medium text-foreground">Git remote</p>
        <p className="mt-0.5 text-[12px] text-muted">Checks that a card branch exists. Leave empty to check the name only.</p>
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

      <section className="flex flex-col gap-3 rounded-[16px] border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
        <div className="min-w-0">
          <p className="text-[13px] font-medium text-foreground">Agents pull plan updates automatically</p>
          <p className="mt-0.5 text-[12px] text-muted">Off, they ask you first and the update stays pending.</p>
        </div>
        <Switch
          checked={board?.agentAutoPull !== false}
          onChange={(next) => void patchBoard(boardId, { agentAutoPull: next })}
          label="Agents pull plan updates automatically"
        />
      </section>
    </div>
  )
}
