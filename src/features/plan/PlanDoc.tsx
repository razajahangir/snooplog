import { VersionChip } from '../../components/VersionChip'
import { MiniMd } from '../../lib/md'
import { versionColor, type AttributedLine } from '../../lib/versions'

type Group = { v: number; lines: string[] }

function group(lines: AttributedLine[]): Group[] {
  const out: Group[] = []
  let pending: string[] = [] // blank lines wait here so they stay inside the block they belong to
  for (const l of lines) {
    if (!l.text.trim()) {
      pending.push('')
      continue
    }
    const last = out.at(-1)
    if (last && last.v === l.v) {
      last.lines.push(...pending, l.text)
    } else out.push({ v: l.v, lines: [l.text] })
    pending = []
  }
  return out
}

/** The plan, with every block tinted by the version that introduced it. Version 1 (the original) stays plain. */
export function PlanDoc({
  lines,
  highlight,
  spotlight = null,
}: {
  lines: AttributedLine[]
  highlight: boolean
  spotlight?: number | null
}) {
  const groups = group(lines)
  return (
    <div className="space-y-1.5">
      {groups.map((g, i) => {
        const marked = highlight && g.v > 1
        const c = versionColor(g.v)
        return (
          <div
            key={i}
            data-v={g.v}
            className={`relative min-w-0 overflow-x-auto rounded-r-[10px] border-l-[3px] py-2 pl-3 pr-3 break-words sm:pl-4 ${marked ? 'pt-8 sm:pt-2 sm:pr-14' : ''} ${
              spotlight !== null && spotlight !== g.v ? 'opacity-30' : ''
            }`}
            style={marked ? { borderColor: c.bar, background: c.bg } : { borderColor: 'transparent' }}
          >
            {marked && <VersionChip version={g.v} className="absolute top-1.5 right-2" />}
            <MiniMd text={g.lines.join('\n')} />
          </div>
        )
      })}
    </div>
  )
}
