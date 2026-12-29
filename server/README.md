# Snooplog server

One FastAPI app: a REST API under `/api`, an MCP server at `/mcp`, and live board updates over SSE.
Business rules live in feature folders (`app/cards/`, `app/boards/`, …) and are shared by REST and MCP. Data is in SQLite or Turso (libsql).
With Turso, every save goes straight to it over HTTP: a request only succeeds once Turso has the change, and the server keeps nothing on disk. Put the Turso database in the region the server runs in, because one save is several round trips.

## Run

```bash
cp .env.example .env        # then fill in SECRET_KEY and the Google OAuth values
uv sync
set -a; . ./.env; set +a
uv run uvicorn app.main:create_app --factory --reload
uv run python seed.py --email you@gmail.com --name "You"   # optional demo data, prints two API keys
```

Migrations in `migrations/` are applied on startup. Docker: `docker build -t snooplog-server .`

## Test

```bash
uv run pytest
uv run ruff check . && uv run mypy app tests scripts seed.py
```

Tests run on a local file and on a fake Turso. To also run them on a real server, as CI does (its tables are dropped):

```bash
docker run --rm -d -p 127.0.0.1:18080:8080 ghcr.io/tursodatabase/libsql-server:latest
TURSO_TEST_URL=http://127.0.0.1:18080 uv run pytest
```

GitHub Actions runs ruff, pytest, mypy, pip-audit, gitleaks, semgrep, the frontend lint/build, and a Docker build on every push and pull request. A Render deploy runs only when a tag on `main` is pushed and every check has passed. After deploy, the workflow waits until `GET /api/health` is 200 and reports the new commit. Render Auto-Deploy stays off.

## Deploy

1. Create or sync the `snooplog-server` web service from [`render.yaml`](../render.yaml). Keep Auto-Deploy off. Render builds only the `server/` directory (`rootDir: server`).
2. Set production env vars on the service: `SECRET_KEY` (at least 32 random characters), Turso `DATABASE_URL` and `DATABASE_AUTH_TOKEN`, `FRONTEND_URL`, `ALLOWED_HOSTS`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `COOKIE_SECURE=true`.
3. Copy the service Deploy Hook URL into the GitHub Actions secret `RENDER_DEPLOY_HOOK_URL`.
4. Push a tag. After the checks pass, the workflow asks Render to deploy that commit.

The first boot fails until `SECRET_KEY` is set. With `COOKIE_SECURE=true` it must be at least 32 random characters.

## Monitoring

`GET /api/health` needs no sign-in. It answers 200 when the database works and 503 when it does not. Point an uptime check at `https://app.snooplog.dev/api/health` with a timeout of at least 90 seconds, because a sleeping free Render service takes about a minute to wake. It sleeps after 15 idle minutes, so a check every 10 minutes keeps it awake.

Unexpected errors go to Sentry when `SENTRY_DSN` is set here and `VITE_SENTRY_DSN` is set in the Cloudflare build. No personal data, request content or variables are sent (`app/error_reporting.py`, `src/lib/errorReporting.ts`).

Sentry also gets one record per request, except health checks and live streams (`app/request_timings.py`). It has the route or agent tool, the status, the duration, and these numbers:

| Number | High means |
| --- | --- |
| `snooplog.db_ms`, `snooplog.db_trips` | The database or the network to it is slow, or there are too many trips |
| `snooplog.db_busy_retries` | Something else was writing to the database |
| `snooplog.save_queue_ms` | The request waited for another save on this server |
| `snooplog.server_paused_ms` | Render paused the server for using too much processor time |
| `snooplog.server_cpu_ms` | Processor time the whole server used meanwhile |

## Backups

`scripts/turso_backup.py` makes a checked copy of the Turso database and restores it into a new one. See [`docs/restore.md`](../docs/restore.md).

## Connect an agent

Create an API key in the app (or use a seeded one), then point the agent at `/mcp` with the key as a bearer token:

```bash
claude mcp add --transport http snooplog http://localhost:8000/mcp \
  --header "Authorization: Bearer sl_live_..."
```

Tools: `get_rule_set`, `get_plan`, `save_plan`, `get_plan_changes`, `create_cards`, `list_cards`, `get_card`,
`claim_card`, `release_card`, `set_status`, `update_card`, `tick_acceptance`, `finish_card`, `get_updates`,
`delete_card`, `add_comment`, `get_recent_comments`. Every reply is
`{ data, notifications?, changes? }`. Mutation tools return a short result; `get_card` stays the full read.
`list_cards` returns key, title, status, and check progress. `changes` is a one-shot ping after a plan or
rule-set write (`get_plan` / `get_rule_set` to sync). `notifications.updates` means call `get_updates`.
