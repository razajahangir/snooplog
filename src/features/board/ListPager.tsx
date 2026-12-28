import { ChevronLeft, ChevronRight } from 'lucide-react'

function pageWindow(current: number, total: number): (number | '…')[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const out: (number | '…')[] = [1]
  const from = Math.max(2, current - 1)
  const to = Math.min(total - 1, current + 1)
  if (from > 2) out.push('…')
  for (let i = from; i <= to; i++) out.push(i)
  if (to < total - 1) out.push('…')
  out.push(total)
  return out
}

export function ListPager({
  current,
  pages,
  onPage,
}: {
  current: number
  pages: number
  onPage: (page: number) => void
}) {
  if (pages <= 1) return null
  return (
    <nav className="mt-4 flex items-center justify-between gap-3" aria-label="Pagination">
      <button
        type="button"
        disabled={current === 1}
        onClick={() => onPage(current - 1)}
        className="inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-[10px] border border-line bg-surface px-3 text-[13px] text-foreground hover:bg-hover disabled:opacity-50 disabled:hover:bg-surface md:h-9"
      >
        <ChevronLeft className="h-4 w-4" />
        <span className="hidden sm:inline">Previous</span>
      </button>
      <div className="flex items-center gap-1">
        {pageWindow(current, pages).map((p, i) =>
          p === '…' ? (
            <span key={`gap-${i}`} className="px-1 text-subtle">
              …
            </span>
          ) : (
            <button
              key={p}
              type="button"
              aria-current={p === current ? 'page' : undefined}
              onClick={() => onPage(p)}
              className={`h-11 min-w-11 rounded-[10px] border px-2 font-mono text-[13px] md:h-9 md:min-w-9 ${
                p === current ? 'border-primary bg-primary text-primary-fg' : 'border-line bg-surface text-foreground hover:bg-hover'
              }`}
            >
              {p}
            </button>
          ),
        )}
      </div>
      <button
        type="button"
        disabled={current === pages}
        onClick={() => onPage(current + 1)}
        className="inline-flex h-11 min-w-11 items-center justify-center gap-1 rounded-[10px] border border-line bg-surface px-3 text-[13px] text-foreground hover:bg-hover disabled:opacity-50 disabled:hover:bg-surface md:h-9"
      >
        <span className="hidden sm:inline">Next</span>
        <ChevronRight className="h-4 w-4" />
      </button>
    </nav>
  )
}
