import { ArrowDown, ArrowUp, Check, Plus, X } from 'lucide-react'
import { useState } from 'react'
import type { AcceptanceItem } from '../../types'

const renumber = (items: AcceptanceItem[]) => items.map((x, order) => ({ ...x, order }))

/** Acceptance criteria as a checklist: tick, edit, reorder, remove, add. */
export function AcceptanceList({
  items,
  onChange,
}: {
  items: AcceptanceItem[]
  onChange: (items: AcceptanceItem[]) => void
}) {
  const [text, setText] = useState('')
  const sorted = [...items].sort((a, b) => a.order - b.order)
  const done = sorted.filter((i) => i.done).length

  const update = (id: string, patch: Partial<AcceptanceItem>) =>
    onChange(sorted.map((i) => (i.id === id ? { ...i, ...patch } : i)))
  const move = (idx: number, to: number) => {
    const next = [...sorted]
    const [it] = next.splice(idx, 1)
    next.splice(to, 0, it)
    onChange(renumber(next))
  }

  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <span className="text-[12px] font-medium text-muted">Acceptance criteria</span>
        {sorted.length > 0 && (
          <span className="font-mono text-[11px] text-subtle">
            {done}/{sorted.length} done
          </span>
        )}
      </div>
      <div className="rows">
        {sorted.length === 0 && <div className="row text-subtle">No criteria yet.</div>}
        {sorted.map((item, idx) => (
          <div key={item.id} className="row !flex-wrap">
            <button
              type="button"
              role="checkbox"
              aria-checked={item.done}
              aria-label={`${item.done ? 'Untick' : 'Tick'} criterion ${idx + 1}`}
              onClick={() => update(item.id, { done: !item.done })}
              className={`grid h-11 w-11 shrink-0 place-items-center rounded-[8px] border md:h-[18px] md:w-[18px] md:rounded-[5px] ${
                item.done ? 'border-brand bg-brand text-primary-fg' : 'border-subtle bg-surface'
              }`}
            >
              {item.done && <Check className="h-3 w-3" />}
            </button>
            <input
              value={item.text}
              onChange={(e) => update(item.id, { text: e.target.value })}
              onBlur={(e) => !e.target.value.trim() && onChange(renumber(sorted.filter((i) => i.id !== item.id)))}
              aria-label={`Criterion ${idx + 1}`}
              className={`min-w-[8rem] flex-1 bg-transparent text-[13px] outline-none ${item.done ? 'text-subtle line-through' : 'text-foreground'}`}
            />
            <div className="ml-auto flex shrink-0">
              <button
                type="button"
                aria-label={`Move criterion ${idx + 1} up`}
                disabled={idx === 0}
                onClick={() => move(idx, idx - 1)}
                className="row-x disabled:opacity-20"
              >
                <ArrowUp className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label={`Move criterion ${idx + 1} down`}
                disabled={idx === sorted.length - 1}
                onClick={() => move(idx, idx + 1)}
                className="row-x disabled:opacity-20"
              >
                <ArrowDown className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label={`Remove criterion ${idx + 1}`}
                className="row-x"
                onClick={() => onChange(renumber(sorted.filter((i) => i.id !== item.id)))}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (!text.trim()) return
          onChange(renumber([...sorted, { id: crypto.randomUUID().slice(0, 8), text: text.trim(), order: sorted.length, done: false }]))
          setText('')
        }}
      >
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Add criterion…" className="field" />
        <button type="submit" className="field-btn" aria-label="Add criterion">
          <Plus className="h-3.5 w-3.5" />
        </button>
      </form>
    </div>
  )
}
