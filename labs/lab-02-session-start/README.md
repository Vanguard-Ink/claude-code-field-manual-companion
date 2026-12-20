# LAB-02 - Session-start budget, before and after (Chapter 2)

**Measures:** session-start tokens and the five rule probes, before vs after a trim.
**Variants:** `before` (300-line CLAUDE.md, 3 unscoped rules, 8 skills with long
descriptions, 2 MCP servers) and `after` (the trimmed setup).
**Time:** about 75 minutes.

## Protocol
1. `python tools/new_run.py lab-02 before`. Fresh session, no prompt, `/context`.
   Record total and top categories.
2. For each probe in `probes.md`: a new `before` run, fresh session, paste the
   probe, let Claude finish, then `python labs/lab-02-session-start/check_probe.py <run> P1` (etc.).
3. Repeat steps 1-2 with `after`.
4. Optional: do the trim yourself on a `before` run, following Chapter 2's six
   steps, and compare your result with `overlay/after/`.

The MCP servers in `before` start with `npx`; you need Node.js for them to load.

## v2.0 verification status

From the companion root, create a fresh example workspace:

```text
python tools/new_run.py lab-02 before
```

Score with `python labs/lab-02-session-start/check_probe.py "RUN_DIRECTORY" P1`.

P1-P5 rule probe checker uses Python. Before/after token and rule-response comparison remains a live trial.
See the Stage 2 verification report for executed fixture counts.
Original claims are attributed to v1.0 under the original conditions.
