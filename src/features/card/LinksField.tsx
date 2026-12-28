import { GitBranch, Plus, X } from 'lucide-react'
import { useState } from 'react'
import type { Card, CardLink } from '../../types'
import { useApp } from '../../store/app'

function validUrl(v: string) {
  try {
    const u = new URL(v)
    return u.protocol === 'http:' || u.protocol === 'https:'
  } catch {
    return false
  }
}

export function LinksField({ card }: { card: Card }) {
  const patch = useApp((s) => s.patchCard)
  const [label, setLabel] = useState('')
  const [url, setUrl] = useState('')
  const [error, setError] = useState<string | null>(null)

  function submit() {
    const u = url.trim()
    if (!u) return
    if (!validUrl(u)) {
      setError('Enter a full link starting with http:// or https://')
      return
    }
    const link: CardLink = { id: crypto.randomUUID().slice(0, 8), label: label.trim() || new URL(u).hostname, url: u }
    void patch(card.id, { links: [...card.links, link] })
    setLabel('')
    setUrl('')
    setError(null)
  }

  return (
    <div>
      <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Links</span>
      <div className="rows">
        {card.branch && (
          <div className="row items-start gap-3 py-3">
            <GitBranch className="mt-0.5 h-4 w-4 shrink-0 text-subtle" />
            <span className="min-w-0 flex-1 break-all font-mono text-[12px] leading-relaxed text-foreground">{card.branch}</span>
            <span className="shrink-0 rounded-full border border-line bg-bubble px-2 py-0.5 text-[11px] font-medium text-muted">
              branch
            </span>
          </div>
        )}
        {card.links.length === 0 && !card.branch && <div className="row text-subtle">No links yet.</div>}
        {card.links.map((l) => (
          <div key={l.id} className="row items-start gap-3 py-3">
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-medium text-foreground">{l.label}</p>
              <a
                href={/^(https?:|mailto:)/i.test(l.url) ? l.url : undefined}
                target="_blank"
                rel="noreferrer"
                className="mt-0.5 block break-all text-[12px] leading-relaxed text-brand underline"
              >
                {l.url}
              </a>
            </div>
            <button
              type="button"
              aria-label={`Remove link ${l.label}`}
              className="row-x"
              onClick={() => void patch(card.id, { links: card.links.filter((x) => x.id !== l.id) })}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
      <form
        className="mt-4 flex flex-col gap-2 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="Label"
          aria-label="Link label"
          maxLength={40}
          className="field sm:w-[140px] sm:shrink-0 sm:flex-none"
        />
        <input
          value={url}
          onChange={(e) => {
            setUrl(e.target.value)
            setError(null)
          }}
          placeholder="https://…"
          aria-label="Link URL"
          inputMode="url"
          className="field"
          aria-invalid={Boolean(error)}
        />
        <button type="submit" className="field-btn" aria-label="Add link">
          <Plus className="h-3.5 w-3.5" />
        </button>
      </form>
      {error && (
        <p role="alert" className="mt-1.5 text-[12px] font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
