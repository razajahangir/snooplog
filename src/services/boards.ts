import type { Board, BoardBackground } from '../types'
import { api } from './api'

export function listBoards() {
  return api.get<Board[]>('/boards')
}

export function getBoard(id: string) {
  return api.get<Board>(`/boards/${id}`)
}

/** `idempotencyKey` makes a repeated send (double click, retry) return the same board instead of a new one. */
export function createBoard(name: string, background: BoardBackground, idempotencyKey?: string) {
  return api.post<Board>('/boards', { name, background }, idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined)
}

export function archiveBoard(id: string, archived: boolean) {
  return api.post<Board>(`/boards/${id}/${archived ? 'archive' : 'unarchive'}`)
}

export function deleteBoard(id: string) {
  return api.delete(`/boards/${id}`)
}

export function updateBoard(id: string, patch: Partial<Board>) {
  return api.patch<Board>(`/boards/${id}`, patch)
}
