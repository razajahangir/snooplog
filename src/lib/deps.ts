import { prettyKey } from './format'
import type { Card, Dependency } from '../types'

export const depIds = (deps: Dependency[], cardId: string) =>
  deps.filter((d) => d.cardId === cardId).map((d) => d.dependsOnCardId)

/** True when `from` waits on `target`, directly or through other cards. */
export function reaches(deps: Dependency[], from: string, target: string): boolean {
  const seen = new Set<string>()
  const stack = [from]
  while (stack.length) {
    const id = stack.pop()!
    if (id === target) return true
    if (seen.has(id)) continue
    seen.add(id)
    stack.push(...depIds(deps, id))
  }
  return false
}

/** Why `cardId` cannot wait on `dependsOnId`, or null when it is fine. */
export function dependencyError(deps: Dependency[], cards: Card[], cardId: string, dependsOnId: string): string | null {
  const key = (id: string) => prettyKey(cards.find((c) => c.id === id)?.key ?? id)
  if (cardId === dependsOnId) return 'A card cannot wait on itself.'
  if (deps.some((d) => d.cardId === cardId && d.dependsOnCardId === dependsOnId)) return 'Already added.'
  if (reaches(deps, dependsOnId, cardId)) {
    const direct = deps.some((d) => d.cardId === dependsOnId && d.dependsOnCardId === cardId)
    return `${key(dependsOnId)} already waits on ${key(cardId)}${direct ? '' : ' through other cards'}. That would make a loop.`
  }
  return null
}

/** Dependencies of a card that are not Done yet. */
export function openDependencies(deps: Dependency[], cards: Card[], cardId: string): Card[] {
  return depIds(deps, cardId)
    .map((id) => cards.find((c) => c.id === id))
    .filter((c): c is Card => Boolean(c) && c!.laneId !== 'done')
}
