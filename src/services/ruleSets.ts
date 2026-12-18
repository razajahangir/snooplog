import { api } from './api'

export type BoardRuleSet = {
  markdown: string
  install: string
  agentAutoPull: boolean
}

export function getBoardRuleSet(boardId: string) {
  return api.get<BoardRuleSet>(`/boards/${boardId}/rule-set`)
}

export function saveBoardRuleSet(boardId: string, markdown: string) {
  return api.put<BoardRuleSet>(`/boards/${boardId}/rule-set`, { markdown })
}
