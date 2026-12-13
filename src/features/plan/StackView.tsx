import { useRef, useState } from 'react'
import { TechChip } from '../../components/TechChip'
import { stackKey } from '../../lib/versions'
import { useApp } from '../../store/app'
import type { StackItem } from '../../types'
import { StackChipPopover } from './StackChipPopover'

/** The stack of the version being read. On the latest version a chip opens a popover; saving makes a new plan version. */
export function StackView({
  boardId,
  items,
  editable,
  origins,
  tint,
  spotlight,
}: {
  boardId: string
  items: StackItem[]
  editable: boolean
  origins: Record<string, number>
  tint: boolean
  spotlight: number | null
}) {
  const editStackItem = useApp((s) => s.editStackItem)
  const toast = useApp((s) => s.toast)
  const [editing, setEditing] = useState<StackItem | null>(null)
  const list = useRef<HTMLUListElement | null>(null)
  return (
    <>
      <ul ref={list} className="flex flex-wrap gap-1.5">
        {items.map((t) => (
          <li key={stackKey(t)}>
            <TechChip
              item={t}
              version={tint ? (origins[stackKey(t)] ?? 1) : 1}
              dim={spotlight !== null && (origins[stackKey(t)] ?? 1) !== spotlight}
              onClick={editable ? () => setEditing(t) : undefined}
            />
          </li>
        ))}
      </ul>
      {editing && (
        <StackChipPopover
          item={editing}
          anchor={list}
          saveLabel="Save as new version"
          note="Saving creates a new plan version."
          onClose={() => setEditing(null)}
          onSave={async (name, why) => {
            const saved = await editStackItem(boardId, editing, name, why)
            setEditing(null)
            if (saved) toast('Saved a new plan version')
          }}
        />
      )}
    </>
  )
}
