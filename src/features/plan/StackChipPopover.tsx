import { useState, type RefObject } from 'react'
import { AnchoredPanel } from '../../components/AnchoredPanel'
import type { StackItem } from '../../types'

/** Edit one stack item: its name and the one-line "why". */
export function StackChipPopover({
  item,
  anchor,
  onSave,
  onClose,
  saveLabel = 'Save',
  note,
}: {
  item: StackItem
  anchor: RefObject<HTMLElement | null>
  onSave: (name: string, why: string) => void | Promise<void>
  onClose: () => void
  saveLabel?: string
  note?: string
}) {
  const [name, setName] = useState(item.name)
  const [why, setWhy] = useState(item.why ?? '')
  const valid = name.trim().length > 0
  return (
    <AnchoredPanel anchor={anchor} open onClose={onClose}>
      <form
        className="space-y-2.5 p-3"
        aria-label={`Edit ${item.name}`}
        onSubmit={(e) => {
          e.preventDefault()
          if (valid) void onSave(name, why)
        }}
        onKeyDown={(e) => e.key === 'Escape' && onClose()}
      >
        <label className="block">
          <span className="mb-1 block text-[11px] font-medium text-muted">Name</span>
          <input autoFocus value={name} onChange={(e) => setName(e.target.value)} maxLength={40} className="field" />
        </label>
        <label className="block">
          <span className="mb-1 block text-[11px] font-medium text-muted">Why</span>
          <input
            value={why}
            onChange={(e) => setWhy(e.target.value)}
            maxLength={140}
            placeholder="One line on why this is in the stack"
            className="field"
          />
        </label>
        {note && <p className="text-[11px] text-subtle">{note}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="inline-flex min-h-11 items-center rounded-full px-4 text-[13px] text-muted hover:bg-hover md:min-h-0 md:px-3 md:py-1.5 md:text-[12px]">
            Cancel
          </button>
          <button
            type="submit"
            disabled={!valid}
            className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg disabled:opacity-40 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
          >
            {saveLabel}
          </button>
        </div>
      </form>
    </AnchoredPanel>
  )
}
