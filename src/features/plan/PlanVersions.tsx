import { VersionChip } from '../../components/VersionChip'
import { relativeTime } from '../../lib/time'
import { versionColor, type VersionView } from '../../lib/versions'
import type { Actor } from '../../types'

export function PlanVersions({
  views,
  actors,
  latestVersion,
  spotlight,
  asOf,
  dimmed,
  onSpotlight,
  onAsOf,
  onShowPlan,
}: {
  views: VersionView[]
  actors: Actor[]
  latestVersion: number | undefined
  spotlight: number | null
  asOf: number | null
  dimmed: boolean
  onSpotlight: (version: number | null) => void
  onAsOf: (version: number | null) => void
  onShowPlan: () => void
}) {
  return (
    <aside
      className={`order-first min-w-0 lg:sticky lg:top-0 lg:order-last lg:self-start ${dimmed ? 'pointer-events-none opacity-60' : ''}`}
      aria-label="Plan versions"
    >
      <div className="rounded-[16px] border border-line bg-surface p-2">
        <div className="flex items-center justify-between px-2.5 pt-1.5 pb-2">
          <p className="text-[12px] font-semibold text-foreground">Versions</p>
          {spotlight !== null && (
            <button
              type="button"
              onClick={() => onSpotlight(null)}
              className="inline-flex min-h-11 items-center text-[13px] text-muted hover:text-foreground md:min-h-0 md:text-[12px]"
            >
              Show all
            </button>
          )}
        </div>
        <ul className="flex gap-1.5 overflow-x-auto lg:block lg:space-y-1 lg:overflow-visible">
          {[...views].reverse().map((v) => {
            const c = versionColor(v.version)
            const on = spotlight === v.version
            const author = actors.find((a) => a.id === v.authorId)
            const isLatest = v.version === latestVersion
            return (
              <li key={v.version} className="shrink-0">
                <button
                  type="button"
                  aria-pressed={on}
                  onClick={() => {
                    onSpotlight(on ? null : v.version)
                    if (!on && asOf !== null && asOf < v.version) onAsOf(null)
                    onShowPlan()
                  }}
                  className={`flex min-h-11 w-[200px] items-start gap-2.5 rounded-[10px] border border-l-[4px] px-2.5 py-2.5 text-left transition-colors lg:w-full md:min-h-0 md:py-2 ${
                    on ? 'border-foreground bg-hover' : 'border-transparent hover:bg-hover'
                  }`}
                  style={{ borderLeftColor: c.bar }}
                >
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      <VersionChip version={v.version} />
                      <span className="truncate text-[11px] text-subtle">
                        {v.version === 1 ? 'Original' : isLatest ? 'Latest' : ''}
                      </span>
                      <span className="ml-auto font-mono text-[11px]" style={{ color: c.fg }}>
                        +{v.added}
                        {v.removed > 0 && <span className="text-danger"> −{v.removed}</span>}
                      </span>
                    </span>
                    <span className="mt-1 block truncate text-[13px] font-medium text-foreground">{v.hint}</span>
                    <span className="block truncate text-[11px] text-subtle">
                      {author?.name} · {relativeTime(v.createdAt)}
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      </div>
    </aside>
  )
}
