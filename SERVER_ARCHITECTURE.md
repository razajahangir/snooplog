# Server architecture

Security-oriented map of the FastAPI process in `server/`: entry points, middleware, auth, locks, and trust boundaries. Companion to [`server/README.md`](server/README.md) and [`docs/data-contract.md`](docs/data-contract.md).

The web UI is a separate Vite app (`FRONTEND_URL`, default `http://localhost:5173`). This process does **not** serve static frontend assets.

---

## Process model

Default deploy is **one uvicorn worker** (`server/Dockerfile` CMD, no `--workers`). One asyncio event loop handles all HTTP, MCP, and SSE. Blocking work (DB, DNS) runs via thread pool / locks and can stall that loop for every client.

```
                    ┌─────────────────────────────────────┐
  browsers /        │  single uvicorn worker (1 process)  │
  agents  ─────────►│  asyncio event loop                 │
                    │    ├─ REST /api                     │
                    │    ├─ MCP  /mcp                     │
                    │    └─ SSE  /api/boards/{id}/stream  │
                    │  Database                           │
                    │    ├─ write lock (_lock)  1 writer  │
                    │    └─ read lock (_read_lock)        │
                    └─────────────────────────────────────┘
```

| Lock | Used by | Effect if held long |
| --- | --- | --- |
| `_lock` (write) | `db.transaction()` — POST/PUT/PATCH/DELETE, MCP tools | All writers queue; Turso sync also takes it |
| `_read_lock` | `db.read_transaction()` — GET/HEAD (when a reader conn exists) | Concurrent GETs serialize on the reader connection |
| Event loop | ASGI middleware + handlers | A tight sync spin (e.g. bad body read) freezes REST, MCP, and SSE until restart |

GET/HEAD take the read path so they do not sit behind a slow write. Writes still publish SSE only **after commit** (`tx.after_commit` → `events.publish`).

---

## Request flow

Starlette stacks middleware in **reverse registration order**. Last registered runs first.

```
 Client
   │
   ▼
 protect          rate-limit /api (by socket IP); body ≤ 6MB (Content-Length or chunked drain);
                  security headers on the way out (CSP, nosniff, frame-deny, HSTS if secure)
   │
   ▼
 TrustedHost      Host must be localhost / 127.0.0.1 / test / ALLOWED_HOSTS / FRONTEND_URL host
   │
   ▼
 CORS             allow_origins = [FRONTEND_URL], credentials on
   │
   ▼
 SessionMiddleware  short-lived Authlib OAuth "state" cookie only (not the login session)
   │
   ▼
 Routes           /api/* routers  │  mount → FastMCP streamable HTTP (/mcp)
   │
   ▼
 auth + services  cookie session or Bearer API key → ownership checks → SQL (parameterised)
   │
   ▼
 DB / SSE         commit → optional publish to in-process SSE queues
```

| Layer | Role |
| --- | --- |
| **protect** | `/api/auth/*` ≤ 30 req/min/IP; other `/api` ≤ 1500/min/IP. Mutating requests: reject oversize before handlers. Chunked/missing `Content-Length`: drain with disconnect abort (no spin). |
| **TrustedHost** | Reject wrong `Host` headers. |
| **CORS** | Browser origin allowlist. |
| **SessionMiddleware** | OAuth handshake state only. Login identity is `sl_session` (server-side row). |

`/mcp` is **not** under the `/api` rate bucket; MCP applies its own per-key limits inside the tool wrapper.

---

## Entry points

