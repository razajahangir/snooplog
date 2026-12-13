import { versionColor } from '../lib/versions'

export function VersionChip({ version, className = '' }: { version: number; className?: string }) {
  const c = versionColor(version)
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full border px-2 py-[1px] font-mono text-[11px] font-semibold ${className}`}
      style={{ background: c.bg, color: c.fg, borderColor: c.bar }}
      title={version === 1 ? 'Version 1 · original plan' : `Version ${version}`}
    >
      v{version}
    </span>
  )
}
