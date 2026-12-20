# Done - Name the fee constants

## Requirements
- Replace the magic minimum-fee number in fees.py with a named constant; no behavior change.

## No regressions
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/, migrations/, .github/
- clients/generated/, vendor/
