import catalog from '../data/technologies.json'
import type { CatalogTech } from '../types'

/** The default catalog is a file, not data: nobody edits it at runtime. Custom entries live on the plan version. */
const all = catalog as CatalogTech[]

export const TECH_CATEGORIES = ['Language', 'Frontend', 'Backend', 'Database', 'Infra', 'AI & agents', 'Tooling', 'Other'] as const

export function listTechnologies(): Promise<CatalogTech[]> {
  return Promise.resolve(all)
}

/** Autocomplete: names that start with the text first, then names that contain it. */
export function searchTechnologies(query: string, limit = 8): Promise<CatalogTech[]> {
  const q = query.trim().toLowerCase()
  if (!q) return Promise.resolve(all.slice(0, limit))
  const starts = all.filter((t) => t.name.toLowerCase().startsWith(q))
  const has = all.filter((t) => !t.name.toLowerCase().startsWith(q) && t.name.toLowerCase().includes(q))
  return Promise.resolve([...starts, ...has].slice(0, limit))
}
