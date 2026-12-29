import * as Sentry from '@sentry/react'
import { ApiError } from '../services/api'

/** Sentry collects all of these unless told not to. `satisfies` fails the build when an update adds a new one. */
const COLLECT_NOTHING = {
  userInfo: false,
  cookies: false,
  httpHeaders: { request: false, response: false },
  httpBodies: [],
  urlQueryParams: false,
  graphQL: { document: false, variables: false },
  genAI: { inputs: false, outputs: false },
  mcp: { inputs: false, outputs: false },
  databaseQueryData: false,
  queues: false,
  stackFrameVariables: false,
  frameContextLines: 0,
} satisfies Sentry.BrowserOptions['dataCollection']

/** Clicks and requests, console output, visit counts, and the visitor's language and timezone. */
const NOT_NEEDED = ['Breadcrumbs', 'Console', 'BrowserSession', 'CultureContext']

/** Reports crashes to Sentry: what broke and where, never who or what they typed. Off without VITE_SENTRY_DSN. */
export function startErrorReporting() {
  const dsn = import.meta.env.VITE_SENTRY_DSN as string | undefined
  if (!dsn) return
  Sentry.init({
    dsn,
    dataCollection: COLLECT_NOTHING,
    integrations: (defaults) => defaults.filter((item) => !NOT_NEEDED.includes(item.name)),
    // The server refusing something is shown to the user as a toast. It is not a crash.
    beforeSend: (event, hint) => (hint.originalException instanceof ApiError ? null : event),
  })
}

export function reportError(error: unknown) {
  Sentry.captureException(error)
}
