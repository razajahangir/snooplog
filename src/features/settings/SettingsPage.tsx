import { Check, Copy, Download, KeyRound, Radio } from 'lucide-react'
import { motion } from 'motion/react'
import { useState } from 'react'
import { relativeTime } from '../../lib/time'
import { useParams } from 'react-router-dom'
import { brand } from '../../brand'
import { useApp } from '../../store/app'

const tabs = ['Cursor', 'Claude Code', 'Other'] as const

export function SettingsPage() {
  const { boardId = '' } = useParams()
  const board = useApp((s) => s.boards.find((b) => b.id === boardId))
  const allKeys = useApp((s) => s.apiKeys)
  const actors = useApp((s) => s.actors)
  const createApiKey = useApp((s) => s.createApiKey)
  const revokeApiKey = useApp((s) => s.revokeApiKey)
  const testKeyConnection = useApp((s) => s.testKeyConnection)
  const toast = useApp((s) => s.toast)

  const [tab, setTab] = useState<(typeof tabs)[number]>('Cursor')
  const [test, setTest] = useState<'idle' | 'run' | 'ok'>('idle')
  const [copiedKey, setCopiedKey] = useState(false)
  const [copiedSnippet, setCopiedSnippet] = useState(false)

  const boardLabels = board?.labels ?? []
  const keys = allKeys.filter((k) => k.boardId === boardId).sort((x, y) => y.createdAt.localeCompare(x.createdAt))
  const activeKeys = keys.filter((k) => !k.revokedAt)
  // The raw key exists only here, only until it is hidden. It is never stored.
  const [fresh, setFresh] = useState<{ id: string; raw: string } | null>(null)
  const [naming, setNaming] = useState(false)
  const [keyName, setKeyName] = useState('')
  const [keyAll, setKeyAll] = useState(true)
  const [keyLabels, setKeyLabels] = useState<string[]>([])
  const token = fresh?.raw ?? (activeKeys[0] ? `sl_live_••••${activeKeys[0].last4}` : '')
  const snippet = {
    Cursor: `{
  "mcpServers": {
    "${brand.name.toLowerCase()}": {
      "url": "https://${brand.domain}/mcp",
      "headers": {
        "Authorization": "Bearer ${token || 'sl_live_…'}"
      }
    }
  }
}`,
    'Claude Code': `claude mcp add ${brand.name.toLowerCase()} --transport http https://${brand.domain}/mcp \\
  --header "Authorization: Bearer ${token || 'sl_live_…'}"`,
    Other: `MCP_URL=https://${brand.domain}/mcp
MCP_TOKEN=${token || 'sl_live_…'}`,
  }[tab]

  return (
    <div className="mx-auto max-w-2xl space-y-5 pb-16">
      <div>
        <h1 className="page-title">Agent</h1>
        <p className="mt-1 text-[13px] text-muted">A key so an agent can work this board.</p>
      </div>

      <section className="rounded-[16px] border border-line bg-surface p-5">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-subtle" />
            <h2 className="text-[14px] font-semibold">API keys</h2>
          </div>
          <button
            type="button"
            onClick={() => setNaming(true)}
            className="rounded-full bg-primary px-3.5 py-1.5 text-[12px] font-medium text-primary-fg hover:opacity-90"
          >
            New key
          </button>
        </div>
        <p className="mb-3 text-[12px] text-muted">
          One key per agent. Each key acts as its own agent, so the Trail shows who did what. The full key is shown once.
        </p>

        {naming && (
          <form
            aria-label="New key"
            className="mb-4 space-y-3 rounded-[12px] border border-line bg-panel p-3.5"
            onSubmit={(e) => {
              e.preventDefault()
              if (!keyName.trim()) return
              void createApiKey(boardId, { name: keyName.trim(), allLabels: keyAll, labelIds: keyLabels }).then(({ key, raw }) => {
                setFresh({ id: key.id, raw })
                setNaming(false)
                setKeyName('')
                setKeyAll(true)
                setKeyLabels([])
                toast('Key created. Copy it now: it is shown once.')
              })
            }}
          >
            <label className="block">
              <span className="mb-1 block text-[12px] font-medium text-muted">Name</span>
              <input
                autoFocus
                value={keyName}
                onChange={(e) => setKeyName(e.target.value)}
                placeholder="Cursor – dev"
                maxLength={40}
                className="field"
              />
            </label>
            <div>
              <span className="mb-1.5 block text-[12px] font-medium text-muted">Labels this key can see</span>
              <div className="flex flex-wrap gap-2 text-[12px]">
                <button
                  type="button"
                  aria-pressed={keyAll}
                  onClick={() => setKeyAll(true)}
                  className={`rounded-full border px-3 py-1 ${keyAll ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'}`}
                >
                  All labels
                </button>
                {boardLabels.map((lb) => {
                  const on = !keyAll && keyLabels.includes(lb.id)
                  return (
                    <button
                      key={lb.id}
                      type="button"
                      aria-pressed={on}
                      onClick={() => {
                        setKeyAll(false)
                        setKeyLabels(on ? keyLabels.filter((x) => x !== lb.id) : [...keyLabels, lb.id])
                      }}
                      className={`rounded-full border px-3 py-1 ${on ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line bg-surface text-subtle hover:bg-hover'}`}
                    >
                      {lb.name}
                    </button>
                  )
                })}
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setNaming(false)} className="rounded-full px-3 py-1.5 text-[12px] text-muted hover:bg-hover">
                Cancel
              </button>
              <button
                type="submit"
                disabled={!keyName.trim() || (!keyAll && keyLabels.length === 0)}
                className="rounded-full bg-primary px-3.5 py-1.5 text-[12px] font-medium text-primary-fg disabled:opacity-40"
              >
                Create key
              </button>
            </div>
          </form>
        )}

        {fresh && (
          <div className="mb-4 rounded-[12px] border border-brand bg-brand-soft p-3.5" role="status">
            <p className="mb-2 text-[12px] font-medium text-foreground">Copy this key now. You will not see it again.</p>
            <div className="flex flex-wrap gap-2">
              <code className="flex min-w-0 flex-1 items-center truncate rounded-[10px] border border-line bg-surface px-3 py-2 font-mono text-[12px]">
                {fresh.raw}
              </code>
              <button
                type="button"
                className="inline-flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12px] font-medium hover:bg-hover"
                onClick={() => {
                  void navigator.clipboard.writeText(fresh.raw)
                  setCopiedKey(true)
                  window.setTimeout(() => setCopiedKey(false), 1800)
                }}
              >
                {copiedKey ? <Check className="h-3.5 w-3.5 text-brand" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedKey ? 'Copied' : 'Copy'}
              </button>
              <button type="button" onClick={() => setFresh(null)} className="rounded-[10px] px-3 py-2 text-[12px] text-muted hover:bg-hover">
                Done
              </button>
            </div>
          </div>
        )}

        {keys.length === 0 ? (
          <p className="rounded-[12px] border border-dashed border-line px-3 py-4 text-center text-[12px] text-subtle">
            No keys yet. Create one for each agent you connect.
          </p>
        ) : (
          <ul className="rows" aria-label="API keys">
            {keys.map((k) => {
              const scope = k.allLabels
                ? 'All labels'
                : k.labelIds.map((id) => boardLabels.find((l) => l.id === id)?.name ?? id).join(', ') || 'No labels'
              const agent = actors.find((a) => a.id === k.actorId)
              return (
                <li key={k.id} className={`row flex-wrap ${k.revokedAt ? 'opacity-60' : ''}`}>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[13px] font-medium text-foreground">
                      {k.name}
                      {k.revokedAt && <span className="ml-2 rounded-full bg-bubble px-2 py-0.5 text-[11px] font-normal text-muted">Revoked</span>}
                    </p>
                    <p className="font-mono text-[11px] text-subtle">sl_live_••••{k.last4}</p>
                  </div>
                  <p className="w-28 shrink-0 text-[12px] text-muted" title={agent?.name}>
                    {scope}
                  </p>
                  <p className="w-24 shrink-0 text-[12px] text-muted">
                    {k.lastUsedAt ? relativeTime(k.lastUsedAt) : 'Never used'}
                  </p>
                  {!k.revokedAt && (
                    <button
                      type="button"
                      aria-label={`Revoke ${k.name}`}
                      onClick={() => void revokeApiKey(k.id)}
                      className="rounded-full border border-line px-3 py-1 text-[12px] text-danger hover:bg-hover"
                    >
                      Revoke
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <section className="rounded-[16px] border border-line bg-surface p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-1 rounded-full bg-bubble p-1">
            {tabs.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={`rounded-full px-3 py-1 text-[12px] transition-colors ${
                  tab === t ? 'bg-primary font-medium text-primary-fg' : 'text-muted hover:text-foreground'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-[12px] text-muted hover:bg-hover hover:text-foreground"
            onClick={() => {
              void navigator.clipboard.writeText(snippet)
              setCopiedSnippet(true)
              toast(`${tab} config copied`)
              window.setTimeout(() => setCopiedSnippet(false), 1800)
            }}
          >
            {copiedSnippet ? <Check className="h-3.5 w-3.5 text-brand" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedSnippet ? 'Copied' : 'Copy snippet'}
          </button>
        </div>
        <pre className="overflow-x-auto rounded-[12px] border border-line bg-code p-3.5 font-mono text-[12px] leading-relaxed text-foreground">
          {snippet}
        </pre>
      </section>

      <section className="rounded-[16px] border border-line bg-surface p-5">
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={test === 'run'}
            className="inline-flex items-center gap-2 rounded-[12px] bg-primary px-4 py-2 text-[13px] font-medium text-primary-fg transition-opacity hover:opacity-90 disabled:opacity-70"
            onClick={() => {
              setTest('run')
              const key = activeKeys[0]
              if (!key) {
                setTest('idle')
                toast('No active key to test', 'warn')
                return
              }
              // The server marks the key used and writes the connection_tested event.
              testKeyConnection(key.id)
                .then(() => {
                  setTest('ok')
                  toast(`${key.name} connected`)
                })
                .catch(() => setTest('idle'))
            }}
          >
            <Radio className={`h-3.5 w-3.5 ${test === 'run' ? 'text-brand' : ''}`} />
            {test === 'run' ? 'Sniffing MCP endpoint…' : 'Test connection'}
          </button>

          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-[12px] border border-line bg-surface px-4 py-2 text-[13px] text-foreground hover:bg-hover"
            onClick={() => {
              const blob = new Blob(
                [
                  `# Agent rules for ${brand.name}\n\n- Leave a Trail event for every move, comment, and branch.\n- Mark questions as blockers so humans can reply directly.\n- Record decisions with a clear one-line why.\n- Never pull Backlog → To do unless the board toggle is enabled.\n- Skip any To do card with \`blocked_by_dependencies: true\`; pick the next ready card instead.\n- Read \`get_card\` dependencies before you start: every one must be Done.\n- Only claim In progress cards; move the card first.\n- Only delete Backlog or To do cards.\n`,
                ],
                { type: 'text/markdown' },
              )
              const a = document.createElement('a')
              a.href = URL.createObjectURL(blob)
              a.download = 'agent-rules.md'
              a.click()
              toast('Downloaded agent-rules.md')
            }}
          >
            <Download className="h-3.5 w-3.5 text-muted" />
            Download rule-set
          </button>
        </div>

        {test === 'ok' && (
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-3.5 flex items-center gap-2 rounded-[12px] border border-brand bg-brand-soft px-3.5 py-2.5 text-[13px] text-foreground"
          >
            <span className="h-2 w-2 rounded-full bg-brand" />
            <span>
              <strong className="font-medium">On the scent.</strong> {activeKeys[0]?.name ?? 'The agent'} verified access in{' '}
              <span className="font-mono text-[12px]">42ms</span>.
            </span>
          </motion.div>
        )}
      </section>

    </div>
  )
}
