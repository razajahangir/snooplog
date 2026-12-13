import type { Dependency } from '../types'
import { api } from './api'

export function listDependencies() {
  return api.get<Dependency[]>('/dependencies')
}

export function addDependency(dep: Dependency) {
  return api.post<Dependency>('/dependencies', dep)
}

export function removeDependency(dep: Dependency) {
  return api.delete(`/dependencies?cardId=${encodeURIComponent(dep.cardId)}&dependsOnCardId=${encodeURIComponent(dep.dependsOnCardId)}`)
}
