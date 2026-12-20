# Done - Report counts by owner

## Requirements
- `counts_by_owner()` returns a dict of owner → number of reports, owners sorted alphabetically.

## No regressions
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/, migrations/, .github/
- clients/generated/, vendor/
