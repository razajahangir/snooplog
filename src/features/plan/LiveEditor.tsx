import { defaultKeymap, history, historyKeymap } from '@codemirror/commands'
import { markdown, markdownLanguage } from '@codemirror/lang-markdown'
import { EditorState } from '@codemirror/state'
import { drawSelection, EditorView, keymap } from '@codemirror/view'
import {
  Bold,
  Code,
  Code2,
  Heading1,
  Heading2,
  Heading3,
  Italic,
  Link2,
  List,
  ListOrdered,
  Minus,
  Quote,
  Redo2,
  Strikethrough,
  Undo2,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import { buildVersionViews } from '../../lib/versions'
import type { PlanVersion } from '../../types'
import { hideSectionIds, livePreview, versionTint } from './liveMarkdown'
import * as cmd from './mdCommands'

type Tool = { label: string; hint?: string; icon: LucideIcon; run: (v: EditorView) => boolean }

const GROUPS: Tool[][] = [
  [
    { label: 'Heading 1', icon: Heading1, run: cmd.heading(1) },
    { label: 'Heading 2', icon: Heading2, run: cmd.heading(2) },
    { label: 'Heading 3', icon: Heading3, run: cmd.heading(3) },
  ],
  [
    { label: 'Bold', hint: 'Ctrl+B', icon: Bold, run: cmd.wrap('**', 'bold') },
    { label: 'Italic', hint: 'Ctrl+I', icon: Italic, run: cmd.wrap('*', 'italic') },
    { label: 'Strikethrough', hint: 'Ctrl+Shift+X', icon: Strikethrough, run: cmd.wrap('~~', 'text') },
    { label: 'Inline code', hint: 'Ctrl+E', icon: Code, run: cmd.wrap('`', 'code') },
  ],
  [
    { label: 'Bulleted list', icon: List, run: cmd.bulletList },
    { label: 'Numbered list', icon: ListOrdered, run: cmd.numberedList },
    { label: 'Quote', icon: Quote, run: cmd.quote },
    { label: 'Code block', icon: Code2, run: cmd.codeBlock },
    { label: 'Link', hint: 'Ctrl+K', icon: Link2, run: cmd.link },
    { label: 'Divider', icon: Minus, run: cmd.rule },
  ],
  [
    { label: 'Undo', hint: 'Ctrl+Z', icon: Undo2, run: cmd.undoCmd },
    { label: 'Redo', hint: 'Ctrl+Shift+Z', icon: Redo2, run: cmd.redoCmd },
  ],
]

/**
 * Obsidian-style markdown editor: you type markdown, it shows formatted in place,
 * and the markup reappears on the line you are editing. New parts are tinted with the next version's colour.
 */
export type LiveEditorProps = {
  initial: string
  versions?: PlanVersion[]
  nextVersion?: number
  onChange: (markdown: string) => void
  onSubmit: () => void
  onCancel?: () => void
  ariaLabel?: string
  autoFocus?: boolean
  hideIds?: boolean
  /** Rendered between the toolbar and the text (the stack picker lives here). */
  children?: ReactNode
}

export function LiveEditor({
  initial,
  versions = [],
  nextVersion = 1,
  onChange,
  onSubmit,
  onCancel,
  ariaLabel = 'Plan markdown',
  autoFocus = true,
  hideIds = true,
  children,
}: LiveEditorProps) {
  const host = useRef<HTMLDivElement | null>(null)
  const viewRef = useRef<EditorView | null>(null)
  const latest = useRef({ onChange, onSubmit, onCancel })
  useEffect(() => {
    latest.current = { onChange, onSubmit, onCancel }
  })

  useEffect(() => {
    if (!host.current) return
    const tint = versions.length
      ? [
          versionTint((md) =>
            buildVersionViews([
              ...versions,
              { version: nextVersion, authorId: 'you', stack: [], hint: '', markdown: md, createdAt: '' },
            ])
              .at(-1)!
              .lines.map((l) => l.v),
          ),
        ]
      : []
    const view = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: initial,
        extensions: [
          history(),
          drawSelection(),
          EditorView.lineWrapping,
          markdown({ base: markdownLanguage }),
          livePreview,
          hideIds ? hideSectionIds : [],
          tint,
          keymap.of([
            { key: 'Mod-b', run: cmd.wrap('**', 'bold') },
            { key: 'Mod-i', run: cmd.wrap('*', 'italic') },
            { key: 'Mod-e', run: cmd.wrap('`', 'code') },
            { key: 'Mod-Shift-x', run: cmd.wrap('~~', 'text') },
            { key: 'Mod-k', run: cmd.link },
            {
              key: 'Mod-Enter',
              run: () => {
                latest.current.onSubmit()
                return true
              },
            },
            {
              key: 'Escape',
              run: () => {
                if (!latest.current.onCancel) return false
                latest.current.onCancel()
                return true
              },
            },
            ...defaultKeymap,
            ...historyKeymap,
          ]),
          EditorView.contentAttributes.of({ 'aria-label': ariaLabel, spellcheck: 'false' }),
          EditorView.updateListener.of((u) => {
            if (u.docChanged) latest.current.onChange(u.state.doc.toString())
          }),
        ],
      }),
    })
    viewRef.current = view
    if (autoFocus) view.focus()
    return () => {
      view.destroy()
      viewRef.current = null
    }
    // The editor owns its document; it is rebuilt (via `key`) when editing starts again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="live-md">
      <div
        className="no-scrollbar z-10 flex items-center gap-1 overflow-x-auto rounded-t-[15px] border-b border-line bg-surface/95 px-2 py-1.5 backdrop-blur-md md:sticky md:top-0"
        role="toolbar"
        aria-label="Formatting"
      >
        {GROUPS.map((group, gi) => (
          <div key={gi} className="flex shrink-0 items-center gap-0.5 border-r border-line pr-1 last:border-r-0 last:pr-0">
            {group.map(({ label, hint, icon: Icon, run }) => (
              <button
                key={label}
                type="button"
                title={hint ? `${label} (${hint})` : label}
                aria-label={label}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => viewRef.current && run(viewRef.current)}
                className="grid h-11 w-11 place-items-center rounded-[8px] text-muted hover:bg-hover hover:text-foreground md:h-8 md:w-8"
              >
                <Icon className="h-4 w-4" />
              </button>
            ))}
          </div>
        ))}
      </div>
      {children}
      <div ref={host} />
    </div>
  )
}
