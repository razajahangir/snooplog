import { useEffect, useState } from 'react'
import { ScrollText } from 'lucide-react'
import { useApp } from '../../store/app'
import {
  getBoardRuleSet,
  getDefaultRuleSet,
  saveBoardRuleSet,
  saveDefaultRuleSet,
} from '../../services/ruleSets'

export function DefaultRuleSetSection() {
  const toast = useApp((s) => s.toast)
  const [markdown, setMarkdown] = useState('')
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    void getDefaultRuleSet().then((row) => {
      setMarkdown(row.markdown)
      setLoaded(true)
    })
  }, [])

  return (
    <section className="rounded-[16px] border border-line bg-surface p-4 md:p-5">
      <div className="mb-3 flex items-center gap-2">
        <ScrollText className="h-4 w-4 text-subtle" />
        <h2 className="text-[14px] font-semibold">Default rule set</h2>
      </div>
      <p className="mb-4 text-[13px] leading-relaxed text-muted">
        New boards inherit this. Boards that still use the default pick up edits immediately. Agents
        fetch it with <span className="font-mono text-[12px]">get_rule_set</span> and copy it into{' '}
        <span className="font-mono text-[12px]">.cursor/rules/snooplog.mdc</span>.
      </p>
      {loaded ? (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            setSaving(true)
            void saveDefaultRuleSet(markdown)
              .then((row) => {
                setMarkdown(row.markdown)
                toast('Default rule set saved')
              })
              .finally(() => setSaving(false))
          }}
        >
          <label className="block">
            <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Markdown</span>
            <textarea
              value={markdown}
              onChange={(e) => setMarkdown(e.target.value)}
              rows={12}
              className="field min-h-[12rem] w-full max-w-full font-mono text-[16px] leading-relaxed md:text-[12.5px]"
              aria-label="Default rule set markdown"
            />
          </label>
          <div className="mt-3 flex justify-end">
            <button
              type="submit"
              disabled={saving || !markdown.trim()}
              className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg disabled:opacity-40 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
            >
              Save default
            </button>
          </div>
        </form>
      ) : (
        <div className="skel h-40" />
      )}
    </section>
  )
}

export function BoardRuleSetSection({ boardId }: { boardId: string }) {
  const toast = useApp((s) => s.toast)
  const [markdown, setMarkdown] = useState('')
  const [usesDefault, setUsesDefault] = useState(true)
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setLoaded(false)
    void getBoardRuleSet(boardId).then((row) => {
      setMarkdown(row.markdown)
      setUsesDefault(row.usesDefault)
      setLoaded(true)
    })
  }, [boardId])

  return (
    <section className="rounded-[16px] border border-line bg-surface p-4 md:p-5">
      <div className="mb-3 flex items-center gap-2">
        <ScrollText className="h-4 w-4 text-subtle" />
        <h2 className="text-[14px] font-semibold">Rule set</h2>
      </div>
      <p className="mb-4 text-[13px] leading-relaxed text-muted">
        Agents on this board receive these rules from MCP. Use the default so every board stays in
        sync, or write a custom set that will not change when the default is edited.
      </p>
      {loaded ? (
        <>
          <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <button
              type="button"
              aria-pressed={usesDefault}
              onClick={() => setUsesDefault(true)}
              className={`inline-flex min-h-11 items-center justify-center rounded-full border px-4 text-[13px] md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px] ${
                usesDefault ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line text-muted hover:bg-hover'
              }`}
            >
              Use default
            </button>
            <button
              type="button"
              aria-pressed={!usesDefault}
              onClick={() => setUsesDefault(false)}
              className={`inline-flex min-h-11 items-center justify-center rounded-full border px-4 text-[13px] md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px] ${
                !usesDefault ? 'border-brand bg-brand-soft font-medium text-foreground' : 'border-line text-muted hover:bg-hover'
              }`}
            >
              Custom for this board
            </button>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              setSaving(true)
              void saveBoardRuleSet(boardId, usesDefault ? null : markdown)
                .then((row) => {
                  setMarkdown(row.markdown)
                  setUsesDefault(row.usesDefault)
                  toast(row.usesDefault ? 'Using default rule set' : 'Custom rule set saved')
                })
                .finally(() => setSaving(false))
            }}
          >
            <label className="block">
              <span className="mb-2 block text-[11px] font-semibold tracking-wide text-subtle uppercase">Markdown</span>
              <textarea
                value={markdown}
                onChange={(e) => {
                  setUsesDefault(false)
                  setMarkdown(e.target.value)
                }}
                rows={12}
                readOnly={usesDefault}
                className="field min-h-[12rem] w-full max-w-full font-mono text-[16px] leading-relaxed disabled:opacity-80 md:text-[12.5px]"
                aria-label="Board rule set markdown"
              />
            </label>
            <div className="mt-3 flex justify-end">
              <button
                type="submit"
                disabled={saving || (!usesDefault && !markdown.trim())}
                className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg disabled:opacity-40 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
              >
                Save rule set
              </button>
            </div>
          </form>
        </>
      ) : (
        <div className="skel h-40" />
      )}
    </section>
  )
}
