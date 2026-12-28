import { Check, ChevronDown, Plus } from 'lucide-react'
import { useRef, useState } from 'react'
import { AnchoredPanel } from '../../components/AnchoredPanel'
import { ModuleChip, ModuleDot } from '../../components/ModuleChip'
import type { Card, Module } from '../../types'
import { useApp } from '../../store/app'

const NONE_MODULES: Module[] = []

export function ModuleField({ card }: { card: Card }) {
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
