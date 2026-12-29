import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { useApp } from '../../store/app'
import { DeleteAccountModal } from './DeleteAccountModal'

const deleteAccount = vi.fn<() => Promise<void>>()

beforeEach(() => {
  deleteAccount.mockReset().mockResolvedValue()
  useApp.setState({ deleteAccount, toasts: [] })
  render(
    <MemoryRouter>
      <DeleteAccountModal open onClose={() => {}} email="me@example.com" />
    </MemoryRouter>,
  )
})
afterEach(cleanup)

const button = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Delete forever' })

it('deletes nothing until the whole email is typed', async () => {
  await userEvent.type(screen.getByLabelText('Your email'), 'me@example.co{Enter}')
  expect(button().disabled).toBe(true)
  expect(deleteAccount).not.toHaveBeenCalled()
})

it('deletes the account once the email matches', async () => {
  await userEvent.type(screen.getByLabelText('Your email'), 'Me@Example.com')
  await userEvent.click(button())
  expect(deleteAccount).toHaveBeenCalledOnce()
})

it('says so when the server refuses, and lets you try again', async () => {
  deleteAccount.mockRejectedValue(new Error('The database is not reachable right now.'))
  await userEvent.type(screen.getByLabelText('Your email'), 'me@example.com{Enter}')
  expect(useApp.getState().toasts.map((toast) => toast.message)).toEqual(['The database is not reachable right now.'])
  expect(button().disabled).toBe(false)
})