| Surface | Paths (summary) | Who |
| --- | --- | --- |
| **Auth** | `GET /api/auth/login`, `/api/auth/callback`, `POST /api/auth/logout`; `GET /api/me`, `/api/users` | Browser |
| **DEV_LOGIN** | `GET /api/auth/dev-login` | Local test only (`DEV_LOGIN=true` + localhost `FRONTEND_URL`). Intentional; out of scope for hardening. |
| **Boards** | `/api/boards`, modules, archive, events list, `/api/actors` | Session |
| **Cards** | `/api/boards/{id}/cards`, `/api/cards/{id}`, move, claim, dependencies | Session |
| **Comments** | board/card comment lists, create, resolve | Session |
| **Plans** | `/api/boards/{id}/plan`, `/plan/versions`, `/api/technologies` | Session |
| **Rule sets** | `/api/rule-set`, `/api/boards/{id}/rule-set` | Session (per-user default + board override) |
| **Keys** | list/create/revoke/labels/test under `/api/keys` and `/api/boards/{id}/keys` | Session |
| **SSE** | `GET /api/boards/{id}/stream` | Session; ≤ 25 streams/board |
| **MCP** | `POST` (streamable HTTP) at `/mcp` | `Authorization: Bearer sl_live_...` |
| **Docs** | `/docs`, `/openapi.json` | Off when `COOKIE_SECURE=true` |
| **Static UI** | — | Not served here |

Business rules live in `app/services/` and are shared by REST and MCP.

---

## Auth flow

```
 Browser                         Agent
    │                              │
    ├─ Google OAuth (planned)      ├─ Bearer sl_live_...
    │  login → callback →          │  hash lookup, not revoked
    │  sessions row + sl_session   │  actor = key's agent
    │  cookie (HttpOnly, lax,      │  label scope / all_labels
    │  Secure if COOKIE_SECURE)    │
    ├─ DEV_LOGIN (local only)      └─ tool wrapper: bad-key lockout,
    └─ current_user / current_actor     300 req/min per key, write tx
```

- **Humans:** cookie → `sessions` join `users` → board **owner** checks on every board-scoped route.
- **Agents:** key → board + optional label filter; `save_plan` requires `all_labels`. Leaving **Blocked** is only the claiming agent (or any human in the UI).
- **OAuth:** Authlib + Google OIDC; `email_verified is False` rejected; avatar must be `https://`.

---

## Exit points (external systems)

| Exit | Status | Risk note |
| --- | --- | --- |
| **SQLite / Turso (libsql)** | Active | Sole durable store; parameterised SQL; remote sync thread takes write lock |
| **DNS (`socket.getaddrinfo`)** | Active in `validate_git_remote` | Resolves host when **storing** a board remote; can block while write lock is held |
| **`git` / `ls-remote` subprocess** | **Removed** | Remotes are validated and stored only; branches are format-checked, never fetched |
| **SSE to browsers** | Active | In-process queues only (single worker); push after commit |
| **Google OAuth HTTP** | When configured | Token/userinfo during login/callback |

---

## Trust boundaries

Untrusted input enters at the edge; validate before locks and SQL.

```
  [Internet]
      │  body / query / headers / MCP JSON args / cookie
      ▼
  protect (size, rate) ──► models + safe_input + limits ──► services (ownership, SSRF checks)
      │                                                      │
      │  X-Forwarded-For NOT used today                      ▼
      │  rate limit = request.client.host (proxy IP)      parameterised SQL
      ▼
  never trust: Host (TrustedHost), git remote URL (https + public IP/DNS),
               label IDs (board-scoped), rule-set / plan / comment text (caps + safe_input)
```

| Input | Must be validated for |
| --- | --- |
| Request body | Byte cap (6MB); field caps (plan 100KB, comment 10KB, description 5KB); null bytes / script patterns / depth ≤ 10 |
| `Host` | Allowed hosts list |
| Client IP | Rate limits; **no** trusted `X-Forwarded-For` yet (shared proxy IP → shared lockout) |
| MCP tool args | Same models/services as REST; key scope; blocker claim rules |
| Git remote URL | `https://` only, path required, no credentials, block private/loopback/link-local/metadata (literal + resolved) |
| Branch name | Ref format only — no network |
| Background image | `data:` image URL only |
| Session cookie | Signed + server row + expiry |

Ownership: every board/card/key/rule-set route checks the signed-in user owns the resource (or the API key’s board). Cross-tenant IDOR is a primary review target.
