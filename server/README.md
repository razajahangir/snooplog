# Snooplog server

One FastAPI app: a REST API under `/api`, an MCP server at `/mcp`, and live board updates over SSE.
Business rules live in `app/services/` and are shared by REST and MCP. Data is in SQLite or Turso (libsql).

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
uv run ruff check . && uv run mypy app tests seed.py
```

## Connect an agent

Create an API key in the app (or use a seeded one), then point the agent at `/mcp` with the key as a bearer token:

```bash
claude mcp add --transport http snooplog http://localhost:8000/mcp \
  --header "Authorization: Bearer sl_live_..."
```

Tools: `get_rule_set`, `get_plan`, `save_plan`, `get_plan_changes`, `create_cards`, `list_cards`, `get_card`,
`claim_card`, `set_status`, `update_card`, `delete_card`, `add_comment`, `get_recent_comments`. Every reply is
`{ data, notifications?, changes? }`. `changes` is a one-shot ping after a plan or rule-set write (`get_plan` / `get_rule_set` to sync).
