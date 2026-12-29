import { EditorState } from '@codemirror/state'
import { EditorView } from '@codemirror/view'
import { expect, it } from 'vitest'
import { bulletList, heading, link, numberedList, wrap } from './mdCommands'

/** An editor with `selected` selected. */
function editor(doc: string, selected = doc) {
  const from = doc.indexOf(selected)
  return new EditorView({ state: EditorState.create({ doc, selection: { anchor: from, head: from + selected.length } }) })
}
const textOf = (view: EditorView) => view.state.doc.toString()

it('makes text bold and back again', () => {
  const view = editor('a word here', 'word')
  wrap('**', 'bold')(view)
  expect(textOf(view)).toBe('a **word** here')
  wrap('**', 'bold')(view)
  expect(textOf(view)).toBe('a word here')
})

it('adds italic inside bold instead of breaking the bold', () => {
  const view = editor('**word**', 'word')
  wrap('*', 'italic')(view)
  expect(textOf(view)).toBe('***word***')
})

it('changes a heading level, then removes it', () => {
  const view = editor('# Title')
  heading(2)(view)
  expect(textOf(view)).toBe('## Title')
  heading(2)(view)
  expect(textOf(view)).toBe('Title')
})

it('switches between list kinds', () => {
  const view = editor('one\ntwo')
  bulletList(view)
  expect(textOf(view)).toBe('- one\n- two')
  numberedList(view)
  expect(textOf(view)).toBe('1. one\n2. two')
})

it('turns a selection into a link and selects the address', () => {
  const view = editor('see docs', 'docs')
  link(view)
  expect(textOf(view)).toBe('see [docs](https://)')
  const { from, to } = view.state.selection.main
  expect(view.state.sliceDoc(from, to)).toBe('https://')
})
