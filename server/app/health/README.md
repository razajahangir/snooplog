Tells a monitor whether the API and its database work, and which commit is running.
Entry: `api.py` router (`GET /api/health`); `service.py` for the cached database check.
Depends on: `db`, `config`.
