import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal } from '../../components/Modal'
import { useApp } from '../../store/app'

/** Asks for the account's email before deleting everything. */
export function DeleteAccountModal({ open, onClose, email }: { open: boolean; onClose: () => void; email: string }) {
  const deleteAccount = useApp((s) => s.deleteAccount)
  const toast = useApp((s) => s.toast)
  const nav = useNavigate()
  const [typed, setTyped] = useState('')
  const [working, setWorking] = useState(false)
  const matches = typed.trim().toLowerCase() === email.toLowerCase()

  const close = () => {
    setTyped('')
    onClose()
  }

  const submit = async () => {
    if (!matches || working) return
    setWorking(true)
    try {
      await deleteAccount()
      nav('/')
    } catch (err) {
      toast(err instanceof Error ? err.message : 'Could not delete the account.', 'warn')
      setWorking(false)
    }
  }

  return (
    <Modal open={open} onClose={close} title="Delete account">
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault()
          void submit()
        }}
      >
        <p className="text-[13px] text-muted">
          This permanently deletes your account and all your boards, with their cards, comments, plans and API keys.
          Connected agents stop working. Type <span className="font-medium text-foreground">{email}</span> to confirm.
        </p>
        <input
          autoFocus
          type="email"
          autoComplete="off"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          placeholder={email}
          aria-label="Your email"
          className="field"
        />
        <div className="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
          <button
            type="button"
            onClick={close}
            className="inline-flex min-h-11 items-center justify-center rounded-full bg-bubble px-4 text-[13px] font-medium text-muted transition-colors hover:bg-hover hover:text-foreground sm:min-w-[96px]"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={working || !matches}
            className="inline-flex min-h-11 items-center justify-center rounded-full bg-danger px-5 text-[13px] font-medium text-primary-fg hover:opacity-90 disabled:opacity-40 sm:min-w-[160px]"
          >
            {working ? 'Deleting…' : 'Delete forever'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
