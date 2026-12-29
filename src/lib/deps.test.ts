import { describe, expect, it } from 'vitest'
import type { Card, Dependency } from '../types'
import { dependencyError, openDependencies } from './deps'

const card = (id: string, laneId = 'todo') => ({ id, key: `SL-${id}`, laneId }) as Card
const waits = (cardId: string, dependsOnCardId: string): Dependency => ({ cardId, dependsOnCardId })
const cards = [card('1'), card('2'), card('3', 'done')]

describe('dependencyError', () => {
  it('allows a new dependency', () => expect(dependencyError([], cards, '1', '2')).toBeNull())
  it('refuses a card waiting on itself', () => expect(dependencyError([], cards, '1', '1')).toMatch(/itself/))
  it('refuses a duplicate', () => expect(dependencyError([waits('1', '2')], cards, '1', '2')).toMatch(/Already/))
  it('refuses a direct loop', () => expect(dependencyError([waits('2', '1')], cards, '1', '2')).toMatch(/loop/))
  it('refuses a loop through other cards', () =>
    expect(dependencyError([waits('2', '3'), waits('3', '1')], cards, '1', '2')).toMatch(/through other cards/))
})

it('counts only unfinished cards as open dependencies', () => {
  const open = openDependencies([waits('1', '2'), waits('1', '3'), waits('1', 'gone')], cards, '1')
  expect(open.map((c) => c.id)).toEqual(['2'])
})
