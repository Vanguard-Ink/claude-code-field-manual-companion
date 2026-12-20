# Done - <task title>

## Target
- The frozen acceptance test fails on the base.
- The same test passes after the change.

## No regressions
- Run python -m pytest from the sample app root.
- Run python -m ruff check packages tests.
- Run python -m mypy using the pinned configuration.

## Fence
- Document exactly which paths may change.
- Protect tests, runner and test discovery configuration.

## Evidence
- Base SHA, result tree digest and independent test exits.
- Acceptance results and changed file list.
- Record a blocked or error outcome when evidence is missing.
