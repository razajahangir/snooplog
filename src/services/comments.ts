import type { Comment } from '../types'
import { api } from './api'

/** Every comment on a board, in one request. */
export function listBoardComments(boardId: string) {
  return api.get<Comment[]>(`/boards/${boardId}/comments`)
}

export function listComments(cardId: string) {
  return api.get<Comment[]>(`/cards/${cardId}/comments`)
}

export function addComment(cardId: string, input: Pick<Comment, 'body' | 'kind'> & { reason?: string | null }) {
  return api.post<Comment>(`/cards/${cardId}/comments`, input)
}

export function resolveComment(id: string) {
  return api.post<Comment>(`/comments/${id}/resolve`)
}
