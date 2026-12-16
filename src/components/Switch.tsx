export function Switch({
  checked,
  onChange,
  label,
}: {
  checked: boolean
  onChange: (next: boolean) => void
  label: string
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-11 w-14 shrink-0 cursor-pointer items-center rounded-full border border-line transition-colors md:h-6 md:w-10 ${
        checked ? 'bg-brand' : 'bg-bubble'
      }`}
    >
      <span
        className={`h-6 w-6 rounded-full bg-surface transition-transform md:h-4 md:w-4 ${
          checked ? 'translate-x-7 md:translate-x-5' : 'translate-x-1'
        }`}
      />
    </button>
  )
}
