import { ArrowDown, ArrowUp, Check, Plus, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { AcceptanceItem } from '../../types'

const renumber = (items: AcceptanceItem[]) => items.map((x, order) => ({ ...x, order }))

function CriterionField({
  value,
  done,
  label,
  onChange,
  onBlur,
}: {
  value: string
  done: boolean
  label: string
  onChange: (value: string) => void
  onBlur: (value: string) => void
}) {
  const ref = useRef<HTMLTextAreaElement | null>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = '0px'
    el.style.height = `${el.scrollHeight}px`
  }, [value])
  return (
    <textarea
      ref={ref}
      rows={1}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onBlur={(e) => onBlur(e.target.value)}
      aria-label={label}
      className={`min-h-11 min-w-0 flex-1 resize-none bg-transparent py-2 text-[13px] leading-snug outline-none md:min-h-0 md:py-0 ${
        done ? 'text-subtle line-through' : 'text-foreground'
      }`}
    />
  )
}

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
          <div key={item.id} className="row !items-start !flex-wrap">
            <button
              type="button"
              role="checkbox"
              aria-checked={item.done}
              aria-label={`${item.done ? 'Untick' : 'Tick'} criterion ${idx + 1}`}
              onClick={() => update(item.id, { done: !item.done })}
              className="mt-0.5 grid h-11 w-11 shrink-0 place-items-center md:mt-1 md:h-[18px] md:w-[18px]"
            >
              <span
                className={`grid h-[18px] w-[18px] place-items-center rounded-[5px] border ${
                  item.done ? 'border-brand bg-brand text-primary-fg' : 'border-subtle bg-surface'
                }`}
              >
                {item.done && <Check className="h-3 w-3" />}
              </span>
            </button>
            <div className="min-w-0 flex-1">
              <CriterionField
                value={item.text}
                done={item.done}
                label={`Criterion ${idx + 1}`}
                onChange={(next) => update(item.id, { text: next })}
                onBlur={(next) => !next.trim() && onChange(renumber(sorted.filter((i) => i.id !== item.id)))}
              />
              {item.note && <p className="pb-2 text-[12px] leading-snug text-muted">{item.note}</p>}
            </div>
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
