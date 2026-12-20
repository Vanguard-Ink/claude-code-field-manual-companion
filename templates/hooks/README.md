# Hook installation and checks

Use Python 3.11 or later on PATH. Core hooks use the standard
library. The sample app's DoD checks also need its existing
pytest, ruff and mypy development dependencies.

Copy the hook Python files together to the project's
`.claude/hooks/` directory. Merge only the needed event entries
from settings templates into `.claude/settings.json`. Use the
exec-form Python registration with an argument array so spaces in
the project path do not require shell interpolation.

The compatibility wrappers use `CCFM_PYTHON` when set; otherwise
they use `python` on PATH. Run a trusted wrapper in Windows
PowerShell with the process-level execution policy needed by your
installation. For example:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File script.ps1
```

Use native Python directly for normal execution. POSIX wrappers
can be executed with `sh script.sh`.

## DoD gate and independent acceptance

The lab creator pins the starting commit in both
`.claude/dod-base` and the sibling run directory's
`meta/base_sha`. It records permitted repo-relative paths in
`meta/dod-allowed.json`. The gate checks exact file names and
directory prefixes ending in a slash. Preserve these supervisor
receipts outside the agent workspace. Use a disposable workspace
and enforce access restrictions separately.

Every check replaces `notes/dod-status.txt` atomically. Its first
line is the state and the second line is a JSON object. A PASSED
record includes the checked base, HEAD and digest of the exact
checked tree. Blocks or infrastructure failures preserve their
own status. A running or missing receipt holds independent
acceptance. Inspect and clear a stranded lock only after confirming
the checking process has ended. For read-only reviewers or
short-lived helpers, apply a task-specific SubagentStop check
instead of making every subagent run the main DoD.

The gate executes the original sample app's pytest, ruff and mypy
commands through the active Python interpreter. Each command has
a deadline. The Roundup specialization executes the pinned Case
1 test selection after the supervisor enables the gate marker.

## Skill shell guard

Requires Claude Code v2.1.332 or later. Install the hook at project
or managed scope before loading skills. Keep the synchronous
registration and onFailure block policy.

In a disposable workspace copy
`templates/skills/read-marker/skill-marker.txt` to
`notes/skill-marker.txt`. Create an
approved project skill named `read-marker` by copying
`templates/skills/read-marker/SKILL.md` into the project's
`.claude/skills/read-marker/`. For native PowerShell, copy
`SKILL.powershell.md` as `SKILL.md` instead. Invoke
`/read-marker` manually from the project root. Each template
uses the corresponding injected command:

```text
!`cat notes/skill-marker.txt`
!`Get-Content -LiteralPath notes/skill-marker.txt`
```

Choose one command for the tool available in that environment.
The sample permits only a manual user invocation with the
approved name and project scope, exact command and marker.
Other commands fail closed. The preceding permission check and
separate controls for later tool calls still matter. Verify the
runtime event before deployment. This allowlist is for one
benign marker, and is not a general shell authorization engine.
Managed settings can enforce a minimum Claude Code release.

## Other hooks

- Statusline: place `statusline.py` (and optionally
  `statusline_full.py`) in the project's `.claude/` and use
  the status setting. If the shell starts elsewhere, replace
  the command with Python and a quoted absolute path using
  forward slashes. Context and cost values are the client's
  current reports, including estimated cost and unknown fields.
- Compact reload: place a handoff containing the three required
  sections at `notes/handoff.md`. The hook normalizes line
  endings and rejects missing or oversized handoffs. For the
  400k setting, verify the effective value using
  `/autocompact` after startup. The model cap and settings
  precedence can change the active window.
- Loop guard: isolate counters by workspace and session, reset
  after successful Bash or PowerShell calls, and expire stale
  failure history after 30 minutes. The counter deduplicates
  tool-use IDs and sends feedback at three failures. Apply
  separate scheduled-work budgets and cancellation.
- Drift gate: seed the trusted canonical helper list at
  `.claude/canonical.txt` and supervisor edit scope in
  `meta/dod-allowed.json`. Any duplicate exception requires
  an externally approved `meta/drift-exceptions.json` object
  row with path, helper, owner and reason. Similarity findings
  are heuristics for review. A name collision alone is not a
  duplicate.
- Commit coach: recognizes ordinary `git commit -m` and
  `--message` forms, including first-message subjects with
  later trailers, and one common Bash heredoc. Ambiguous
  commands are held for review. CI must inspect actual
  subjects for alternate invocations.
- Edit lint: checks Python syntax using the edited file's bytes
  and validates workspace membership. Other file types have no
  configured lint check. Ruff and other production checks run
  in the independent DoD.

See the local verification report for fixture counts and limits.
