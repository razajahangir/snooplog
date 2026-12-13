import type { Actor, ApiKey } from '../types'
import { api } from './api'

export function listKeys() {
  return api.get<ApiKey[]>('/keys')
}

/** The server creates the key and its agent actor. The raw key is returned once and never stored. */
export function createKey(boardId: string, input: { name: string; allLabels: boolean; labelIds: string[] }) {
  return api.post<{ key: ApiKey; actor: Actor; raw: string }>(`/boards/${boardId}/keys`, input)
}

export function revokeKey(id: string) {
  return api.post<ApiKey>(`/keys/${id}/revoke`)
}

export function setKeyLabels(id: string, allLabels: boolean, labelIds: string[]) {
  return api.put<ApiKey>(`/keys/${id}/labels`, { allLabels, labelIds })
}

/** "Test connection": marks the key as used and writes a connection_tested event. */
export function testKey(id: string) {
  return api.post<ApiKey>(`/keys/${id}/test`)
}
