import type { ReactNode } from 'react'

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string
  body: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
      <svg viewBox="0 0 88 48" className="h-12 w-24 text-subtle" aria-hidden>
        <path d="M8 36c8-12 16-18 28-18s18 8 24 8 12-6 20-14" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <circle cx="16" cy="28" r="2.2" fill="var(--brand)" />
        <circle cx="32" cy="22" r="1.8" fill="var(--brand)" />
        <circle cx="48" cy="20" r="1.5" fill="var(--brand)" />
        <circle cx="70" cy="14" r="7" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <path d="M75 19 82 27" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
      </svg>
      <p className="text-[17px] leading-tight font-semibold tracking-[-0.01em]">{title}</p>
      <p className="max-w-xs text-[13px] text-muted">{body}</p>
      {action}
    </div>
  )
}
