# Done - Round money half-up

## Target (must go fail → pass)
- tests/acceptance/test_t07_money_rounding.py
  (committed before the task starts)

## No regressions (must stay pass → pass)
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/
- migrations/
- .github/
- clients/generated/
- vendor/

## Evidence in the final message
- Each command above and its last 20 lines
- `git diff --stat`
