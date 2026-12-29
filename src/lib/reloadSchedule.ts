const SOON = 120
const QUIET_GAP = 5000

/**
 * Decides when to reload a board. Your own changes reload it at once. Live events, which an agent can cause many
 * times a second, reload it at most every 5 seconds, because each reload makes the small server busy.
 */
export function createReloadSchedule(reload: (boardId: string) => void) {
  const pending = new Map<string, { at: number; timer: ReturnType<typeof setTimeout> }>()
  const lastReload = new Map<string, number>()

  const schedule = (boardId: string, delay: number) => {
    const at = Date.now() + delay
    const planned = pending.get(boardId)
    if (planned && planned.at <= at) return // the reload already planned will include this change
    clearTimeout(planned?.timer)
    const timer = setTimeout(() => {
      pending.delete(boardId)
      lastReload.set(boardId, Date.now())
      reload(boardId)
    }, delay)
    pending.set(boardId, { at, timer })
  }

  return {
    soon: (boardId: string) => schedule(boardId, SOON),
    afterLiveEvent: (boardId: string) => {
      const sinceLast = Date.now() - (lastReload.get(boardId) ?? 0)
      schedule(boardId, Math.max(SOON, QUIET_GAP - sinceLast))
    },
  }
}
