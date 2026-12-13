import { syntaxTree } from '@codemirror/language'
import { type EditorState, StateField, type Range } from '@codemirror/state'
import { Decoration, EditorView, WidgetType, type DecorationSet } from '@codemirror/view'
import { versionColor } from '../../lib/versions'

class BulletWidget extends WidgetType {
  toDOM() {
    const s = document.createElement('span')
    s.className = 'cm-lp-bullet'
    s.textContent = '•'
    return s
  }
  eq() {
    return true
  }
}

class RuleWidget extends WidgetType {
  toDOM() {
    const s = document.createElement('span')
    s.className = 'cm-lp-rule'
    return s
  }
  eq() {
    return true
  }
}

const hide = Decoration.replace({})
const touched = (state: EditorState, from: number, to: number) => state.selection.ranges.some((r) => r.from <= to && r.to >= from)
const lineActive = (state: EditorState, pos: number) => {
  const l = state.doc.lineAt(pos)
  return touched(state, l.from, l.to)
}

const INLINE: Record<string, { cls: string; mark: string }> = {
  StrongEmphasis: { cls: 'cm-lp-strong', mark: 'EmphasisMark' },
  Emphasis: { cls: 'cm-lp-em', mark: 'EmphasisMark' },
  Strikethrough: { cls: 'cm-lp-del', mark: 'StrikethroughMark' },
  InlineCode: { cls: 'cm-lp-code', mark: 'CodeMark' },
}

/** Obsidian-style live preview: the text renders as formatted, and the markup comes back where the cursor is. */
function build(state: EditorState): DecorationSet {
  const out: Range<Decoration>[] = []
  const lines = (from: number, to: number, cls: string) => {
    const a = state.doc.lineAt(from).number
    const b = state.doc.lineAt(to).number
    for (let n = a; n <= b; n++) out.push(Decoration.line({ class: cls }).range(state.doc.line(n).from))
  }
  const hideMark = (from: number, to: number, eatSpace = false) => {
    const end = eatSpace && state.doc.sliceString(to, to + 1) === ' ' ? to + 1 : to
    if (end > from) out.push(hide.range(from, end))
  }

  syntaxTree(state).iterate({
    enter: (n) => {
      const name = n.name
      const atx = name.match(/^ATXHeading(\d)$/)
      if (atx) {
        lines(n.from, n.from, `cm-lp-h${Math.min(3, Number(atx[1]))}`)
      } else if (name === 'HeaderMark') {
        if (n.node.parent?.name.startsWith('ATX') && !lineActive(state, n.from)) hideMark(n.from, n.to, true)
      } else if (INLINE[name]) {
        const { cls, mark } = INLINE[name]
        out.push(Decoration.mark({ class: cls }).range(n.from, n.to))
        if (!touched(state, n.from, n.to)) for (const m of n.node.getChildren(mark)) hideMark(m.from, m.to)
      } else if (name === 'Link') {
        const marks = n.node.getChildren('LinkMark')
        if (marks.length >= 2 && n.node.getChild('URL')) {
          if (touched(state, n.from, n.to)) {
            out.push(Decoration.mark({ class: 'cm-lp-link' }).range(n.from, n.to))
          } else {
            hideMark(marks[0].from, marks[0].to)
            out.push(Decoration.mark({ class: 'cm-lp-link' }).range(marks[0].to, marks[1].from))
            hideMark(marks[1].from, n.to)
          }
        }
      } else if (name === 'ListMark') {
        if (n.node.parent?.parent?.name === 'BulletList' && !lineActive(state, n.from))
          out.push(Decoration.replace({ widget: new BulletWidget() }).range(n.from, n.to))
        else out.push(Decoration.mark({ class: 'cm-lp-dim' }).range(n.from, n.to))
      } else if (name === 'Blockquote') {
        lines(n.from, n.to, 'cm-lp-quote')
      } else if (name === 'QuoteMark') {
        if (!lineActive(state, n.from)) hideMark(n.from, n.to, true)
      } else if (name === 'FencedCode') {
        lines(n.from, n.to, 'cm-lp-fence')
      } else if (name === 'CodeMark' && n.node.parent?.name === 'FencedCode') {
        out.push(Decoration.mark({ class: 'cm-lp-dim' }).range(n.from, n.to))
      } else if (name === 'HorizontalRule') {
        if (!lineActive(state, n.from)) out.push(Decoration.replace({ widget: new RuleWidget() }).range(n.from, n.to))
        else out.push(Decoration.mark({ class: 'cm-lp-dim' }).range(n.from, n.to))
      }
    },
  })
  return Decoration.set(out, true)
}

export const livePreview = StateField.define<DecorationSet>({
  create: (state) => build(state),
  update(value, tr) {
    if (tr.docChanged || tr.selection || syntaxTree(tr.state) !== syntaxTree(tr.startState)) return build(tr.state)
    return value
  },
  provide: (f) => EditorView.decorations.from(f),
})

const SECTION_ID = /[ \t]*<!--\s*sec:[a-z0-9]+\s*-->/g

/** Section ids (`<!-- sec:7f2a -->` after a heading) are never shown and the cursor skips over them. */
export const hideSectionIds = StateField.define<DecorationSet>({
  create: (state) => hideIds(state),
  update: (value, tr) => (tr.docChanged ? hideIds(tr.state) : value),
  provide: (f) => [EditorView.decorations.from(f), EditorView.atomicRanges.of((v) => v.state.field(f))],
})

function hideIds(state: EditorState): DecorationSet {
  const out: Range<Decoration>[] = []
  for (let n = 1; n <= state.doc.lines; n++) {
    const line = state.doc.line(n)
    if (!/^#{1,6}[ \t]/.test(line.text)) continue
    for (const m of line.text.matchAll(SECTION_ID)) out.push(hide.range(line.from + m.index, line.from + m.index + m[0].length))
  }
  return Decoration.set(out, true)
}

/** Tint each line by the plan version that introduced it, the same colours the plan page uses. */
export function versionTint(versionOfLines: (markdown: string) => number[]) {
  const make = (state: EditorState): DecorationSet => {
    const vs = versionOfLines(state.doc.toString())
    const out: Range<Decoration>[] = []
    const textual = (n: number) => state.doc.line(n).text.trim().length > 0
    for (let n = 1; n <= state.doc.lines; n++) {
      const line = state.doc.line(n)
      let v = vs[n - 1]
      if (!textual(n)) {
        // a blank line inside a block of one version keeps the block's tint continuous
        let a = n - 1
        let b = n + 1
        while (a >= 1 && !textual(a)) a--
        while (b <= state.doc.lines && !textual(b)) b++
        v = a >= 1 && b <= state.doc.lines && vs[a - 1] === vs[b - 1] ? vs[a - 1] : 0
      }
      if (!v || v <= 1) continue
      const c = versionColor(v)
      out.push(
        Decoration.line({ class: 'cm-ver', attributes: { style: `background:${c.bg};box-shadow:inset 3px 0 0 ${c.bar}` } }).range(line.from),
      )
    }
    return Decoration.set(out, true)
  }
  return StateField.define<DecorationSet>({
    create: make,
    update: (value, tr) => (tr.docChanged ? make(tr.state) : value),
    provide: (f) => EditorView.decorations.from(f),
  })
}
