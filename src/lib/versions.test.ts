import { expect, it } from 'vitest'
import type { PlanVersion, StackItem } from '../types'
import { buildVersionViews, sameStack, stackOrigins } from './versions'

const tech = (name: string, extra: Partial<StackItem> = {}) => ({ name, category: 'Other', ...extra }) as StackItem
const version = (number: number, markdown: string, stack: StackItem[] = []) =>
  ({ version: number, markdown, stack, hint: '', authorId: 'a', createdAt: '' }) as PlanVersion

it('traces every line to the version that wrote it', () => {
  const [, second] = buildVersionViews([version(1, 'one\ntwo\nthree'), version(2, 'one\nnew\nthree')])
  expect(second.lines.map((line) => line.v)).toEqual([1, 2, 1])
  expect([second.added, second.removed]).toEqual([1, 1])
})

it('dates a technology from when it was last added', () => {
  const history = [version(1, '', [tech('React')]), version(2, '', []), version(3, '', [tech('react'), tech('Vite')])]
  expect(stackOrigins(history, 3)).toEqual({ 'name:react': 3, 'name:vite': 3 })
  expect(stackOrigins(history, 1)).toEqual({ 'name:react': 1 })
})

it('compares stacks by item and reason, not order', () => {
  expect(sameStack([tech('A'), tech('B')], [tech('b'), tech('a')])).toBe(true)
  expect(sameStack([tech('A', { why: 'fast' })], [tech('A')])).toBe(false)
})
