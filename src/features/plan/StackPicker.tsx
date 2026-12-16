import { Plus } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { AnchoredPanel } from '../../components/AnchoredPanel'
import { TechChip } from '../../components/TechChip'
import { stackKey, withPositions } from '../../lib/versions'
import { searchTechnologies, TECH_CATEGORIES } from '../../services/technologies'
import type { CatalogTech, StackItem } from '../../types'
import { StackChipPopover } from './StackChipPopover'

/** Pick the technologies a plan builds on. Autocomplete from the catalog, or add a custom entry with a category. */
export function StackPicker({
  value,
  onChange,
  baseline,
  nextVersion,
}: {
  value: StackItem[]
  onChange: (items: StackItem[]) => void
  /** The stack of the latest saved version: anything not in it is new and gets the next version's colour. */
  baseline: StackItem[]
  nextVersion: number
}) {
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [found, setFound] = useState<CatalogTech[]>([])
  const [custom, setCustom] = useState<{ name: string; category: string } | null>(null)
  const [editing, setEditing] = useState<number | null>(null)
  const anchor = useRef<HTMLInputElement | null>(null)
  const list = useRef<HTMLUListElement | null>(null)

  useEffect(() => {
    let alive = true
    void searchTechnologies(q, 40).then((r) => alive && setFound(r))
    return () => {
      alive = false
    }
  }, [q])

  const taken = new Set(value.map(stackKey))
  const needle = q.trim().toLowerCase()
  const matches = found.filter((t) => !taken.has(`catalog:${t.id}`))
  const exact = found.some((t) => t.name.toLowerCase() === needle) || taken.has(`name:${needle}`)
  const canAdd = needle.length > 0 && !exact
  const options: ({ kind: 'tech'; tech: CatalogTech } | { kind: 'add'; name: string })[] = [
    ...matches.map((tech) => ({ kind: 'tech' as const, tech })),
    ...(canAdd ? [{ kind: 'add' as const, name: q.trim() }] : []),
  ]
  const idx = Math.min(active, Math.max(options.length - 1, 0))

  const add = (item: Omit<StackItem, 'position'>) => onChange(withPositions([...value, { ...item, position: value.length }]))

  function reset() {
    setQ('')
    setActive(0)
    setOpen(false)
    anchor.current?.focus()
  }

  function choose(o: (typeof options)[number]) {
    if (o.kind === 'tech') {
      add({ name: o.tech.name, category: o.tech.category, catalogId: o.tech.id, why: null })
      reset()
    } else {
      // A custom entry needs a category before it is added.
      setCustom({ name: o.name, category: 'Other' })
      setOpen(false)
    }
  }

  return (
    <div>
      {value.length > 0 && (
        <ul ref={list} className="mb-2 flex flex-wrap gap-1.5" aria-label="Selected technologies">
          {value.map((t, i) => (
            <li key={stackKey(t)}>
              <TechChip
                item={t}
                version={baseline.some((b) => stackKey(b) === stackKey(t)) ? 1 : nextVersion}
                onClick={() => setEditing(i)}
                onRemove={() => onChange(withPositions(value.filter((_, j) => j !== i)))}
              />
            </li>
          ))}
        </ul>
      )}
      {editing !== null && value[editing] && (
        <StackChipPopover
          item={value[editing]}
          anchor={list}
          onClose={() => setEditing(null)}
          onSave={(name, why) => {
            const i = editing
            onChange(
              value.map((s, j) =>
                j === i
                  ? name.trim().toLowerCase() === s.name.toLowerCase()
                    ? { ...s, why: why.trim() || null }
                    : { ...s, name: name.trim(), catalogId: null, why: why.trim() || null }
                  : s,
              ),
            )
            setEditing(null)
          }}
        />
      )}
      {custom ? (
        <form
          className="flex flex-wrap items-center gap-2"
          aria-label="Add a custom technology"
          onSubmit={(e) => {
            e.preventDefault()
            add({ name: custom.name, category: custom.category, catalogId: null, why: null })
            setCustom(null)
            reset()
          }}
        >
          <span className="text-[13px] text-foreground">
            Add “<strong>{custom.name}</strong>” as custom in
          </span>
          <select
            aria-label="Category"
            value={custom.category}
            onChange={(e) => setCustom({ ...custom, category: e.target.value })}
            className="field w-auto"
          >
            {TECH_CATEGORIES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
          <button type="submit" className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]">
            Add
          </button>
          <button
            type="button"
            onClick={() => setCustom(null)}
            className="inline-flex min-h-11 items-center rounded-full px-4 text-[13px] text-muted hover:bg-hover md:min-h-0 md:px-3 md:py-1.5 md:text-[12px]"
          >
            Cancel
          </button>
        </form>
      ) : (
        <input
          ref={anchor}
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setActive(0)
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') {
              e.preventDefault()
              setOpen(true)
              setActive(Math.min(idx + 1, options.length - 1))
            } else if (e.key === 'ArrowUp') {
              e.preventDefault()
              setActive(Math.max(idx - 1, 0))
            } else if (e.key === 'Enter') {
              e.preventDefault()
              if (options[idx]) choose(options[idx])
            } else if (e.key === 'Backspace' && !q && value.length) {
              onChange(withPositions(value.slice(0, -1)))
            } else if (e.key === 'Escape' && open) {
              setOpen(false)
            }
          }}
          role="combobox"
          aria-expanded={open}
          aria-label="Add a technology"
          placeholder="Search technologies, or type your own…"
          className="field"
        />
      )}
      <AnchoredPanel anchor={anchor} open={open && !custom && options.length > 0} onClose={() => setOpen(false)}>
        <ul role="listbox" aria-label="Technologies">
          {options.map((o, i) => (
            <li key={o.kind === 'tech' ? o.tech.id : 'add'}>
              <button
                type="button"
                role="option"
                aria-selected={i === idx}
                onMouseDown={(e) => e.preventDefault()}
                onMouseEnter={() => setActive(i)}
                onClick={() => choose(o)}
                className={`flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-left text-[13px] md:h-9 md:min-h-0 ${i === idx ? 'bg-hover' : ''}`}
              >
                {o.kind === 'tech' ? (
                  <>
                    <span className="min-w-0 flex-1 truncate text-foreground">{o.tech.name}</span>
                    <span className="shrink-0 text-[11px] text-subtle">{o.tech.category}</span>
                  </>
                ) : (
                  <>
                    <Plus className="h-3.5 w-3.5 shrink-0 text-brand" />
                    <span className="min-w-0 flex-1 truncate font-medium text-brand">+ Add “{o.name}” as custom</span>
                  </>
                )}
              </button>
            </li>
          ))}
        </ul>
      </AnchoredPanel>
    </div>
  )
}
