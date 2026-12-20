# LAB-03 - One long session vs three cleared sessions (Chapter 3)

**Measures:** total tokens, context at the end of each task, wall time, pass/rework.
**Tasks:** A, B, C from LAB-01 (same text, in `tasks/`).
**Time:** about 60 minutes.

## Protocol
- **Run A (long):** `python tools/new_run.py lab-03 long`. One session: task A, then B,
  then C, no `/clear`. After each task record the context % and cumulative
  `/usage` session tokens.
- **Run B (cleared):** `python tools/new_run.py lab-03 cleared`. Task A, record,
  `/rename lab03-a`, `/clear`; repeat for B and C.
- Choose model and effort before the first prompt and don't change them.

## v2.0 verification status

From the companion root, create a fresh example workspace:

```text
python tools/new_run.py lab-03 long
```

Dated rates and synthetic usage accounting verified. Long/cleared comparison remains unrun.
See the Stage 2 verification report for executed fixture counts.
Original claims are attributed to v1.0 under the original conditions.
