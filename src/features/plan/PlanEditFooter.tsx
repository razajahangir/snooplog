import { VersionChip } from '../../components/VersionChip'

export function PlanEditFooter({
  first,
  hint,
  canSave,
  changed,
  nextVersion,
  onHint,
  onCancel,
  onSave,
}: {
  first: boolean
  hint: string
  canSave: boolean
  changed: boolean
  nextVersion: number
  onHint: (hint: string) => void
  onCancel: () => void
  onSave: () => void
}) {
  return (
    <div className="flex flex-col items-stretch gap-3 rounded-b-[15px] border-t border-line bg-panel px-4 py-3 sm:flex-row sm:flex-wrap sm:items-end sm:px-5">
      <label className="min-w-0 flex-1 sm:min-w-[220px]">
        <span className="mb-1.5 block text-[12px] font-medium text-muted">{first ? 'Label' : 'What changed?'}</span>
        <input
          value={hint}
          onChange={(e) => onHint(e.target.value)}
          maxLength={60}
          placeholder="e.g. Added billing rules"
          className="field"
        />
      </label>
      <div className="flex items-center gap-2">
        {!first && (
          <button
            type="button"
            onClick={onCancel}
            className="h-11 flex-1 rounded-full border border-line bg-surface px-4 text-[13px] text-muted hover:bg-hover sm:flex-none md:h-9"
          >
            Cancel
          </button>
        )}
        <button
          type="button"
          disabled={!canSave}
          onClick={onSave}
          className="inline-flex h-11 flex-1 items-center justify-center gap-2 rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-60 sm:flex-none md:h-9"
        >
          Save as <VersionChip version={nextVersion} className="bg-surface" />
        </button>
      </div>
      <p className="w-full text-[12px] text-subtle">
        {!first && !changed
          ? 'Change the plan or its stack to save a new version.'
          : !first && !hint.trim()
            ? 'Say what changed to save.'
            : 'Ctrl/⌘ + Enter saves.'}
      </p>
    </div>
  )
}
