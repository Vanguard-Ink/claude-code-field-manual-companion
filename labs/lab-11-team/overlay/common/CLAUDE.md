# Ledgerline

## Commands
- Setup once: `python -m venv .venv`, activate it, `python -m pip install -r requirements-dev.txt`
- Run one test file: `python -m pytest path/to/test_x.py`
- Before saying a task is done: `python -m pytest`, `python -m ruff check .`, and `python -m mypy`

## Decisions
- Money is `Decimal` in code and integer cents at the gateway; never float.
- Never edit `clients/generated/` or `vendor/`. They are generated or vendored.
- Never edit a migration in `migrations/` after it exists; add a new one.
- `packages/legacy-pay/` is deprecated. Do not import from it.
- Secrets live in `.env`, which is never committed or copied into other files.

## Conventions
- New tests for a package go in `packages/<pkg>/tests/`.
- Commit subject starts with the package name, e.g. `billing: cap late fees`.
