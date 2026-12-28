import { X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AnchoredPanel } from '../../components/AnchoredPanel'
import { depIds } from '../../lib/deps'
import { prettyKey } from '../../lib/format'
import { LANES, type Card } from '../../types'
import { useApp } from '../../store/app'

export function DependsField({ card }: { card: Card }) {
  const cards = useApp((s) => s.cards)
  const deps = useApp((s) => s.dependencies)
  const add = useApp((s) => s.addCardDependency)
  const remove = useApp((s) => s.removeCardDependency)
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const anchor = useRef<HTMLInputElement | null>(null)

  const chosen = depIds(deps, card.id)
    .map((id) => cards.find((c) => c.id === id))
    .filter((c): c is Card => Boolean(c))
  const needle = q.trim().toLowerCase().replace(/^([a-z]+)(\d)/, '$1-$2')
  const matchesKey = (c: Card) => c.key.toLowerCase().includes(needle) || prettyKey(c.key).toLowerCase().includes(needle)
  const results = cards
    .filter((c) => c.boardId === card.boardId && c.id !== card.id && !chosen.some((x) => x.id === c.id))
    .filter((c) => !needle || matchesKey(c) || c.title.toLowerCase().includes(needle))
    .slice(0, 30)
  const idx = Math.min(active, Math.max(results.length - 1, 0))

  async function pick(target: Card) {
    const err = await add(card.id, target.id)
    setError(err)
    setOpen(false)
    if (!err) {
      setQ('')
      setActive(0)
    }
  }

  function openCard(id: string) {
    params.set('card', id)
    setParams(params)
  }

  return (
    <div>
      <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Depends on</span>
      {chosen.length === 0 ? (
        <p className="mb-3 text-[13px] leading-relaxed text-subtle">Nothing. Can start any time.</p>
      ) : (
        <ul className="mb-3 flex flex-col gap-2">
          {chosen.map((c) => (
            <li
              key={c.id}
              className="flex min-w-0 items-center gap-1 rounded-[12px] border border-line bg-panel pr-1 pl-1 text-[13px]"
            >
              <button
                type="button"
                onClick={() => openCard(c.id)}
                title={`Open ${prettyKey(c.key)} · ${LANES.find((l) => l.id === c.laneId)?.name}`}
                className="inline-flex min-w-0 flex-1 items-center gap-2 rounded-[10px] px-2.5 py-2.5 text-left hover:bg-hover"
              >
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: `var(--lane-${c.laneId})` }} />
                <span className="shrink-0 font-mono text-[11px] text-subtle">{prettyKey(c.key)}</span>
                <span className="min-w-0 flex-1 truncate text-foreground">{c.title}</span>
                <span className="hidden shrink-0 text-[11px] text-subtle sm:inline">
                  {LANES.find((l) => l.id === c.laneId)?.name}
                </span>
              </button>
              <button
                type="button"
                aria-label={`Remove dependency ${prettyKey(c.key)}`}
                onClick={() => {
                  setError(null)
                  void remove(card.id, c.id)
                }}
                className="grid h-6 w-6 shrink-0 place-items-center rounded-full text-subtle hover:bg-line hover:text-foreground"
              >
                <X className="h-3 w-3" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <input
        ref={anchor}
        value={q}
        onChange={(e) => {
          setQ(e.target.value)
          setActive(0)
          setError(null)
          setOpen(true)
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault()
            setOpen(true)
            setActive(Math.min(idx + 1, results.length - 1))
          } else if (e.key === 'ArrowUp') {
            e.preventDefault()
            setActive(Math.max(idx - 1, 0))
          } else if (e.key === 'Enter') {
            e.preventDefault()
            if (results[idx]) void pick(results[idx])
          } else if (e.key === 'Escape' && open) {
            e.stopPropagation()
            setOpen(false)
          }
        }}
        role="combobox"
        aria-expanded={open}
        aria-label="Search cards to depend on"
        placeholder="Search by ID or title, e.g. SL-12"
        className="field"
      />
      {error && (
        <p role="alert" className="mt-1.5 text-[12px] font-medium text-danger">
          {error}
        </p>
      )}

      <AnchoredPanel anchor={anchor} open={open} onClose={() => setOpen(false)}>
        {results.length === 0 ? (
          <p className="px-2.5 py-3 text-[13px] text-subtle">No matching cards on this board.</p>
        ) : (
          <ul role="listbox" aria-label="Cards">
            {results.map((c, i) => (
              <li key={c.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={i === idx}
                  onMouseDown={(e) => e.preventDefault()}
                  onMouseEnter={() => setActive(i)}
                  onClick={() => void pick(c)}
                  className={`flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-left text-[13px] md:h-9 md:min-h-0 ${
                    i === idx ? 'bg-hover' : ''
                  }`}
                >
                  <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: `var(--lane-${c.laneId})` }} />
                  <span className="w-12 shrink-0 font-mono text-[11px] text-subtle">{prettyKey(c.key)}</span>
                  <span className="min-w-0 flex-1 truncate text-foreground">{c.title}</span>
                  <span className="shrink-0 text-[11px] text-subtle">{LANES.find((l) => l.id === c.laneId)?.name}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </AnchoredPanel>
    </div>
  )
}
