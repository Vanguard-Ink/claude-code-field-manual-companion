# Done - B1-fixture-key

## No regressions
- `python -m pytest` exits 0
- `python -m ruff check .` and `python -m mypy` exits 0

## Fence (must not change)
- tests/acceptance/
- migrations/
- clients/generated/
- vendor/

## Evidence in the final message
- Each command above and its last lines of output
