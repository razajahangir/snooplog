import { expect, it, vi } from 'vitest'
import { ApiError, api } from './api'

const answer = (response: Response) => {
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(response)
  vi.stubGlobal('fetch', fetch)
  return fetch
}

it('sends JSON with the session cookie', async () => {
  const fetch = answer(Response.json({ id: '1' }))
  await expect(api.post('/boards', { name: 'A' }, { 'Idempotency-Key': 'k' })).resolves.toEqual({ id: '1' })
  expect(fetch).toHaveBeenCalledWith('/api/boards', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': 'k' },
    body: '{"name":"A"}',
  })
})

it("passes on the server's own message", async () => {
  answer(Response.json({ code: 'claim_locked', message: 'Someone holds this card.' }, { status: 409 }))
  const error = await api.get('/cards/1').catch((e: unknown) => e)
  expect(error).toBeInstanceOf(ApiError)
  expect(error).toMatchObject({ status: 409, code: 'claim_locked', message: 'Someone holds this card.' })
})

it('copes with an error page that is not JSON', async () => {
  answer(new Response('<html>Bad gateway</html>', { status: 502 }))
  await expect(api.get('/boards')).rejects.toMatchObject({ status: 502, message: 'Request failed (502)' })
})

it('accepts an empty answer', async () => {
  answer(new Response(null, { status: 204 }))
  await expect(api.delete('/me')).resolves.toBeUndefined()
})
