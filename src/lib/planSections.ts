/**
 * Stable plan section ids.
 *
 * Every heading carries a short random id stored as an HTML comment after its text:
 *   ## Title <!-- sec:7f2a -->
 * The id lives on the line, so renaming or moving a heading keeps it. The comment is hidden in the editor and
 * stripped everywhere the plan is shown or diffed. Agents use the id as `planSectionId`.
 */
export type PlanSection = { id: string; title: string; markdown: string }

const HEADING = /^(#{1,6})[ \t]+(.*)$/
const ID = /<!--\s*sec:([a-z0-9]+)\s*-->/
const ID_GLOBAL = /[ \t]*<!--\s*sec:[a-z0-9]+\s*-->/g
const FENCE = /^\s*(```|~~~)/

const randomId = () => crypto.randomUUID().replaceAll('-', '').slice(0, 4)

/** Heading lines only (not inside a fenced code block). */
function eachHeading(lines: string[], fn: (i: number, level: number, text: string) => void) {
  let fenced = false
  lines.forEach((line, i) => {
    if (FENCE.test(line)) fenced = !fenced
    const m = !fenced && line.match(HEADING)
    if (m) fn(i, m[1].length, m[2])
  })
}

const titleOf = (text: string) => text.replace(ID_GLOBAL, '').trim()

/** The plan as people read it: no section id comments. */
export function stripSectionIds(markdown: string): string {
  const lines = markdown.split('\n')
  eachHeading(lines, (i, _l, text) => {
    lines[i] = lines[i].replace(text, titleOf(text)).replace(/[ \t]+$/, '')
  })
  return lines.join('\n')
}

/**
 * Gives every heading without an id a new short one, and keeps the ids it already has.
 * - A heading whose text was edited keeps its id (the comment is on its line).
 * - A heading retyped from scratch reuses the id of a heading with the same title in `previous`.
 * - A copy-pasted id that appears twice stays on the first heading; the second gets a new one.
 * - The comment is always written at the end of the line.
 * A new id never equals an id in `avoid` (pass every id the board has ever used, see `allSectionIds`).
 * `makeId` is for tests and the seed.
 */
export function assignSectionIds(
  markdown: string,
  previous = '',
  makeId: (title: string) => string = randomId,
  avoid: Iterable<string> = [],
): string {
  const used = new Set(avoid)
  const lines = markdown.split('\n')
  const found: { i: number; text: string; id: string | null }[] = []
  eachHeading(lines, (i, _l, text) => found.push({ i, text, id: text.match(ID)?.[1] ?? null }))

  const taken = new Set<string>()
  for (const h of found) {
    if (h.id && taken.has(h.id)) h.id = null
    if (h.id) taken.add(h.id)
  }

  // Ids the previous version had, by title, that this version no longer uses.
  const reusable = new Map<string, string>()
  const prevLines = previous.split('\n')
  eachHeading(prevLines, (_i, _l, text) => {
    const id = text.match(ID)?.[1]
    const key = titleOf(text).toLowerCase()
    if (id && !taken.has(id) && !reusable.has(key)) reusable.set(key, id)
  })

  for (const h of found) {
    if (!h.id) {
      const title = titleOf(h.text)
      const old = reusable.get(title.toLowerCase())
      let id = old && !taken.has(old) ? old : makeId(title)
      // A reused id is deliberate; a brand new one must be unseen on this board.
      while (taken.has(id) || (id !== old && used.has(id))) id = randomId()
      taken.add(id)
      h.id = id
    }
    const level = lines[h.i].match(HEADING)![1]
    lines[h.i] = `${level} ${titleOf(h.text)} <!-- sec:${h.id} -->`
  }
  return lines.join('\n')
}

/** Every section id that appears in any of these plan versions (all heading levels). */
export function allSectionIds(markdowns: string[]): Set<string> {
  const out = new Set<string>()
  for (const md of markdowns) eachHeading(md.split('\n'), (_i, _l, text) => {
    const id = text.match(ID)?.[1]
    if (id) out.add(id)
  })
  return out
}

/** A deterministic id from a title, for the seed. */
export function seedId(title: string): string {
  let h = 2166136261
  for (const c of title) h = Math.imul(h ^ c.charCodeAt(0), 16777619)
  return (h >>> 0).toString(16).padStart(8, '0').slice(0, 4)
}

/** The sections of a plan, one per `#`/`##` heading, each with the text up to the next such heading. */
export function planSections(markdown: string): PlanSection[] {
  const lines = markdown.split('\n')
  const heads: { i: number; id: string; title: string }[] = []
  eachHeading(lines, (i, level, text) => {
    const id = text.match(ID)?.[1]
    if (level <= 2 && id) heads.push({ i, id, title: titleOf(text) })
  })
  return heads.map((h, k) => ({
    id: h.id,
    title: h.title,
    markdown: stripSectionIds(lines.slice(h.i, heads[k + 1]?.i ?? lines.length).join('\n')).trimEnd(),
  }))
}

export type SectionChanges = {
  added: { id: string; title: string; markdown: string }[]
  renamed: { id: string; from: string; to: string }[]
  removed: { id: string; title: string }[]
}

/** What changed between two versions of a plan, by section id. */
export function diffSections(fromMarkdown: string, toMarkdown: string): SectionChanges {
  const from = planSections(fromMarkdown)
  const to = planSections(toMarkdown)
  const before = new Map(from.map((x) => [x.id, x]))
  const after = new Map(to.map((x) => [x.id, x]))
  return {
    added: to.filter((x) => !before.has(x.id)),
    renamed: to.filter((x) => before.has(x.id) && before.get(x.id)!.title !== x.title).map((x) => ({ id: x.id, from: before.get(x.id)!.title, to: x.title })),
    removed: from.filter((x) => !after.has(x.id)).map(({ id, title }) => ({ id, title })),
  }
}

/** Cards whose `planSectionId` is not a section of this plan any more. */
export function orphanedCards<T extends { planSectionId: string | null }>(cards: T[], markdown: string): T[] {
  const ids = new Set(planSections(markdown).map((x) => x.id))
  return cards.filter((c) => c.planSectionId && !ids.has(c.planSectionId))
}
