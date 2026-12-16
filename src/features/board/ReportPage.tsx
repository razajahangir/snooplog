import { useParams, useSearchParams } from 'react-router-dom'
import { CardDrawer } from '../card/CardDrawer'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { ModuleChip } from '../../components/ModuleChip'
import { LANES, MODULE_COLORS } from '../../types'
import { useApp } from '../../store/app'

export function ReportPage() {
  const { boardId = '' } = useParams()
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const cards = useApp((s) => s.cards).filter((c) => c.boardId === boardId)
  const comments = useApp((s) => s.comments)
  const allModules = useApp((s) => s.modules)
  const events = useApp((s) => s.events).filter((e) => e.boardId === boardId)
  const actors = useApp((s) => s.actors)
  const [params, setParams] = useSearchParams()
  const open = params.get('card')

  const boardModules = allModules.filter((m) => m.boardId === boardId).sort((a, b) => a.order - b.order)
  const unassigned = cards.filter((c) => !c.moduleId || !boardModules.some((m) => m.id === c.moduleId))
  const done = cards.filter((c) => c.laneId === 'done')
  const decisions = events.filter((e) => e.type === 'decision')
  const openBlockers = comments.filter(
    (c) => c.kind === 'blocker' && !c.resolvedAt && cards.some((card) => card.id === c.cardId && card.laneId !== 'done'),
  ).length

  return (
    <div className="mx-auto max-w-4xl space-y-6 pb-16">
      <div>
        <h1 className="page-title">Project report</h1>
        <p className="mt-1 text-[13px] text-muted">
          Progress, modules, and recorded decisions for {board?.name ?? 'this board'}.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-[16px] border border-line bg-surface p-4">
          <p className="stat text-[28px]">
            {done.length}
            <span className="text-[16px] text-subtle">/{cards.length}</span>
          </p>
          <p className="mt-0.5 text-[12px] text-muted">Completed cards</p>
        </div>
        <div className="rounded-[16px] border border-line bg-surface p-4">
          <p className="stat text-[28px]">{decisions.length}</p>
          <p className="mt-0.5 text-[12px] text-muted">Decisions logged</p>
        </div>
        <div className="rounded-[16px] border border-line bg-surface p-4">
          <p className="stat text-[28px]">{openBlockers}</p>
          <p className="mt-0.5 text-[12px] text-muted">Open blocker{openBlockers === 1 ? '' : 's'}</p>
        </div>
      </div>

      {cards.length > 0 && (
        <section className="rounded-[16px] border border-line bg-surface p-4">
          <div className="mb-2.5 flex items-center justify-between text-[12px]">
            <span className="font-medium text-foreground">Lane distribution</span>
            <span className="font-mono text-[11px] text-subtle">
              {Math.round((done.length / cards.length) * 100)}% complete
            </span>
          </div>
          <div className="flex h-2.5 overflow-hidden rounded-full bg-bubble">
            {LANES.map((l) => {
              const count = cards.filter((c) => c.laneId === l.id).length
              if (!count) return null
              return (
                <div
                  key={l.id}
                  style={{ width: `${(count / cards.length) * 100}%`, background: `var(--lane-${l.id})` }}
                  title={`${l.name}: ${count}`}
                />
              )
            })}
          </div>
          <div className="mt-2.5 flex flex-wrap gap-3 text-[11px] text-muted">
            {LANES.map((l) => (
              <span key={l.id} className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full" style={{ background: `var(--lane-${l.id})` }} />
                {l.name} <span className="font-mono text-subtle">{cards.filter((c) => c.laneId === l.id).length}</span>
              </span>
            ))}
          </div>
        </section>
      )}

      {cards.length > 0 && (
        <section className="rounded-[16px] border border-line bg-surface p-4">
          <div className="mb-3 flex items-center justify-between text-[12px]">
            <span className="font-medium text-foreground">Progress by module</span>
            <span className="text-subtle">done / total cards</span>
          </div>
          <ul className="space-y-3">
            {[
              ...boardModules.map((m) => ({ key: m.id, module: m, list: cards.filter((c) => c.moduleId === m.id) })),
              ...(unassigned.length ? [{ key: 'none', module: null, list: unassigned }] : []),
            ].map(({ key, module, list }) => {
              const d = list.filter((c) => c.laneId === 'done').length
              return (
                <li key={key} className="flex flex-col gap-1.5 sm:grid sm:grid-cols-[minmax(0,1fr)_56px] sm:items-center sm:gap-3 lg:grid-cols-[150px_minmax(0,1fr)_56px]">
                  {module ? (
                    <ModuleChip module={module} className="justify-self-start" />
                  ) : (
                    <span className="text-[12px] text-subtle">No module</span>
                  )}
                  <div className="h-2 overflow-hidden rounded-full bg-bubble" role="img" aria-label={`${d} of ${list.length} done`}>
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: list.length ? `${(d / list.length) * 100}%` : '0%',
                        background: module ? MODULE_COLORS[module.color] : 'var(--subtle)',
                      }}
                    />
                  </div>
                  <span className="text-right font-mono text-[12px] text-muted">
                    {d}/{list.length}
                  </span>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section>
          <h2 className="mb-3 font-serif text-[20px] leading-tight font-medium">Decision log</h2>
          <ul className="space-y-2.5">
            {decisions.map((e) => {
              const card = cards.find((c) => c.id === e.cardId)
              const who = actors.find((a) => a.id === e.actorId)
              return (
                <li key={e.id}>
                  <button
                    type="button"
                    onClick={() => {
                      if (e.cardId) setParams({ card: e.cardId })
                    }}
                    className="w-full rounded-[14px] border border-line bg-surface p-3.5 text-left transition-colors hover:bg-hover"
                  >
                    <div className="mb-1 flex items-center gap-2 text-[11px] text-subtle">
                      {card && <span className="font-mono">{prettyKey(card.key)}</span>}
                      <span>·</span>
                      <span className="text-muted">{who?.name}</span>
                      <span className="ml-auto font-mono">{relativeTime(e.at)}</span>
                    </div>
                    <p className="text-[13px] font-medium break-words text-foreground">{e.summary}</p>
                    {e.reason && (
                      <p className="mt-1.5 rounded-[8px] bg-bubble px-2.5 py-1.5 text-[12px] text-muted">
                        <span className="font-medium text-foreground">Why: </span>
                        {e.reason}
                      </p>
                    )}
                  </button>
                </li>
              )
            })}
          </ul>
        </section>

        <section>
          <h2 className="mb-3 font-serif text-[20px] leading-tight font-medium">Recent timeline</h2>
          <ol className="ml-1.5 border-l border-line pl-5">
            {events.slice(0, 10).map((e) => {
              const who = actors.find((a) => a.id === e.actorId)
              return (
                <li key={e.id} className="relative mb-3">
                  <span
                    className="absolute top-1.5 -left-[25px] h-2 w-2 rounded-full ring-2 ring-background"
                    style={{
                      background:
                        e.type === 'blocker'
                          ? 'var(--danger)'
                          : e.type === 'decision'
                            ? 'var(--foreground)'
                            : who?.kind === 'agent'
                              ? 'var(--brand)'
                              : 'var(--lane-backlog)',
                    }}
                  />
                  <button
                    type="button"
                    onClick={() => {
                      if (e.cardId) setParams({ card: e.cardId })
                    }}
                    className="min-h-11 w-full rounded-[10px] px-2 py-2 text-left text-[13px] leading-snug break-words transition-colors hover:bg-hover"
                  >
                    <span className="font-medium text-foreground">{who?.name}</span>{' '}
                    <span className="text-muted">{e.summary}</span>
                    <span className="ml-2 font-mono text-[11px] text-subtle">{relativeTime(e.at)}</span>
                  </button>
                </li>
              )
            })}
          </ol>
        </section>
      </div>

      <CardDrawer
        cardId={open}
        onClose={() => {
          params.delete('card')
          setParams(params)
        }}
      />
    </div>
  )
}
