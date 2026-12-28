import { Check, Copy, KeyRound } from 'lucide-react'
import { useState } from 'react'
import { useApp } from '../../store/app'
import { AgentSnippet } from './AgentSnippet'
import { ConnectionTest } from './ConnectionTest'
import { KeyCreateForm } from './KeyCreateForm'
import { KeyList } from './KeyList'

export function AgentSettings({ boardId }: { boardId: string }) {
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const allKeys = useApp((s) => s.apiKeys)
  const actors = useApp((s) => s.actors)
  const [copiedKey, setCopiedKey] = useState(false)
  const boardLabels = board?.labels ?? []
  const keys = allKeys.filter((k) => k.boardId === boardId).sort((x, y) => y.createdAt.localeCompare(x.createdAt))
  const activeKeys = keys.filter((k) => !k.revokedAt)
  const [fresh, setFresh] = useState<{ id: string; raw: string } | null>(null)
  const [naming, setNaming] = useState(false)
  const token = fresh?.raw ?? (activeKeys[0] ? `sl_live_••••${activeKeys[0].last4}` : '')

  return (
    <div className="space-y-3">
      <section className="rounded-[16px] border border-line bg-surface p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-subtle" />
            <h2 className="text-[14px] font-semibold">API keys</h2>
          </div>
          <button
            type="button"
            onClick={() => setNaming(true)}
            className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg hover:opacity-90 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
          >
            New key
          </button>
        </div>
        <p className="mb-3 text-[12px] text-muted">One key per agent. The full key is shown once.</p>

        {naming && (
          <KeyCreateForm
            boardId={boardId}
            boardLabels={boardLabels}
            onCreated={(next) => {
              setFresh(next)
              setNaming(false)
            }}
            onCancel={() => setNaming(false)}
          />
        )}

        {fresh && (
          <div className="mb-3 rounded-[12px] border border-brand bg-brand-soft p-3.5" role="status">
            <p className="mb-2 text-[12px] font-medium text-foreground">Copy this key now. You will not see it again.</p>
            <div className="flex flex-wrap gap-2">
              <code className="flex min-h-11 min-w-0 flex-1 items-center overflow-x-auto rounded-[10px] border border-line bg-surface px-3 py-2 font-mono text-[12px] break-all">
                {fresh.raw}
              </code>
              <button
                type="button"
                className="inline-flex min-h-11 items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 text-[13px] font-medium hover:bg-hover md:min-h-0 md:py-2 md:text-[12px]"
                onClick={() => {
                  void navigator.clipboard.writeText(fresh.raw)
                  setCopiedKey(true)
                  window.setTimeout(() => setCopiedKey(false), 1800)
                }}
              >
                {copiedKey ? <Check className="h-3.5 w-3.5 text-brand" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedKey ? 'Copied' : 'Copy'}
              </button>
              <button type="button" onClick={() => setFresh(null)} className="inline-flex min-h-11 items-center rounded-[10px] px-3 text-[13px] text-muted hover:bg-hover md:min-h-0 md:py-2 md:text-[12px]">
                Done
              </button>
            </div>
          </div>
        )}

        <KeyList keys={keys} boardLabels={boardLabels} actors={actors} />
      </section>

      <AgentSnippet token={token} />
      <ConnectionTest activeKeys={activeKeys} />
    </div>
  )
}
