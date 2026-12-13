import type { Module, ModuleColor } from '../types'
import { api } from './api'

export function listModules(boardId: string) {
  return api.get<Module[]>(`/boards/${boardId}/modules`)
}

export function createModule(boardId: string, name: string, color: ModuleColor) {
  return api.post<Module>(`/boards/${boardId}/modules`, { name, color })
}
