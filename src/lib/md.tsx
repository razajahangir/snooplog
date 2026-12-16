import type { ReactNode } from 'react'

type Item = { depth: number; text: string }

/** Small markdown renderer for plans: headings, lists, quotes, code, hr, bold, italic, strike, inline code, links. */
export function MiniMd({ text }: { text: string }) {
  const lines = text.replace(/\s+$/g, '').split('\n')
  const nodes: ReactNode[] = []
  let i = 0
  const k = () => nodes.length

  while (i < lines.length) {
    const raw = lines[i]
    const line = raw.trim()

    if (!line) {
      i++
      continue
    }

    if (line.startsWith('```')) {
      const body: string[] = []
      i++
      while (i < lines.length && !lines[i].trim().startsWith('```')) body.push(lines[i++])
      i++
      nodes.push(
        <pre key={k()} className="overflow-x-auto rounded-[10px] bg-code px-3 py-2.5 font-mono text-[12.5px] leading-relaxed text-foreground">
          {body.join('\n')}
        </pre>,
      )
      continue
    }

    const h = line.match(/^(#{1,3})\s+(.*)$/)
    if (h) {
      const level = h[1].length
      const cls =
        level === 1
          ? 'font-serif text-[20px] font-medium tracking-[-0.014em] break-words text-foreground sm:text-[22px]'
          : level === 2
            ? 'pt-2 text-[15px] font-medium break-words text-foreground sm:text-[16px]'
            : 'pt-1 text-[14.5px] font-medium break-words text-foreground'
      nodes.push(
        <p key={k()} role="heading" aria-level={level + 1} className={cls}>
          {inline(h[2])}
        </p>,
      )
      i++
      continue
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {
      nodes.push(<hr key={k()} className="border-line" />)
      i++
      continue
    }

    if (line.startsWith('>')) {
      const body: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('>')) body.push(lines[i++].trim().replace(/^>\s?/, ''))
      nodes.push(
        <blockquote key={k()} className="border-l-[3px] border-line pl-3 text-[14px] leading-relaxed text-muted italic">
          {inline(body.join(' '))}
        </blockquote>,
      )
      continue
    }

    const bullet = /^(\s*)[-*+]\s+(.*)$/
    const ordered = /^(\s*)\d+[.)]\s+(.*)$/
    if (bullet.test(raw) || ordered.test(raw)) {
      const isOrdered = ordered.test(raw)
      const re = isOrdered ? ordered : bullet
      const items: Item[] = []
      while (i < lines.length && re.test(lines[i])) {
        const m = lines[i].match(re)!
        items.push({ depth: Math.min(3, Math.floor(m[1].replace(/\t/g, '  ').length / 2)), text: m[2] })
        i++
      }
      const Tag = isOrdered ? 'ol' : 'ul'
      nodes.push(
        <Tag key={k()} className={`space-y-1.5 pl-5 text-[14px] text-muted ${isOrdered ? 'list-decimal' : 'list-disc'}`}>
          {items.map((item, idx) => (
            <li key={idx} className="break-words" style={{ marginLeft: item.depth * 12 }}>
              {inline(item.text)}
            </li>
          ))}
        </Tag>,
      )
      continue
    }

    const para: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,3}\s|```|>|[-*+]\s|\d+[.)]\s|-{3,}$)/.test(lines[i].trim())
    )
      para.push(lines[i++].trim())
    if (!para.length) {
      i++
      continue
    }
    nodes.push(
      <p key={k()} className="text-[14px] leading-relaxed text-muted">
        {inline(para.join(' '))}
      </p>,
    )
  }

  return <div className="min-w-0 space-y-3 overflow-x-auto break-words">{nodes}</div>
}

const INLINE = /(`[^`]+`|\*\*[^*]+\*\*|~~[^~]+~~|(?<![*\w])\*[^*\s][^*]*\*(?![*\w])|\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g

function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    if (!part) return null
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2)
      return (
        <code key={i} className="rounded-[6px] bg-code px-1.5 py-0.5 font-mono text-[12px] text-foreground">
          {part.slice(1, -1)}
        </code>
      )
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4)
      return (
        <strong key={i} className="font-semibold text-foreground">
          {inline(part.slice(2, -2))}
        </strong>
      )
    if (part.startsWith('~~') && part.endsWith('~~') && part.length > 4)
      return (
        <del key={i} className="text-subtle">
          {inline(part.slice(2, -2))}
        </del>
      )
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2)
      return <em key={i}>{inline(part.slice(1, -1))}</em>
    const link = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/)
    if (link)
      return (
        <a key={i} href={link[2]} target="_blank" rel="noreferrer" className="text-brand underline">
          {link[1]}
        </a>
      )
    return part
  })
}
