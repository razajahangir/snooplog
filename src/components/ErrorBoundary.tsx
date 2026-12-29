import { Component, type ReactNode } from 'react'
import { reportError } from '../lib/errorReporting'

type Props = {
  /** Where this boundary sits, shown in the message ("the plan editor"). */
  what?: string
  /** Called when the user presses Try again. Use it to reset local state. */
  onRetry?: () => void
  /** Show a compact message (inside a card) instead of a full-page one. */
  compact?: boolean
  children: ReactNode
}

/** A failed render shows a message and a way out, never a blank screen. */
export class ErrorBoundary extends Component<Props, { error: Error | null }> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error) {
    console.error(error)
    reportError(error)
  }

  render() {
    if (!this.state.error) return this.props.children
    const { what = 'this page', onRetry, compact } = this.props
    return (
      <div
        role="alert"
        className={`flex flex-col items-center gap-3 text-center ${compact ? 'px-6 py-12' : 'px-6 py-24'}`}
      >
        <p className="text-[19px] leading-tight font-semibold tracking-[-0.01em]">Something went wrong with {what}</p>
        <p className="max-w-sm text-[13px] text-muted">
          Nothing you saved is lost. Try again, and if it keeps happening reload the page.
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              this.setState({ error: null })
              onRetry?.()
            }}
            className="inline-flex min-h-11 items-center rounded-full bg-primary px-4 text-[13px] font-medium text-primary-fg hover:opacity-90"
          >
            Try again
          </button>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="inline-flex min-h-11 items-center rounded-full border border-line bg-surface px-4 text-[13px] text-muted hover:bg-hover"
          >
            Reload page
          </button>
        </div>
        <p className="max-w-md truncate font-mono text-[11px] text-subtle">{this.state.error.message}</p>
      </div>
    )
  }
}
