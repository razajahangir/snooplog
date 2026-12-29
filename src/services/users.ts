import type { User } from '../types'
import { ApiError, api } from './api'

export function listUsers() {
  return api.get<User[]>('/users')
}

/** The signed-in user, or null when there is no session. */
export async function getMe(): Promise<User | null> {
  try {
    return await api.get<User>('/me')
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null
    throw e
  }
}

/** Google sign-in is a full-page redirect. The server sends the browser back when it is done. */
export function signInWithGoogle() {
  window.location.href = '/api/auth/login'
}

/** Test sign-in without Google. Only works when the server runs with DEV_LOGIN=true. */
export function signInAsDev() {
  window.location.href = '/api/auth/dev-login'
}

/** Deletes the signed-in user and everything they own. */
export function deleteAccountRequest() {
  return api.delete('/me')
}

export function signOutRequest() {
  return api.post<void>('/auth/logout')
}
