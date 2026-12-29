import { useState } from 'react'
import { Link } from 'react-router-dom'
import { brand } from '../../brand'
import { Panel } from '../../components/Panel'
import { Logo } from '../../components/Logo'
import { signInAsDev } from '../../services/users'
import { useApp } from '../../store/app'

/** Sign in with Google. There is one person per board in v1: no teams, invites or roles. */
export function SignIn() {
  const signIn = useApp((s) => s.signIn)
  const [busy, setBusy] = useState(false)
  return (
    <main className="grid min-h-svh place-items-center px-4 py-6">
      <div className="w-full max-w-[400px]">
        <Panel modal className="w-full rounded-[28px] p-7 text-center sm:p-8">
          <div className="mb-6 flex justify-center">
            <Logo />
          </div>
          <h1 className="page-title text-[26px]">Sign in</h1>
          <p className="mt-1.5 text-[13px] text-muted">{brand.tagline}</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setBusy(true)
              void signIn()
            }}
            className="mt-6 inline-flex h-11 w-full items-center justify-center gap-2.5 rounded-full border border-line bg-surface text-[13px] font-medium text-foreground transition-colors hover:bg-hover disabled:opacity-60"
          >
            <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden>
              <path
                fill="currentColor"
                d="M21.35 11.1H12v2.9h5.35c-.5 2.4-2.55 3.9-5.35 3.9a6 6 0 1 1 0-12c1.5 0 2.85.55 3.9 1.45l2.1-2.1A9 9 0 1 0 12 21c5.2 0 8.6-3.65 8.6-8.8 0-.4-.05-.75-.1-1.1z"
              />
            </svg>
            {busy ? 'Signing in…' : 'Sign in with Google'}
          </button>
          {import.meta.env.DEV && (
            <button
              type="button"
              onClick={signInAsDev}
              className="mt-2.5 h-11 w-full rounded-full text-[13px] text-muted transition-colors hover:bg-hover hover:text-foreground"
            >
              Continue as test user (no Google)
            </button>
          )}
          <Link to="/privacy" className="mt-4 inline-block text-[12px] text-muted underline hover:text-foreground">
            Privacy
          </Link>
        </Panel>
      </div>
    </main>
  )
}
