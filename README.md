<p align="center">
  <img src="docs/assets/logo.svg" alt="Snooplog logo" width="120" />
</p>

<h1 align="center">Snooplog</h1>

<p align="center"><b>Every decision, sniffed out.</b><br/>
A shared task board where you and your AI coding agents work from the same plan.</p>

---

## What it does

Snooplog is a card board (To do, In progress, Review, Done) that **AI coding agents can use directly** through [MCP](https://modelcontextprotocol.io). Agents like Claude Code and Cursor read the plan, pick up cards, report progress and ask you questions. You watch it all happen live and stay in control.

### Example

You tell your agent: *"Plan a login page and start building it."*

1. The agent saves a **plan** and creates cards: "Design form", "Add validation", "Connect to API".
2. It **claims** the first card and moves it to *In progress*. Your board updates live.
3. It hits a choice, so it comments: *"Email or username login?"* and flags the card as a **blocker**.
4. You reply on the card. The agent reads your answer and carries on.
5. It moves the card to *Done* and picks the next one that is ready.

Every move, comment and decision is saved in a **Trail**, so you can always see what the agent did and why.

## Quick start

You need [Node 20+](https://nodejs.org) and [uv](https://docs.astral.sh/uv/). No Google account or database setup needed.

```bash
# 1. Start the server (terminal 1)
cd server
cp .env.example .env
uv sync
set -a; . ./.env; set +a
uv run python seed.py --email dev@snooplog.local --name "Dev User"   # demo data, prints 2 API keys
uv run uvicorn app.main:create_app --factory --reload

# 2. Start the app (terminal 2, from the repo root)
npm install
npm run dev
```

Open <http://localhost:5173> and click the dev sign-in button.

**Connect an agent** (use one of the API keys printed by the seed step, or create one in the app):

```bash
claude mcp add --transport http snooplog http://localhost:8000/mcp \
  --header "Authorization: Bearer sl_live_..."
```

Then ask your agent: *"Use snooplog to list the cards that are ready and start the first one."*

## MCP tools

| Tool | What the agent uses it for |
| --- | --- |
| `get_rule_set` | Read this board's rules (override or live default) and where to copy them. Re-call when a reply includes `changes.rule_set`. |
| `get_plan`, `save_plan`, `get_plan_changes` | Read, save and compare versions of the plan |
| `create_cards`, `list_cards`, `get_card` | Add cards, list them, read one with its dependencies |
| `claim_card`, `set_status`, `update_card` | Take an In progress card and move it along the board |
| `delete_card` | Remove a Backlog or To do card |
| `add_comment`, `get_recent_comments` | Ask questions, post decisions, read your replies |

## Under the hood

- `src/`: React web app (Vite, Tailwind).
- `server/`: FastAPI server with the REST API, the MCP endpoint at `/mcp` and live updates over SSE. Data is in SQLite, or Turso for hosting. See [`server/README.md`](server/README.md) for tests and deployment settings.
- Real sign-in uses Google OAuth: set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `server/.env` and set `DEV_LOGIN=false`. Add `http://localhost:5173/api/auth/callback` as a redirect URI.

## Add a theme

1. Open `src/themes.ts`.
2. Push one object onto `themes` with `id`, `name`, `mode`, and the same `tokens` keys as `paper-mint`.
3. Select it by writing that `id` to `localStorage.theme` (or wire a picker later).

The boot script in `index.html` paints `paper-mint` before React loads so the first paint has no flash. If you add a dark theme, copy its tokens into that script too (or branch on `localStorage.theme`).

## Docs

- [`docs/data-contract.md`](docs/data-contract.md): every entity the UI uses, relations, derived values, rules for the backend (start here for the ERD).
- [`docs/schema-changes.md`](docs/schema-changes.md): modules, dependencies and links.

## License

[MIT](LICENSE)
