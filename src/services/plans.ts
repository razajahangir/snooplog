import type { Plan, StackItem } from '../types'
import { api } from './api'

export function getPlan(boardId: string) {
  return api.get<Plan>(`/boards/${boardId}/plan`)
}

/** Saves a new version and returns its number. The server gives every heading a stable id. */
export function addPlanVersion(boardId: string, markdown: string, hint: string, stack: StackItem[]) {
  return api.post<number>(`/boards/${boardId}/plan/versions`, { markdown, hint, stack })
}
