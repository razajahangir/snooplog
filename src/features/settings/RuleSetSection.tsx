import { useEffect, useState } from 'react'
import { ScrollText } from 'lucide-react'
import { ErrorBoundary } from '../../components/ErrorBoundary'
import { useApp } from '../../store/app'
import { getBoardRuleSet, saveBoardRuleSet } from '../../services/ruleSets'
import { LazyEditor } from '../plan/LazyEditor'

export function BoardRuleSetSection({ boardId }: { boardId: string }) {
  const toast = useApp((s) => s.toast)
  const [markdown, setMarkdown] = useState('')
  const [loaded, setLoaded] = useState(false)
  const [saving, setSaving] = useState(false)
  const [editorKey, setEditorKey] = useState(0)

  useEffect(() => {
    setLoaded(false)
    void getBoardRuleSet(boardId).then((row) => {
      setMarkdown(row.markdown)
      setLoaded(true)
      setEditorKey((n) => n + 1)
    })
  }, [boardId])

  const save = () => {
    if (saving || !markdown.trim()) return
    setSaving(true)
    void saveBoardRuleSet(boardId, markdown)
      .then((row) => {
        setMarkdown(row.markdown)
        setEditorKey((n) => n + 1)
        toast('Rule set saved')
      })
      .finally(() => setSaving(false))
  }

  return (
    <section className="flex h-full min-h-0 flex-col rounded-[16px] border border-line bg-surface p-4 md:p-5">
      <div className="mb-3 flex shrink-0 items-center gap-2">
        <ScrollText className="h-4 w-4 text-subtle" />
        <h2 className="text-[14px] font-semibold">Rule set</h2>
      </div>
      <p className="mb-3 shrink-0 text-[12px] text-muted">Agents on this board receive these rules from MCP.</p>
      {loaded ? (
        <form
          className="flex min-h-0 flex-1 flex-col"
          onSubmit={(e) => {
            e.preventDefault()
            save()
          }}
        >
          <div className="rule-set-editor min-h-0 flex-1 overflow-hidden rounded-[12px] border border-line">
            <ErrorBoundary
              key={editorKey}
              what="the rule set editor"
              compact
              onRetry={() => setEditorKey((n) => n + 1)}
            >
              <LazyEditor
                key={editorKey}
                initial={markdown}
                ariaLabel="Board rule set markdown"
                autoFocus={false}
                hideIds={false}
                onChange={setMarkdown}
                onSubmit={save}
              />
            </ErrorBoundary>
          </div>
          <div className="mt-3 flex shrink-0 justify-end">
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
        <div className="skel min-h-0 flex-1" />
      )}
    </section>
  )
}
