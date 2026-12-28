import { withSecurityHeaders } from './headers'
import { isBackendPath, proxyToApi } from './proxy'

interface Env {
  ASSETS: { fetch: (request: Request) => Promise<Response> }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url)
    if (isBackendPath(url.pathname)) return proxyToApi(request)
    return withSecurityHeaders(await env.ASSETS.fetch(request))
  },
}
