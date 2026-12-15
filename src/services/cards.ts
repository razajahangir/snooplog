import type { Card, LaneId } from '../types'
import { api } from './api'

export function listCards(boardId: string) {
  return api.get<Card[]>(`/boards/${boardId}/cards`)
}

export function getCard(id: string) {
  return api.get<Card>(`/cards/${id}`)
}

export type NewCard = Pick<Card, 'title'> & Partial<Pick<Card, 'laneId' | 'description' | 'acceptance' | 'moduleId' | 'links' | 'labels' | 'branch'>>

export function createCard(boardId: string, input: NewCard) {
  return api.post<Card>(`/boards/${boardId}/cards`, input)
}

export function updateCard(id: string, patch: Partial<Card>) {
  return api.patch<Card>(`/cards/${id}`, patch)
}

/** Moves a card to `index` in a lane (0 = top). The server picks the position and writes the trail event. */
export function moveCard(id: string, laneId: LaneId, index: number, reason: string | null = null) {
  return api.post<Card>(`/cards/${id}/move`, { laneId, index, reason })
}

/** Claims a card for `actorId`, or releases it when null. A card someone else holds answers 409. */
export function claimCard(id: string, actorId: string | null) {
  return api.post<Card>(`/cards/${id}/claim`, { actorId })
}

export function deleteCard(id: string) {
  return api.delete(`/cards/${id}`)
}
