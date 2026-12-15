import type { TrailEvent } from '../types'
import { api } from './api'

export function listEvents(boardId: string) {
  return api.get<TrailEvent[]>(`/boards/${boardId}/events`)
}

/** Live trail events for one board. Returns a function that closes the stream. */
export function subscribeEvents(boardId: string, onEvent: (e: TrailEvent) => void): () => void {
  const source = new EventSource(`/api/boards/${boardId}/stream`)
  const handle = (m: MessageEvent<string>) => onEvent(JSON.parse(m.data) as TrailEvent)
  // The server names each SSE event after its trail event type, so listen to the ones we know.
  const types = [
    'card_created', 'card_updated', 'card_moved', 'claimed', 'unclaimed', 'comment', 'blocker', 'blocker_resolved',
    'decision', 'plan_version', 'locked_move', 'branch_pushed', 'board_updated', 'key_created', 'key_revoked',
    'connection_tested', 'card_deleted',
  ]
  for (const t of types) source.addEventListener(t, handle as EventListener)
  source.onmessage = handle
  return () => source.close()
}
