import { useEffect, useState, type ComponentType } from 'react'
import type { LiveEditorProps } from './LiveEditor'

/**
 * Loads the editor (CodeMirror is large) only when someone edits markdown.
 * If the chunk fails to load, the error is thrown to the nearest ErrorBoundary instead of leaving a blank screen.
 */
export function LazyEditor(props: LiveEditorProps) {
  const [Editor, setEditor] = useState<ComponentType<LiveEditorProps> | null>(null)
  const [error, setError] = useState<Error | null>(null)

  useEffect(() => {
    let alive = true
    import('./LiveEditor')
      .then((m) => alive && setEditor(() => m.LiveEditor))
      .catch((e: unknown) => alive && setError(e instanceof Error ? e : new Error(String(e))))
    return () => {
      alive = false
    }
  }, [])

  if (error) throw error
  if (!Editor) return <div className="skel m-4 h-[440px] rounded-[12px]" />
  return <Editor {...props} />
}
