Cards: create, edit, move, claim, dependencies, and the agent-facing operations.
Entry: `api.py` for REST; `mcp.py` for agent tools; `service.py` for writes.
Depends on: `db`, `events`, `boards`, `keys`, `comments`. Agent create, finish, and updates live in `agent_create.py`, `agent_finish.py`, and `agent_updates.py`. Check SQL is in `acceptance_queries.py`.
