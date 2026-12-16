import { Check, ChevronDown, GitBranch, Plus, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AnchoredPanel } from '../../components/AnchoredPanel'
import { ModuleChip, ModuleDot } from '../../components/ModuleChip'
import { depIds } from '../../lib/deps'
import { prettyKey } from '../../lib/format'
import { LANES, type Card, type CardLink, type Module } from '../../types'
import { useApp } from '../../store/app'

const NONE_MODULES: Module[] = []

export function ContextTab({ card }: { card: Card }) {
  return (
    <div className="flex flex-col gap-8">
      <ModuleField card={card} />
      <DependsField card={card} />
      <LinksField card={card} />
    </div>
  )
}

/* ---------- Module ---------- */

function ModuleField({ card }: { card: Card }) {
  const allModules = useApp((s) => s.modules)
  const modules = allModules.filter((m) => m.boardId === card.boardId) ?? NONE_MODULES
  const setModule = useApp((s) => s.setCardModule)
  const addModule = useApp((s) => s.addModule)
  const [open, setOpen] = useState(false)
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState('')
  const anchor = useRef<HTMLButtonElement | null>(null)
  const current = modules.find((m) => m.id === card.moduleId) ?? null

  function close() {
    setOpen(false)
    setCreating(false)
    setName('')
  }

  async function create() {
    const mod = await addModule(card.boardId, name)
    if (mod) await setModule(card.id, mod.id)
    close()
  }

  return (
    <div>
      <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Module</span>
      <button
        ref={anchor}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && open) {
            e.stopPropagation()
            close()
          }
        }}
        className="field text-left"
        style={{ display: 'flex', alignItems: 'center', gap: 8, backgroundImage: 'none', paddingRight: 12 }}
      >
        {current ? <ModuleChip module={current} /> : <span className="text-subtle">No module</span>}
        <ChevronDown className="ml-auto h-4 w-4 shrink-0 text-subtle" />
      </button>
      <p className="mt-1.5 text-[12px] text-subtle">Which part of the plan this card belongs to.</p>

      <AnchoredPanel anchor={anchor} open={open} onClose={close}>
        <div role="listbox" aria-label="Module">
          <ModuleOption
            selected={!current}
            onPick={() => {
              void setModule(card.id, null)
              close()
            }}
          >
            <span className="text-subtle">No module</span>
          </ModuleOption>
          {modules.map((m) => (
            <ModuleOption
              key={m.id}
              selected={m.id === card.moduleId}
              onPick={() => {
                void setModule(card.id, m.id)
                close()
              }}
            >
              <ModuleDot module={m} />
              <span className="truncate">{m.name}</span>
            </ModuleOption>
          ))}
        </div>
        <div className="mt-1 border-t border-line pt-1">
          {creating ? (
            <form
              className="flex gap-1.5 p-1"
              onSubmit={(e) => {
                e.preventDefault()
                void create()
              }}
            >
              <input
                autoFocus
                value={name}
                onChange={(e) => setName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Escape') {
                    e.stopPropagation()
                    close()
                  }
                }}
                maxLength={32}
                placeholder="Module name"
                aria-label="New module name"
                className="field"
              />
              <button type="submit" disabled={!name.trim()} className="field-btn disabled:opacity-50" aria-label="Create module">
                <Check className="h-3.5 w-3.5" />
              </button>
            </form>
          ) : (
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-[13px] font-medium text-brand hover:bg-hover md:h-9 md:min-h-0"
            >
              <Plus className="h-3.5 w-3.5" /> Create module
            </button>
          )}
        </div>
      </AnchoredPanel>
    </div>
  )
}

function ModuleOption({
  selected,
  onPick,
  children,
}: {
  selected: boolean
  onPick: () => void
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      role="option"
      aria-selected={selected}
      onClick={onPick}
      className="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-left text-[13px] text-foreground hover:bg-hover md:h-9 md:min-h-0"
    >
      {children}
      {selected && <Check className="ml-auto h-3.5 w-3.5 shrink-0 text-brand" />}
    </button>
  )
}

/* ---------- Depends on ---------- */

function DependsField({ card }: { card: Card }) {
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

/* ---------- Links ---------- */

function validUrl(v: string) {
  try {
    const u = new URL(v)
    return u.protocol === 'http:' || u.protocol === 'https:'
  } catch {
    return false
  }
}

function LinksField({ card }: { card: Card }) {
  const patch = useApp((s) => s.patchCard)
  const [label, setLabel] = useState('')
  const [url, setUrl] = useState('')
  const [error, setError] = useState<string | null>(null)

  function submit() {
    const u = url.trim()
    if (!u) return
    if (!validUrl(u)) {
      setError('Enter a full link starting with http:// or https://')
      return
    }
    const link: CardLink = { id: crypto.randomUUID().slice(0, 8), label: label.trim() || new URL(u).hostname, url: u }
    void patch(card.id, { links: [...card.links, link] })
    setLabel('')
    setUrl('')
    setError(null)
  }

  return (
    <div>
      <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Links</span>
      <div className="rows">
        {card.branch && (
          <div className="row items-start gap-3 py-3">
            <GitBranch className="mt-0.5 h-4 w-4 shrink-0 text-subtle" />
            <span className="min-w-0 flex-1 break-all font-mono text-[12px] leading-relaxed text-foreground">{card.branch}</span>
            <span className="shrink-0 rounded-full border border-line bg-bubble px-2 py-0.5 text-[11px] font-medium text-muted">
              branch
            </span>
          </div>
        )}
        {card.links.length === 0 && !card.branch && <div className="row text-subtle">No links yet.</div>}
        {card.links.map((l) => (
          <div key={l.id} className="row items-start gap-3 py-3">
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-medium text-foreground">{l.label}</p>
              <a
                href={/^(https?:|mailto:)/i.test(l.url) ? l.url : undefined}
                target="_blank"
                rel="noreferrer"
                className="mt-0.5 block break-all text-[12px] leading-relaxed text-brand underline"
              >
                {l.url}
              </a>
            </div>
            <button
              type="button"
              aria-label={`Remove link ${l.label}`}
              className="row-x"
              onClick={() => void patch(card.id, { links: card.links.filter((x) => x.id !== l.id) })}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
      <form
        className="mt-4 flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="Label"
          aria-label="Link label"
          maxLength={40}
          className="field sm:w-[140px] sm:shrink-0 sm:flex-none"
        />
        <input
          value={url}
          onChange={(e) => {
            setUrl(e.target.value)
            setError(null)
          }}
          placeholder="https://…"
          aria-label="Link URL"
          inputMode="url"
          className="field"
          aria-invalid={Boolean(error)}
        />
        <button type="submit" className="field-btn" aria-label="Add link">
          <Plus className="h-3.5 w-3.5" />
        </button>
      </form>
      {error && (
        <p role="alert" className="mt-1.5 text-[12px] font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
