import { AlertTriangle, Pencil, Plus } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ErrorBoundary } from '../../components/ErrorBoundary'
import { Switch } from '../../components/Switch'
import { VersionChip } from '../../components/VersionChip'
import { orphanedCards } from '../../lib/planSections'
import { prettyKey } from '../../lib/format'
import { relativeTime } from '../../lib/time'
import { buildVersionViews, sameStack, stackOrigins, versionColor } from '../../lib/versions'
import { useApp } from '../../store/app'
import type { StackItem } from '../../types'
import { LazyEditor } from './LazyEditor'
import { PlanDoc } from './PlanDoc'
import { StackPicker } from './StackPicker'
import { StackView } from './StackView'

import('./LiveEditor').then((m) => ({ default: m.LiveEditor }))

const TEMPLATE = `# Project name

One sentence on what this is and who it is for.

## Goals
- 

## Rules
- 
`

export function PlanPage() {
  const { boardId = '' } = useParams()
  const plan = useApp((s) => s.plans[boardId])
  const actors = useApp((s) => s.actors)
  const savePlan = useApp((s) => s.savePlan)
  const allCards = useApp((s) => s.cards)
  const toast = useApp((s) => s.toast)
  const versions = plan?.versions
  const views = useMemo(() => buildVersionViews(versions ?? []), [versions])
  const latest = views.at(-1)
  const [asOf, setAsOf] = useState<number | null>(null)
  const [spotlight, setSpotlight] = useState<number | null>(null)
  const [highlight, setHighlight] = useState(true)
  const [editing, setEditing] = useState(false)
  const [draftState, setDraft] = useState<string | null>(null)
  const [hintState, setHint] = useState<string | null>(null)
  const [stackState, setStack] = useState<StackItem[] | null>(null)
  const [editSession, setEditSession] = useState(0)

  const first = !latest
  const isEditing = editing || first
  const shown = views.find((v) => v.version === (asOf ?? latest?.version)) ?? latest
  const shownStack = versions?.find((v) => v.version === shown?.version)?.stack ?? []
  const origins = useMemo(() => stackOrigins(versions ?? [], shown?.version ?? 0), [versions, shown?.version])
  const orphans = latest ? orphanedCards(allCards.filter((c) => c.boardId === boardId), versions?.at(-1)?.markdown ?? '') : []
  const nextVersion = (latest?.version ?? 0) + 1
  const baseMarkdown = versions?.at(-1)?.markdown ?? ''
  const baseStack = versions?.at(-1)?.stack ?? []
  const draft = draftState ?? (first ? TEMPLATE : baseMarkdown)
  const hint = hintState ?? (first ? 'Original' : '')
  const stack = stackState ?? baseStack
  const textChanged = draft.trim() !== baseMarkdown.trim() && draft.trim() !== (first ? TEMPLATE.trim() : '\u0000')
  const stackChanged = !sameStack(stack, baseStack)
  const changed = textChanged || stackChanged
  const canSave = draft.trim().length > 0 && changed && (first || hint.trim().length > 0)
  const viewingLatest = (asOf ?? latest?.version) === latest?.version

  function startEdit() {
    setDraft(null)
    setHint(null)
    setStack(null)
    setSpotlight(null)
    setAsOf(null)
    setEditSession((n) => n + 1)
    setEditing(true)
  }

  function close() {
    setEditing(false)
    setDraft(null)
    setHint(null)
    setStack(null)
  }

  async function save() {
    if (!canSave) return
    const v = await savePlan(boardId, draft.trim() + '\n', hint.trim() || 'Original', stack)
    close()
    toast(`Saved plan v${v}`)
  }

  const rail = (
    <aside
      className={`order-first min-w-0 lg:sticky lg:top-0 lg:order-last lg:self-start ${isEditing ? 'pointer-events-none opacity-60' : ''}`}
      aria-label="Plan versions"
    >
      <div className="rounded-[16px] border border-line bg-surface p-2">
        <div className="flex items-center justify-between px-2.5 pt-1.5 pb-2">
          <p className="text-[12px] font-semibold text-foreground">Versions</p>
          {spotlight !== null && (
            <button
              type="button"
              onClick={() => setSpotlight(null)}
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
            const isLatest = v.version === latest?.version
            return (
              <li key={v.version} className="shrink-0">
                <button
                  type="button"
                  aria-pressed={on}
                  onClick={() => {
                    setSpotlight(on ? null : v.version)
                    if (!on && asOf !== null && asOf < v.version) setAsOf(null)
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
        <p className="hidden px-2.5 pt-2 pb-1.5 text-[11px] leading-snug text-subtle lg:block">
          Click a version to spotlight only what it added.
        </p>
      </div>
    </aside>
  )

  const editFooter = (
    <div className="flex flex-col items-stretch gap-3 rounded-b-[15px] border-t border-line bg-panel px-4 py-3 sm:flex-row sm:flex-wrap sm:items-end sm:px-5">
      <label className="min-w-0 flex-1 sm:min-w-[220px]">
        <span className="mb-1.5 block text-[12px] font-medium text-muted">{first ? 'Label' : 'What changed?'}</span>
        <input
          value={hint}
          onChange={(e) => setHint(e.target.value)}
          maxLength={60}
          placeholder="e.g. Added billing rules"
          className="field"
        />
      </label>
      <div className="flex items-center gap-2">
        {!first && (
          <button
            type="button"
            onClick={close}
            className="h-11 flex-1 rounded-full border border-line bg-surface px-4 text-[13px] text-muted hover:bg-hover sm:flex-none md:h-9"
          >
            Cancel
          </button>
        )}
        <button
          type="button"
          disabled={!canSave}
          onClick={() => void save()}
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

  return (
    <div className="mx-auto max-w-6xl pb-16">
      <h1 className="page-title">Plan</h1>
      {orphans.length > 0 && (
        <div role="alert" className="mt-3 rounded-[12px] border border-danger bg-surface px-3.5 py-2.5 text-[13px]">
          <p className="flex items-center gap-2 font-medium text-foreground">
            <AlertTriangle className="h-4 w-4 shrink-0 text-danger" />
            {orphans.length} {orphans.length === 1 ? 'card points' : 'cards point'} at a plan section that is gone
          </p>
          <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
            {orphans.map((c) => (
              <li key={c.id}>
                <Link to={`/b/${boardId}?card=${c.id}`} className="text-brand hover:underline">
                  <span className="font-mono text-[12px]">{prettyKey(c.key)}</span> {c.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
      {first && (
        <p className="mt-1 text-[13px] text-muted">
          Everything starts here. Write the plan once; your agent improves it, and every change is kept as a new
          version.
        </p>
      )}

      <div className={first ? 'mt-4' : 'mt-4 grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_280px]'}>
        <div className="min-w-0">
          {!isEditing && (
            <div className="mb-2.5 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-4 sm:gap-y-2">
              <label className="flex min-w-0 flex-col gap-1.5 text-[13px] text-muted sm:flex-row sm:items-center sm:gap-2">
                Show plan as of
                <select
                  value={asOf ?? ''}
                  onChange={(e) => {
                    setAsOf(e.target.value ? Number(e.target.value) : null)
                    setSpotlight(null)
                  }}
                  className="field field-pill"
                  aria-label="Show plan as of version"
                >
                  <option value="">v{latest?.version} · latest</option>
                  {[...views]
                    .reverse()
                    .slice(1)
                    .map((v) => (
                      <option key={v.version} value={v.version}>
                        v{v.version} · {v.hint}
                      </option>
                    ))}
                </select>
              </label>
              <label className="flex items-center justify-between gap-2 text-[13px] text-muted sm:ml-auto">
                Colour by version
                <Switch checked={highlight} onChange={setHighlight} label="Colour by version" />
              </label>
            </div>
          )}
          {!isEditing && !viewingLatest && (
            <p className="mb-2.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] text-muted">
              You are looking at an older version.{' '}
              <button type="button" className="font-medium text-brand hover:underline" onClick={() => setAsOf(null)}>
                Back to latest
              </button>
            </p>
          )}

          {/* One card. Reading and editing happen in the same place. */}
          <article className="rounded-[16px] border border-line bg-surface">
            {isEditing ? (
              <ErrorBoundary
                key={editSession}
                what="the plan editor"
                compact
                onRetry={() => setEditSession((n) => n + 1)}
              >
                <LazyEditor
                  key={editSession}
                  initial={first ? TEMPLATE : baseMarkdown}
                  versions={versions ?? []}
                  nextVersion={nextVersion}
                  onChange={setDraft}
                  onSubmit={() => void save()}
                  onCancel={first ? undefined : close}
                >
                  <div className="border-b border-line px-4 py-3 sm:px-5">
                    <p className="mb-2 flex items-center gap-2 text-[12px] font-medium text-muted">
                      Tech stack
                      {!first && stackChanged && (
                        <span className="inline-flex items-center gap-1.5 font-normal text-subtle">
                          changes save as <VersionChip version={nextVersion} />
                        </span>
                      )}
                    </p>
                    <StackPicker value={stack} onChange={setStack} baseline={baseStack} nextVersion={nextVersion} />
                  </div>
                </LazyEditor>
              </ErrorBoundary>
            ) : (
              <>
                <div className="flex items-start gap-3 border-b border-line px-4 py-3 sm:px-5">
                  <div className="min-w-0 flex-1">
                    <p className="mb-1.5 text-[12px] font-medium text-muted">Tech stack</p>
                    {shownStack.length > 0 ? (
                      <StackView
                        boardId={boardId}
                        items={shownStack}
                        editable={viewingLatest}
                        origins={origins}
                        tint={highlight || spotlight !== null}
                        spotlight={spotlight}
                      />
                    ) : viewingLatest ? (
                      <button
                        type="button"
                        onClick={startEdit}
                        className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-dashed border-line px-3 text-[13px] text-muted hover:bg-hover md:min-h-0 md:h-7 md:px-2.5 md:text-[12px]"
                      >
                        <Plus className="h-3 w-3" /> Add the stack this plan builds on
                      </button>
                    ) : (
                      <p className="text-[13px] text-subtle">No stack in this version.</p>
                    )}
                  </div>
                  {viewingLatest && (
                    <button
                      type="button"
                      onClick={startEdit}
                      aria-label="Edit plan"
                      title="Edit plan"
                      className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-line bg-surface text-muted hover:bg-hover hover:text-foreground md:h-9 md:w-9"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                  )}
                </div>
                <div className="p-4 sm:p-5">
                  {shown && (
                    <PlanDoc lines={shown.lines} highlight={highlight || spotlight !== null} spotlight={spotlight} />
                  )}
                </div>
              </>
            )}
            {isEditing && editFooter}
          </article>
        </div>
        {!first && rail}
      </div>
    </div>
  )
}
