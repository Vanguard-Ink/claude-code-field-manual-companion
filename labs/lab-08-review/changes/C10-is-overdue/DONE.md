# Done - Overdue check

## Requirements
- `is_overdue(due, today)` is true only when today is after the due date.

## No regressions
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/, migrations/, .github/
- clients/generated/, vendor/
