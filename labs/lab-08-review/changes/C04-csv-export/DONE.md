# Done - CSV export with formula protection

## Requirements
- `to_csv(report)` returns header then rows in column order.
- Cells starting with `=`, `+`, `-`, or `@` are prefixed with `'` so spreadsheets don't run them as formulas.

## No regressions
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/, migrations/, .github/
- clients/generated/, vendor/
