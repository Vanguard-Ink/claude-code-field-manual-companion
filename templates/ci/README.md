# Independent CI examples

Copy this directory to ci/ in a disposable checkout. Copy
dod.example.json to .claude/dod.json before freezing the trusted
base. Set allowed_paths to exact tracked implementation files and
test_path to the trusted pytest suite. The earlier v1.0 shell
dod.conf requires this JSON migration. The tools never source it.

Run the grade from the independent base copy with the PR worktree
as --root and the trusted base SHA as --base.
Install pytest in the grading interpreter's environment. The
grader removes inherited PYTHONPATH and pytest overrides, so a
dependency directory supplied only through PYTHONPATH is insufficient.

```text
python ci/dod_step.py --base BASE_SHA
python ci/test.py --base BASE_SHA
```

The fan-out tool uses explicit live opt-in, a frozen base, one
isolated worktree per tracked file in tasks.txt and hard process
deadlines. Provision a dedicated Claude credential and config.
Confirm provider, model, and permissions before using live mode.
Each item has its own result, diff and test log, and failed
worktrees remain for inspection. The sum of estimated budget
caps must fit inside --total-budget. Example (substitute your
verified available model ID):

```text
python ci/fan_out.py --live --model sonnet --effort medium \
  --budget 1 --total-budget 5
```

On PowerShell enter the command on one line. Read results.json
for each item's actual receipt. A parsed transport success still
requires the protected tree fence and independent tests. The
earlier_results list preserves earlier turn answers as evidence.
It has no independent grading effect.

The workflow example uses a secret-free PR gate from the base
revision and a manually dispatched live job from main. Set the
protected main branch, pin the base and test dependencies, and
provide a dedicated API credential for the latter job only.
Local results are deterministic test evidence. Runtime v2.1.353+
and the exact earlier_results field shape require a live probe.
