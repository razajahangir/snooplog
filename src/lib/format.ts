export function prettyKey(key: string) {
  const m = key.match(/^([A-Z]+)-(\d+)$/i)
  if (!m) return key
  return `${m[1]}-${m[2].padStart(2, '0')}`
}
