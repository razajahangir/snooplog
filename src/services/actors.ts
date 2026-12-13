import type { Actor } from '../types'
import { api } from './api'

export function listActors() {
  return api.get<Actor[]>('/actors')
}
