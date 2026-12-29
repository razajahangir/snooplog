import { LogOut, Moon, Shield, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { DeleteAccountModal } from '../features/account/DeleteAccountModal'
import { useApp } from '../store/app'
import { useTheme } from '../themes'
import { AnchoredPanel } from './AnchoredPanel'
import { Switch } from './Switch'

/** Avatar button in the top bar: name, email, dark mode, privacy, sign out and account deletion. */
export function AccountMenu() {
  const user = useApp((s) => s.user)
  const signOut = useApp((s) => s.signOut)
  const mode = useTheme((s) => s.mode)
  const setMode = useTheme((s) => s.setMode)
  const [open, setOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const btn = useRef<HTMLButtonElement | null>(null)
  if (!user) return null
  const initials = user.name
    .split(/\s+/)
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()
  return (
    <>
      <button
        ref={btn}
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label="Account menu"
        aria-expanded={open}
        title={user.name}
        className="grid h-11 w-11 shrink-0 place-items-center overflow-hidden rounded-full border border-line bg-veil/40 text-[12px] font-medium text-foreground transition-colors hover:bg-hover md:h-8 md:w-8 md:text-[11px]"
      >
        {user.avatarUrl ? <img src={user.avatarUrl} alt="" className="h-full w-full object-cover" /> : initials}
      </button>
      <AnchoredPanel anchor={btn} open={open} onClose={() => setOpen(false)} align="end" width={220}>
        <div className="p-1.5">
          <div className="px-2.5 py-2">
            <p className="truncate text-[13px] font-medium text-foreground">{user.name}</p>
            <p className="truncate text-[11px] text-subtle">{user.email}</p>
          </div>
          <div className="flex min-h-11 items-center gap-2 px-2.5 text-[13px] text-foreground">
            <Moon className="h-3.5 w-3.5 text-muted" />
            <span className="flex-1">Dark mode</span>
            <Switch checked={mode === 'dark'} onChange={(on) => setMode(on ? 'dark' : 'light')} label="Dark mode" />
          </div>
          <Link
            to="/privacy"
            onClick={() => setOpen(false)}
            className="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-[13px] text-foreground hover:bg-hover"
          >
            <Shield className="h-3.5 w-3.5 text-muted" /> Privacy
          </Link>
          <button
            type="button"
            onClick={() => {
              setOpen(false)
              signOut()
            }}
            className="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-[13px] text-foreground hover:bg-hover"
          >
            <LogOut className="h-3.5 w-3.5 text-muted" /> Sign out
          </button>
          <button
            type="button"
            onClick={() => {
              setOpen(false)
              setDeleting(true)
            }}
            className="flex min-h-11 w-full items-center gap-2 rounded-[8px] px-2.5 text-[13px] text-danger hover:bg-hover"
          >
            <Trash2 className="h-3.5 w-3.5" /> Delete account
          </button>
        </div>
      </AnchoredPanel>
      <DeleteAccountModal open={deleting} onClose={() => setDeleting(false)} email={user.email} />
    </>
  )
}
