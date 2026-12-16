import { Link } from 'react-router-dom'
import { EmptyState } from './EmptyState'

export function NotFound({ what = 'page' }: { what?: string }) {
  return (
    <EmptyState
      title={`We couldn't find that ${what}`}
      body="The link may be old, or the board was removed."
      action={
        <Link to="/" className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg hover:opacity-90">
          Back to boards
        </Link>
      }
    />
  )
}
