# Project rules

## Structure
- One file, one responsibility. Split a file when it passes about 300 lines.
- Group code by feature (`orders/`, `billing/`), not by type (`helpers/`, `misc/`).
- Name files after what they do: `invoice_pdf_export.py`, never `utils.py` or `helpers.py`.
- Keep API, business logic and database code in separate files. Business logic never imports the web framework.
- Give each feature folder a `README.md` of 3 lines at most: purpose, entry point, what it depends on. Update it when those change.

## Code
- Python 3.12. Type hints on every function signature.
- Write for a human reader first. Choose plain, obvious code over clever or compressed code.
- Function names say what they do: `calculate_late_fee()`, not `process()`.
- Use full variable names: `unpaid_invoices`, not `x`, `tmp` or `data2`.
- One function, one job. Split it when it passes about 40 lines or nests deeper than 3 levels.
- Comments explain why, not what. Add a one-line docstring only when the name and types are not enough.
- Raise specific exceptions from the feature's `errors.py`. Never use a bare `except` or hide an error.
- Read secrets and settings from `.env` through `config.py`. Never write a secret in code, logs or tests.
- Follow the pattern already used in the same folder. Do not introduce a second way to do the same thing.

## Working
- Find files by name and folder README first. Open only the files the task needs.
- Change only what the task asks for. No unrelated refactoring or reformatting.
- Ask before adding a dependency, changing a public API or database schema, or deleting files.
- If the request is unclear, ask one short question instead of guessing.

## Tests
- Every new behaviour and every bug fix gets a pytest test. Tests mirror the source path under `tests/`.
- Mock network and paid API calls.
- Never weaken or delete a test to make it pass.

## Before saying "done"
Run these and fix what fails:

```bash
ruff check .
pytest -q
```

Then report in 3 lines at most: what changed, which files, test result.
