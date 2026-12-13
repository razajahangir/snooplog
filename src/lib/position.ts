/**
 * Where a card lands when it is dropped at `index` in a lane (0 = top).
 * It takes the midpoint of its new neighbours, so nothing else in the lane is renumbered.
 */
export function positionAt(lane: { id: string; position: number }[], movingId: string, index: number): number {
  const others = lane.filter((c) => c.id !== movingId).sort((a, b) => a.position - b.position)
  const i = Math.max(0, Math.min(index, others.length))
  const prev = others[i - 1]?.position
  const next = others[i]?.position
  if (prev === undefined && next === undefined) return 0
  if (prev === undefined) return next! - 1
  if (next === undefined) return prev + 1
  return (prev + next) / 2
}
