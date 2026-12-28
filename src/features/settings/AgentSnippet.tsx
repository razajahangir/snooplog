import { Check, Copy } from 'lucide-react'
import { useState } from 'react'
import { brand } from '../../brand'
import { useApp } from '../../store/app'

const tabs = ['Cursor', 'Claude Code', 'Other'] as const

export function AgentSnippet({ token }: { token: string }) {
  const toast = useApp((s) => s.toast)
  const [tab, setTab] = useState<(typeof tabs)[number]>('Cursor')
  const [copiedSnippet, setCopiedSnippet] = useState(false)
  // The app and its server share one address, so this is right for app.snooplog.dev and for self-hosted copies.
  const mcpUrl = import.meta.env.DEV ? 'http://localhost:8000/mcp' : `${window.location.origin}/mcp`
  const snippet = {
    Cursor: `{
  "mcpServers": {
    "${brand.name.toLowerCase()}": {
      "url": "${mcpUrl}",
      "headers": {
        "Authorization": "Bearer ${token || 'sl_live_…'}"
      }
    }
  }
}`,
    'Claude Code': `claude mcp add ${brand.name.toLowerCase()} --transport http ${mcpUrl} \\
  --header "Authorization: Bearer ${token || 'sl_live_…'}"`,
    Other: `MCP_URL=${mcpUrl}
MCP_TOKEN=${token || 'sl_live_…'}`,
  }[tab]

  return (
    <section className="rounded-[16px] border border-line bg-surface p-4">
      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="flex min-w-0 flex-wrap gap-1 rounded-full bg-bubble p-1">
          {tabs.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`inline-flex min-h-11 flex-1 items-center justify-center rounded-full px-3 text-[13px] transition-colors sm:flex-none md:min-h-0 md:py-1 md:text-[12px] ${
                tab === t ? 'bg-primary font-medium text-primary-fg' : 'text-muted hover:text-foreground'
              }`}
            >
              {t}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-full border border-line bg-surface px-3.5 text-[13px] text-muted hover:bg-hover hover:text-foreground md:min-h-0 md:px-3 md:py-1 md:text-[12px]"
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
      <pre className="max-w-full overflow-x-auto rounded-[12px] border border-line bg-code p-3.5 font-mono text-[12px] leading-relaxed break-all whitespace-pre-wrap text-foreground sm:break-normal sm:whitespace-pre">
        {snippet}
      </pre>
    </section>
  )
}
