import { useState } from 'react'
import type { Label } from '../../types'
import { useApp } from '../../store/app'

export function KeyCreateForm({
  boardId,
  boardLabels,
  onCreated,
  onCancel,
}: {
  boardId: string
  boardLabels: Label[]
  onCreated: (fresh: { id: string; raw: string }) => void
  onCancel: () => void
}) {
  const createApiKey = useApp((s) => s.createApiKey)
  const toast = useApp((s) => s.toast)
  const [keyName, setKeyName] = useState('')
  const [keyAll, setKeyAll] = useState(true)
  const [keyLabels, setKeyLabels] = useState<string[]>([])

  return (
    <form
      aria-label="New key"
      className="mb-3 space-y-3 rounded-[12px] border border-line bg-panel p-3.5"
      onSubmit={(e) => {
        e.preventDefault()
        if (!keyName.trim()) return
        void createApiKey(boardId, { name: keyName.trim(), allLabels: keyAll, labelIds: keyLabels }).then(({ key, raw }) => {
          onCreated({ id: key.id, raw })
          toast('Key created. Copy it now: it is shown once.')
        })
      }}
    >
      <label className="block">
        <span className="mb-1 block text-[12px] font-medium text-muted">Name</span>
        <input
          autoFocus
          value={keyName}
          onChange={(e) => setKeyName(e.target.value)}
          placeholder="Cursor – dev"
          maxLength={40}
          className="field"
        />
      </label>
      <div>
        <span className="mb-1.5 block text-[12px] font-medium text-muted">Labels this key can see</span>
        <div className="flex flex-wrap gap-2 text-[12px]">
          <button
            type="button"
            aria-pressed={keyAll}
            onClick={() => setKeyAll(true)}
            className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] md:min-h-0 md:py-1 md:text-[12px] ${keyAll ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'}`}
          >
            All labels
          </button>
          {boardLabels.map((lb) => {
            const on = !keyAll && keyLabels.includes(lb.id)
            return (
              <button
                key={lb.id}
                type="button"
                aria-pressed={on}
                onClick={() => {
                  setKeyAll(false)
                  setKeyLabels(on ? keyLabels.filter((x) => x !== lb.id) : [...keyLabels, lb.id])
                }}
                className={`inline-flex min-h-11 items-center rounded-full border px-3.5 text-[13px] md:min-h-0 md:py-1 md:text-[12px] ${on ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'}`}
              >
                {lb.name}
              </button>
            )
          })}
        </div>
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="inline-flex min-h-11 items-center rounded-full px-4 text-[13px] text-muted hover:bg-hover md:min-h-0 md:px-3 md:py-1.5 md:text-[12px]">
          Cancel
        </button>
        <button
          type="submit"
          disabled={!keyName.trim() || (!keyAll && keyLabels.length === 0)}
          className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg disabled:opacity-40 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
        >
          Create key
        </button>
      </div>
    </form>
  )
}
