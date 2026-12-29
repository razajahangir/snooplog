// @vitest-environment node
import { readFileSync } from 'node:fs'
import { expect, it, vi } from 'vitest'
import { CONTENT_SECURITY_POLICY } from './headers'
import { isBackendPath, proxyToApi } from './proxy'

it('sends only the API and MCP paths to the server', () => {
  expect(['/api', '/api/me', '/mcp', '/mcp/'].every(isBackendPath)).toBe(true)
  expect(['/', '/apian', '/mcpx', '/b/1', '/privacy'].some(isBackendPath)).toBe(false)
})

it('forwards the request without an address the caller made up', async () => {
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response('ok'))
  vi.stubGlobal('fetch', fetch)
  await proxyToApi(
    new Request('https://app.snooplog.dev/api/boards?x=1', {
      headers: { 'X-Forwarded-For': '6.6.6.6', 'CF-Connecting-IP': '203.0.113.9', Cookie: 'sl_session=abc' },
    }),
  )
  const [url, init] = fetch.mock.calls[0]
  const headers = new Headers(init?.headers)
  expect(String(url)).toBe('https://api.snooplog.dev/api/boards?x=1')
  expect(init?.redirect).toBe('manual')
  expect(headers.get('x-forwarded-for')).toBeNull()
  expect(headers.get('cf-connecting-ip')).toBe('203.0.113.9')
  expect(headers.get('cookie')).toBe('sl_session=abc')
})

it('uses the same security policy in the worker and in _headers', () => {
  expect(readFileSync('public/_headers', 'utf8')).toContain(`Content-Security-Policy: ${CONTENT_SECURITY_POLICY}\n`)
})
