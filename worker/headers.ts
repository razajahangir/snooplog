/** Browser protections for the static app. Proxied /api and /mcp keep the API's own headers. */

// sha256 of the inline theme script in index.html. Update this if that script changes.
const THEME_SCRIPT_HASH = "'sha256-JjKp89GiSiFEqJgfFcYpqgwDVrD2VG5M6t0O4pwMK0M='"

export const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  // Cloudflare injects its Web Analytics beacon on the proxied app host.
  `script-src 'self' ${THEME_SCRIPT_HASH} https://static.cloudflareinsights.com`,
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' https://fonts.gstatic.com",
  "img-src 'self' data: https://*.googleusercontent.com",
  // Crash reports go to Sentry. Its address depends on the region of the account.
  "connect-src 'self' https://*.ingest.sentry.io https://*.ingest.us.sentry.io https://*.ingest.de.sentry.io",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ')

export function withSecurityHeaders(response: Response): Response {
  const headers = new Headers(response.headers)
  headers.set('X-Content-Type-Options', 'nosniff')
  headers.set('X-Frame-Options', 'DENY')
  headers.set('Referrer-Policy', 'same-origin')
  headers.set('Content-Security-Policy', CONTENT_SECURITY_POLICY)
  headers.set('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers })
}
