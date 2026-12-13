import { prettyKey } from '../../lib/format'
import { openDependencies } from '../../lib/deps'
import type { Actor, Card, Comment, Dependency } from '../../types'

export type CardState =
  | { kind: 'blocker'; text: string }
  | { kind: 'waiting'; keys: string[] }
  | { kind: 'branch'; branch: string }
  | null

/** One place that decides what matters about a card, so the board and the list always agree. */
export function getCardInfo(card: Card, actors: Actor[], comments: Comment[], cards: Card[], deps: Dependency[]) {
  const mine = comments.filter((c) => c.cardId === card.id)
  const done = card.laneId === 'done'
  const blocker = done ? null : ([...mine].reverse().find((c) => c.kind === 'blocker' && !c.resolvedAt) ?? null)
  const waitingOn = openDependencies(deps, cards, card.id)
  const agent = actors.find((a) => a.id === card.claimedBy) ?? null

  let state: CardState = null
  if (blocker) state = { kind: 'blocker', text: blocker.body }
  else if (waitingOn.length > 0 && card.laneId !== 'done' && card.laneId !== 'review')
    state = { kind: 'waiting', keys: waitingOn.map((c) => prettyKey(c.key)) }
  else if (card.laneId === 'review' && card.branch) state = { kind: 'branch', branch: card.branch }

  return {
    agent,
    state,
    done,
    decisions: mine.filter((c) => c.kind === 'decision').length,
    messages: mine.length,
  }
}
