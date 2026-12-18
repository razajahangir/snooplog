import { useEffect, useState } from 'react'
import { ScrollText } from 'lucide-react'
import { useApp } from '../../store/app'
import { getBoardRuleSet, saveBoardRuleSet } from '../../services/ruleSets'

export function BoardRuleSetSection({ boardId }: { boardId: string }) {
  const toast = useApp((s) => s.toast)
  const [markdown, setMarkdown] = useState('')
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    setLoaded(false)
    void getBoardRuleSet(boardId).then((row) => {
      setMarkdown(row.markdown)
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
        Agents on this board receive these rules from MCP. This is the only rule set. There is no separate
        default on the Agent page.
      </p>
      {loaded ? (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            setSaving(true)
            void saveBoardRuleSet(boardId, markdown)
              .then((row) => {
                setMarkdown(row.markdown)
                toast('Rule set saved')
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
              aria-label="Board rule set markdown"
            />
          </label>
          <div className="mt-3 flex justify-end">
            <button
              type="submit"
              disabled={saving || !markdown.trim()}
              className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg disabled:opacity-40 md:min-h-0 md:px-3.5 md:py-1.5 md:text-[12px]"
            >
              Save rule set
            </button>
          </div>
        </form>
      ) : (
        <div className="skel h-40" />
      )}
    </section>
  )
}
