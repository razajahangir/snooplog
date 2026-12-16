import { api } from './api'

export type DefaultRuleSet = {
  markdown: string
  updatedAt: string
}

export type BoardRuleSet = {
  markdown: string
  source: 'default' | 'board'
  usesDefault: boolean
  install: string
}

export function getDefaultRuleSet() {
  return api.get<DefaultRuleSet>('/rule-set')
}

export function saveDefaultRuleSet(markdown: string) {
  return api.put<DefaultRuleSet>('/rule-set', { markdown })
}

export function getBoardRuleSet(boardId: string) {
  return api.get<BoardRuleSet>(`/boards/${boardId}/rule-set`)
}

export function saveBoardRuleSet(boardId: string, markdown: string | null) {
  return api.put<BoardRuleSet>(`/boards/${boardId}/rule-set`, { markdown })
}
