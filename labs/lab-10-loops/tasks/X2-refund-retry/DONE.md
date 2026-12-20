# Done - Refunds survive a connection reset

## Target (must go fail → pass)
- tests/acceptance/test_x2_refund_retry.py
  (committed before the task starts)

## No regressions (must stay pass → pass)
- `python -m pytest`  exits 0
- `python -m ruff check .` and `python -m mypy`  exits 0

## Scope (may change; nothing else)
- packages/billing/ledgerline_billing/refunds.py (new)
- packages/billing/tests/ (new tests only)

## Fence (must not change)
- tests/acceptance/
- migrations/
- .github/
- clients/generated/
- vendor/

## Evidence in the final message
- Each command above and its last 20 lines
- `git diff --stat`

## If you can't finish
If the task can't be done as written (conflicting
requirements, missing information), don't force it.
Write `notes/blocked.md`: what conflicts, the evidence
(test names, output), and what you need. Then stop
and say you're blocked.
