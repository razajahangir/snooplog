import { relativeTime } from '../../lib/time'
import type { Actor, ApiKey, Label } from '../../types'
import { useApp } from '../../store/app'

export function KeyList({
  keys,
  boardLabels,
  actors,
}: {
  keys: ApiKey[]
  boardLabels: Label[]
  actors: Actor[]
}) {
  const revokeApiKey = useApp((s) => s.revokeApiKey)

  if (keys.length === 0) {
    return (
      <p className="rounded-[12px] border border-dashed border-line px-3 py-4 text-center text-[12px] text-subtle">
        No keys yet. Create one for each agent you connect.
      </p>
    )
  }

  return (
    <ul className="space-y-3 md:space-y-0 md:overflow-hidden md:rounded-[10px] md:border md:border-line" aria-label="API keys">
      {keys.map((k) => {
        const scope = k.allLabels
          ? 'All labels'
          : k.labelIds.map((id) => boardLabels.find((l) => l.id === id)?.name ?? id).join(', ') || 'No labels'
        const agent = actors.find((a) => a.id === k.actorId)
        return (
          <li
            key={k.id}
            className={`flex flex-col gap-3 rounded-[14px] border border-line bg-panel p-3 md:flex-row md:items-center md:gap-4 md:rounded-none md:border-0 md:border-b md:bg-transparent md:px-3 md:py-2.5 md:last:border-b-0 ${k.revokedAt ? 'opacity-60' : ''}`}
          >
            <div className="flex min-w-0 flex-1 items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 text-[14px] font-medium text-foreground md:text-[13px]">
                  <span className="truncate">{k.name}</span>
                  {k.revokedAt && (
                    <span className="rounded-full bg-bubble px-2 py-0.5 text-[11px] font-normal text-muted">Revoked</span>
                  )}
                </p>
                <p className="mt-1 break-all font-mono text-[12px] leading-relaxed text-subtle md:mt-0.5 md:text-[11px]">
                  sl_live_••••{k.last4}
                </p>
                {agent && agent.name !== k.name && <p className="mt-1 text-[12px] text-muted">{agent.name}</p>}
              </div>
              {!k.revokedAt && (
                <button
                  type="button"
                  aria-label={`Revoke ${k.name}`}
                  onClick={() => void revokeApiKey(k.id)}
                  className="inline-flex min-h-11 shrink-0 items-center rounded-full border border-line px-3.5 text-[13px] text-danger hover:bg-hover md:hidden"
                >
                  Revoke
                </button>
              )}
            </div>
            <dl className="grid grid-cols-1 gap-2 border-t border-line pt-2 md:contents md:border-0 md:pt-0">
              <div className="md:w-auto md:min-w-[9.5rem]">
                <dt className="text-[11px] font-semibold tracking-wide text-subtle uppercase">Scope</dt>
                <dd className="mt-1 text-[13px] leading-snug text-foreground md:mt-0.5 md:text-[12px] md:text-muted" title={scope}>
                  {scope}
                </dd>
              </div>
              <div className="md:w-auto md:min-w-[6.5rem]">
                <dt className="text-[11px] font-semibold tracking-wide text-subtle uppercase">Last used</dt>
                <dd className="mt-1 text-[13px] text-foreground md:mt-0.5 md:text-[12px] md:text-muted">
                  {k.lastUsedAt ? relativeTime(k.lastUsedAt) : 'Never used'}
                </dd>
              </div>
            </dl>
            {!k.revokedAt && (
              <button
                type="button"
                aria-label={`Revoke ${k.name}`}
                onClick={() => void revokeApiKey(k.id)}
                className="hidden min-h-8 items-center rounded-full border border-line px-3 py-1 text-[12px] text-danger hover:bg-hover md:inline-flex"
              >
                Revoke
              </button>
            )}
          </li>
        )
      })}
    </ul>
  )
}
