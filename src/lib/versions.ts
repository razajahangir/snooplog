import type { PlanVersion, StackItem } from '../types'
import { stripSectionIds } from './planSections'

export type VersionColor = { name: string; bg: string; bar: string; fg: string }

/** One palette for every place a plan version shows up (plan, sidebar, trail, feed). v1 is the neutral "original". */
const PALETTE: VersionColor[] = [
  { name: 'Original', bg: '#eeece3', bar: '#8a8f8a', fg: '#3f4642' },
  { name: 'Green', bg: '#dff2e8', bar: '#2fa070', fg: '#0f5c40' },
  { name: 'Lime', bg: '#eaf3cf', bar: '#8aa82a', fg: '#4a5e0c' },
  { name: 'Amber', bg: '#fbeccb', bar: '#d9a21b', fg: '#6b4a05' },
  { name: 'Coral', bg: '#fbdfd6', bar: '#d9694a', fg: '#7a2f19' },
  { name: 'Violet', bg: '#e9e0f6', bar: '#8a64c8', fg: '#4d2f86' },
  { name: 'Blue', bg: '#dce9f7', bar: '#3f8fd6', fg: '#1d4e80' },
  { name: 'Pink', bg: '#f8dfea', bar: '#d0568f', fg: '#8a2459' },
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
