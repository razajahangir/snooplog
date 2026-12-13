import { redo, undo } from '@codemirror/commands'
import type { EditorView } from '@codemirror/view'

type Cmd = (view: EditorView) => boolean

function selectedLines(view: EditorView) {
  const { state } = view
  const r = state.selection.main
  const a = state.doc.lineAt(r.from).number
  const b = state.doc.lineAt(r.to).number
  return Array.from({ length: b - a + 1 }, (_, i) => state.doc.line(a + i))
}

/** **bold**, *italic*, `code`, ~~strike~~: wraps the selection, or unwraps it when already wrapped. */
export const wrap =
  (marker: string, placeholder: string): Cmd =>
  (view) => {
    const { state } = view
    const r = state.selection.main
    const text = state.sliceDoc(r.from, r.to)
    const m = marker.length
    const ch = marker[0]
    // `*` must not unwrap the inner star of `**bold**`
    const outer = ch === '*' && m === 1 && (state.sliceDoc(r.from - 2, r.from - 1) === '*' || state.sliceDoc(r.to + 1, r.to + 2) === '*')
    if (!outer && r.from >= m && state.sliceDoc(r.from - m, r.from) === marker && state.sliceDoc(r.to, r.to + m) === marker) {
      view.dispatch({
        changes: [
          { from: r.from - m, to: r.from },
          { from: r.to, to: r.to + m },
        ],
        selection: { anchor: r.from - m, head: r.to - m },
      })
    } else if (text.length >= m * 2 && text.startsWith(marker) && text.endsWith(marker)) {
      view.dispatch({
        changes: { from: r.from, to: r.to, insert: text.slice(m, -m) },
        selection: { anchor: r.from, head: r.to - m * 2 },
      })
    } else if (r.empty) {
      view.dispatch({
        changes: { from: r.from, insert: marker + placeholder + marker },
        selection: { anchor: r.from + m, head: r.from + m + placeholder.length },
      })
    } else {
      view.dispatch({
        changes: [
          { from: r.from, insert: marker },
          { from: r.to, insert: marker },
        ],
        selection: { anchor: r.from + m, head: r.to + m },
      })
    }
    view.focus()
    return true
  }

export const heading =
  (level: 1 | 2 | 3): Cmd =>
  (view) => {
    const prefix = '#'.repeat(level) + ' '
    const changes = selectedLines(view).map((l) => {
      const m = l.text.match(/^(#{1,6})\s+/)
      const same = m && m[1].length === level
      return { from: l.from, to: l.from + (m ? m[0].length : 0), insert: same ? '' : prefix }
    })
    view.dispatch({ changes })
    view.focus()
    return true
  }

function listCmd(has: RegExp, make: (n: number) => string): Cmd {
  return (view) => {
    const lines = selectedLines(view).filter((l) => l.text.trim())
    const all = lines.length > 0 && lines.every((l) => has.test(l.text))
    let n = 0
    const changes = (lines.length ? lines : selectedLines(view)).map((l) => {
      const m = l.text.match(has) || l.text.match(/^\s*([-*+]|\d+[.)]|>)\s?/)
      const strip = m ? m[0].length : 0
      if (all) return { from: l.from, to: l.from + strip, insert: '' }
      n++
      return { from: l.from, to: l.from + strip, insert: make(n) }
    })
    view.dispatch({ changes })
    view.focus()
    return true
  }
}

export const bulletList = listCmd(/^\s*[-*+]\s+/, () => '- ')
export const numberedList = listCmd(/^\s*\d+[.)]\s+/, (n) => `${n}. `)
export const quote = listCmd(/^>\s?/, () => '> ')

export const codeBlock: Cmd = (view) => {
  const r = view.state.selection.main
  const text = view.state.sliceDoc(r.from, r.to)
  const lead = r.from > view.state.doc.lineAt(r.from).from ? '\n' : ''
  const insert = `${lead}\`\`\`\n${text}\n\`\`\`\n`
  view.dispatch({
    changes: { from: r.from, to: r.to, insert },
    selection: { anchor: r.from + lead.length + 4, head: r.from + lead.length + 4 + text.length },
  })
  view.focus()
  return true
}

export const link: Cmd = (view) => {
  const r = view.state.selection.main
  const text = view.state.sliceDoc(r.from, r.to) || 'link text'
  const insert = `[${text}](https://)`
  const urlStart = r.from + text.length + 3
  view.dispatch({ changes: { from: r.from, to: r.to, insert }, selection: { anchor: urlStart, head: urlStart + 8 } })
  view.focus()
  return true
}

export const rule: Cmd = (view) => {
  const line = view.state.doc.lineAt(view.state.selection.main.to)
  view.dispatch({ changes: { from: line.to, insert: '\n\n---\n' }, selection: { anchor: line.to + 7 } })
  view.focus()
  return true
}

export const undoCmd: Cmd = (view) => {
  undo(view)
  view.focus()
  return true
}
export const redoCmd: Cmd = (view) => {
  redo(view)
  view.focus()
  return true
}
