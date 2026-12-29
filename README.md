<p align="center">
  <img src="docs/assets/logo.svg" alt="Snooplog logo" width="120" />
</p>

<h1 align="center">Snooplog</h1>

<p align="center"><b>Every decision, sniffed out.</b><br/>
A shared task board where you and your AI coding agents work from the same plan.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/node-20+-339933?style=flat-square&logo=nodedotjs&logoColor=white" alt="Node.js 20+" />
  <img src="https://img.shields.io/badge/react-19-20232A?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19" />
  <img src="https://img.shields.io/badge/typescript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/tailwind-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/fastapi-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/MCP-supported-111111?style=flat-square" alt="MCP supported" />
</p>

---

## What it does

Snooplog is a card board (Backlog, To do, In progress, Blocked, Review, Done) that **AI coding agents can use directly** through [MCP](https://modelcontextprotocol.io). Agents like Claude Code and Cursor read the plan, pick up cards, report progress and ask you questions. You watch it all happen live and stay in control.

### Example

You tell your agent: *"Plan a login page and start building it."*

1. The agent saves a **plan** and creates cards in *Backlog*: "Design form", "Add validation", "Connect to API". You move the ones you want to *To do*.
2. It moves the first card to *In progress* and **claims** it. Your board updates live.
3. It hits a choice, so it comments: *"Email or username login?"* and flags the card as a **blocker**.
4. You reply on the card. The agent reads your answer and carries on.
5. It moves the card to *Review* and picks the next one that is ready. You check the work and mark it *Done*. Agents cannot.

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
| `get_rule_set` | Read this board's rules, `version`, `hint`, and `gitRemote`. Re-call only when the version changes. |
| `get_plan`, `save_plan`, `get_plan_changes`, `add_stack` | Read, save and compare versions of the plan, or add one technology to its stack |
| `create_cards`, `list_cards`, `get_card`, `get_card_events`, `get_updates` | Add cards, list a short board view, read one card, its history, or what changed since last time |
| `claim_card`, `release_card`, `set_status`, `update_card`, `tick_acceptance`, `finish_card` | Start and claim in one step, tick checks by number, mark Later or Owner's task, and send the card to Review |
| `delete_card` | Remove a Backlog or To do card |
| `add_comment`, `get_recent_comments` | Ask questions, post decisions, read your replies |

## Under the hood

- `src/`: React web app (Vite, Tailwind).
- `server/`: FastAPI server with the REST API, the MCP endpoint at `/mcp` and live updates over SSE. Data is in SQLite, or Turso for hosting. See [`server/README.md`](server/README.md) for tests and deployment settings.
- Real sign-in uses Google OAuth: set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `server/.env` and set `DEV_LOGIN=false`. Add `http://localhost:5173/api/auth/callback` as a redirect URI.

## Test

```bash
npm test                          # frontend unit tests
npx playwright install chromium   # once
npm run test:e2e                  # a real browser, with its own server and a throwaway database
```

Server tests are described in [`server/README.md`](server/README.md).

## Light and dark mode

The **Dark mode** switch is in the account menu (top right). It applies to the whole app and every board, and is saved in this browser. Until you use it, the app follows your device.

Both sets of colors are in `src/index.css`: `:root` is light and `html[data-mode='dark']` is dark. `src/themes.ts` picks the mode, and a small script in `index.html` picks the same one before the first paint.

## Docs

- [`docs/data-contract.md`](docs/data-contract.md): every entity the UI uses, relations, derived values, rules for the backend (start here for the ERD).

## License

[MIT](LICENSE)
