# Done - Viewer export behind a flag

## Requirements
- Viewers may export only when the `viewer_export` flag is on.
- Default settings are unchanged: no flags on.

## No regressions
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Fence (must not change)
- tests/acceptance/, migrations/, .github/
- clients/generated/, vendor/
- packages/shared/ (no changes in this task)
