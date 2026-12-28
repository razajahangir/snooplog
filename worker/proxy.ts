const API_ORIGIN = 'https://api.snooplog.dev'

export function isBackendPath(pathname: string): boolean {
  return pathname === '/mcp' || pathname.startsWith('/mcp/') || pathname === '/api' || pathname.startsWith('/api/')
}

/** Forward /api and /mcp to the live API. The browser stays on app.snooplog.dev, so the session cookie does too. */
export async function proxyToApi(request: Request): Promise<Response> {
  const url = new URL(request.url)
  const target = new URL(`${url.pathname}${url.search}`, API_ORIGIN)
  const headers = new Headers(request.headers)
  headers.delete('host')
  headers.delete('x-forwarded-for')
  headers.set('X-Forwarded-Host', url.host)
  headers.set('X-Forwarded-Proto', url.protocol.replace(':', ''))
  const connecting = request.headers.get('cf-connecting-ip')
  if (connecting) headers.set('cf-connecting-ip', connecting)
  const init: RequestInit = { method: request.method, headers, redirect: 'manual' }
  if (request.method !== 'GET' && request.method !== 'HEAD') init.body = request.body
  return fetch(target, init)
}
