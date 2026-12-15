import type { Actor, ApiKey } from '../types'

/** A key counts as "connected" when it is not revoked and was used in the last 5 minutes. */
export const CONNECTED_WINDOW_MS = 5 * 60_000

export function isKeyConnected(key: ApiKey, now = Date.now()): boolean {
  return !key.revokedAt && key.lastUsedAt !== null && now - Date.parse(key.lastUsedAt) <= CONNECTED_WINDOW_MS
}

/** The agents currently connected to a board (or to any board when `boardId` is omitted). */
export function connectedAgents(keys: ApiKey[], actors: Actor[], boardId?: string): Actor[] {
  const ids = new Set(
    keys.filter((k) => (!boardId || k.boardId === boardId) && isKeyConnected(k)).map((k) => k.actorId),
  )
  return actors.filter((a) => ids.has(a.id))
}

export function connectionLabel(agents: Actor[]): string {
  if (agents.length === 0) return 'No key used in the last 5 minutes'
  if (agents.length === 1) return `${agents[0].name} connected`
  return `${agents.length} agents connected`
}
