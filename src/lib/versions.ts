import type { PlanVersion, StackItem } from '../types'
import { stripSectionIds } from './planSections'

export type VersionColor = { name: string; bg: string; bar: string; fg: string }

/** One palette for every place a plan version shows up (plan, sidebar, trail, feed). v1 is the neutral "original". */
const PALETTE: VersionColor[] = [
  { name: 'Original', bg: 'light-dark(#f0f0f3, #222327)', bar: '#8b8e98', fg: 'light-dark(#4b4e55, #b4b7c0)' },
  { name: 'Green', bg: 'light-dark(#e6f4ee, #12291f)', bar: '#25a274', fg: 'light-dark(#0c6547, #7fd9b4)' },
  { name: 'Teal', bg: 'light-dark(#e4f4f6, #11282c)', bar: '#2a9cab', fg: 'light-dark(#13616c, #83d0da)' },
  { name: 'Amber', bg: 'light-dark(#fcf1e0, #2e2212)', bar: '#d9902f', fg: 'light-dark(#87530f, #ecbd7e)' },
  { name: 'Coral', bg: 'light-dark(#fdecea, #331817)', bar: '#dc4f49', fg: 'light-dark(#a82a26, #f5a19c)' },
  { name: 'Violet', bg: 'light-dark(#f1edfc, #211b35)', bar: '#8b6fe0', fg: 'light-dark(#5f43b2, #bdaaf5)' },
  { name: 'Blue', bg: 'light-dark(#eaf1fd, #172236)', bar: '#5586e3', fg: 'light-dark(#2a56a8, #9dbdf5)' },
  { name: 'Pink', bg: 'light-dark(#fcebf3, #311826)', bar: '#d45a94', fg: 'light-dark(#9c2e65, #f0a3c8)' },
]

export function versionColor(version: number): VersionColor {
  if (version <= 1) return PALETTE[0]
  return PALETTE[1 + ((version - 2) % (PALETTE.length - 1))]
}

export type AttributedLine = { text: string; v: number }

export type VersionView = {
  version: number
  hint: string
  authorId: string
  createdAt: string
  lines: AttributedLine[]
  added: number
  removed: number
}

/** Longest-common-subsequence match between two lists of non-blank lines. Returns, for each line of `b`, the matching index in `a` (or -1). */
function match(a: string[], b: string[]): number[] {
  const n = a.length
  const m = b.length
  const dp: Uint16Array[] = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1))
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
  const out = new Array<number>(m).fill(-1)
  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (a[i] === b[j]) out[j++] = i++
    else if (dp[i + 1][j] >= dp[i][j + 1]) i++
    else j++
  }
  return out
}

/** For every version, which version each line came from, so the latest plan can show where every rule originated. */
export function buildVersionViews(versions: PlanVersion[]): VersionView[] {
  const views: VersionView[] = []
  versions.forEach((ver, idx) => {
    const raw = stripSectionIds(ver.markdown).replace(/\s+$/g, '').split('\n')
    const prev = idx > 0 ? views[idx - 1].lines : []
    const prevIdx: number[] = []
    prev.forEach((l, i) => l.text.trim() && prevIdx.push(i))
    const curIdx: number[] = []
    raw.forEach((l, i) => l.trim() && curIdx.push(i))
    const matched = idx > 0 ? match(prevIdx.map((i) => prev[i].text.trim()), curIdx.map((i) => raw[i].trim())) : []

    const lines: AttributedLine[] = raw.map((text) => ({ text, v: ver.version }))
    let added = 0
    curIdx.forEach((rawI, k) => {
      const m = idx > 0 ? matched[k] : -1
      if (m >= 0) lines[rawI].v = prev[prevIdx[m]].v
      else added++
    })
    const kept = new Set(matched.filter((x) => x >= 0))
    const removed = idx > 0 ? prevIdx.length - kept.size : 0
    views.push({ version: ver.version, hint: ver.hint, authorId: ver.authorId, createdAt: ver.createdAt, lines, added, removed })
  })
  return views
}

/** How two stack items are compared: by catalog id when there is one, otherwise by lowercase name. */
export const stackKey = (item: StackItem) => (item.catalogId ? `catalog:${item.catalogId}` : `name:${item.name.trim().toLowerCase()}`)

/** For each item in the stack of `upTo` (keyed by `stackKey`), the version that introduced it (v1 = original). */
export function stackOrigins(versions: PlanVersion[], upTo: number): Record<string, number> {
  const origin: Record<string, number> = {}
  for (const v of versions) {
    if (v.version > upTo) break
    const now = new Set(v.stack.map(stackKey))
    for (const k of Object.keys(origin)) if (!now.has(k)) delete origin[k]
    for (const item of v.stack) if (!(stackKey(item) in origin)) origin[stackKey(item)] = v.version
  }
  return origin
}

/** Same items with the same reasons (order does not matter). */
export const sameStack = (a: StackItem[], b: StackItem[]) =>
  a.length === b.length && a.every((x) => b.some((y) => stackKey(y) === stackKey(x) && (y.why ?? '') === (x.why ?? '')))

/** Numbers the items 0..n-1 in their current order. */
export const withPositions = (items: StackItem[]): StackItem[] => items.map((s, position) => ({ ...s, position }))
