import { expect, it } from 'vitest'
import { assignSectionIds, diffSections, orphanedCards, planSections, stripSectionIds } from './planSections'

const ids = (markdown: string) => planSections(markdown).map((section) => section.id)
const counter = () => {
  let next = 0
  return () => `id${++next}`
}

it('gives headings ids that stay hidden from readers', () => {
  const plan = '# Plan\n\ntext\n\n## Auth\nSign in.'
  const withIds = assignSectionIds(plan, '', counter())
  expect(ids(withIds)).toEqual(['id1', 'id2'])
  expect(stripSectionIds(withIds)).toBe(plan)
})

it('ignores headings inside code blocks', () => {
  expect(ids(assignSectionIds('# Plan\n```\n# not a heading\n```', '', counter()))).toEqual(['id1'])
})

it('keeps the id when a heading is renamed, or retyped with the same title', () => {
  const before = assignSectionIds('## Auth\n## Board', '', counter())
  expect(ids(assignSectionIds(before.replace('Auth', 'Login'), before))).toEqual(['id1', 'id2'])
  expect(ids(assignSectionIds('## Board\n## Auth', before))).toEqual(['id2', 'id1'])
})

it('gives a copied heading, and a used-up id, a new id', () => {
  const copied = ids(assignSectionIds('## A <!-- sec:aaaa -->\n## B <!-- sec:aaaa -->', '', () => 'bbbb'))
  expect(copied).toEqual(['aaaa', 'bbbb'])
  expect(ids(assignSectionIds('## New', '', () => 'used', ['used']))[0]).not.toBe('used')
})

it('reports added, renamed and removed sections', () => {
  const from = '## A <!-- sec:a -->\n## B <!-- sec:b -->'
  const to = '## A2 <!-- sec:a -->\n## C <!-- sec:c -->'
  const changes = diffSections(from, to)
  expect(changes.renamed).toEqual([{ id: 'a', from: 'A', to: 'A2' }])
  expect(changes.removed).toEqual([{ id: 'b', title: 'B' }])
  expect(changes.added.map((section) => section.title)).toEqual(['C'])
  expect(orphanedCards([{ planSectionId: 'b' }, { planSectionId: 'a' }, { planSectionId: null }], to)).toEqual([{ planSectionId: 'b' }])
})
