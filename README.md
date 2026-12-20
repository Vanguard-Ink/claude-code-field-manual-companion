# Claude Code Field Manual - companion repository v2.0

Templates, the Ledgerline sample service, and runnable labs
for Claude Code Field Manual by Nathan Tran.
First Edition, Revised Printing (Editorial Version 2.0, December 2026).

The [v1.0 tag](https://github.com/Vanguard-Ink/claude-code-field-manual-companion/tree/v1.0)
preserves the first edition's exact source and historical
measurements. Use the v2.0 release tag for the revised printing.
See [ERRATA.md](ERRATA.md) for runtime and evidence status.

## Quick Start (Windows, macOS and Linux)

Install Python 3.11+ and Git. Use an isolated Python
environment and provision the pinned test dependencies with
`python -m pip install -r requirements-test.txt` (or a
pre-provisioned wheelhouse). Ensure python is on PATH.
From the repository root, run these three offline commands:

```text
python --version
python tools/selftest.py
python -m pytest
```

The core tools use the Python standard library. Pytest and
sample-app dependencies are for grading and test execution.
Claude Code and credentials are needed only for live trials.
The v2 target is Claude Code 2.1.353 or later. Check the
installed version and account/provider feature availability.

Use `python tools/new_run.py --help` and
`python tools/run_labs.py --help` for explicit lab, variant
and task selection. For live runs declare model, effort,
permission mode, limits and a dedicated configuration.
Python entry points work on each platform. The sibling .sh
and .ps1 wrappers forward calls to the same Python core.
Set CCFM_PYTHON to the interpreter path if needed.

## Chapter-to-lab and template map

| Ch | Lab and directory | Required templates and tools |
| --- | --- | --- |
| 01 | LAB-01 [labs/lab-01-baseline/](labs/lab-01-baseline/) | [templates/statusline/statusline.py](templates/statusline/statusline.py); [templates/statusline/statusline_full.py](templates/statusline/statusline_full.py); [templates/settings/statusline.json](templates/settings/statusline.json); [tools/recount_usage.py](tools/recount_usage.py); [tools/new_run.py](tools/new_run.py) |
| 02 | LAB-02 [labs/lab-02-session-start/](labs/lab-02-session-start/) | [labs/lab-02-session-start/before/CLAUDE.md](labs/lab-02-session-start/before/CLAUDE.md); [labs/lab-02-session-start/after/CLAUDE.md](labs/lab-02-session-start/after/CLAUDE.md); [templates/mcp-skill/README.md](templates/mcp-skill/README.md); [tools/skill_doctor.py](tools/skill_doctor.py); [tools/recount_usage.py](tools/recount_usage.py) |
| 03 | LAB-03 [labs/lab-03-sessions/](labs/lab-03-sessions/) | [tools/recount_usage.py](tools/recount_usage.py); [tools/price_usage.py](tools/price_usage.py); [templates/statusline/statusline_full.py](templates/statusline/statusline_full.py); [templates/settings/model-routing.md](templates/settings/model-routing.md); [labs/lab-03-sessions/rates.json](labs/lab-03-sessions/rates.json) |
| 04 | LAB-04 [labs/lab-04-compaction/](labs/lab-04-compaction/) | [templates/docs/CLAUDE-compact-section.md](templates/docs/CLAUDE-compact-section.md); [templates/docs/handoff.md](templates/docs/handoff.md); [templates/hooks/reload_handoff.py](templates/hooks/reload_handoff.py); [templates/settings/compact-handoff.json](templates/settings/compact-handoff.json); [templates/settings/autocompact-400k.json](templates/settings/autocompact-400k.json) |
| 05 | LAB-05 [labs/lab-05-subagents/](labs/lab-05-subagents/) | [templates/agents/code-locator.md](templates/agents/code-locator.md); [templates/agents/test-runner.md](templates/agents/test-runner.md); [templates/agents/forked-explorer.md](templates/agents/forked-explorer.md); [tools/recount_usage.py](tools/recount_usage.py) |
| 06 | LAB-06 [labs/lab-06-legacy/](labs/lab-06-legacy/) | [templates/settings/large-repo.json](templates/settings/large-repo.json); [templates/docs/scoped-CLAUDE.md](templates/docs/scoped-CLAUDE.md); [tools/new_run.py](tools/new_run.py); [tools/worktree_run.py](tools/worktree_run.py) |
| 07 | LAB-07 [labs/lab-07-done/](labs/lab-07-done/) (DoD arm) | [templates/docs/DONE.md](templates/docs/DONE.md); [labs/lab-07-done/grade.py](labs/lab-07-done/grade.py); [tools/new_run.py](tools/new_run.py); [tools/selftest.py](tools/selftest.py) |
| 08 | LAB-07 [labs/lab-07-done/](labs/lab-07-done/) (gate arm) | [templates/hooks/dod_gate.py](templates/hooks/dod_gate.py); [templates/hooks/lint_edit.py](templates/hooks/lint_edit.py); [templates/hooks/pre_skill_shell_guard.py](templates/hooks/pre_skill_shell_guard.py); [templates/settings/gates.json](templates/settings/gates.json); [templates/ci/dod_step.py](templates/ci/dod_step.py); [tools/selftest.py](tools/selftest.py) |
| 09 | LAB-08 [labs/lab-08-review/](labs/lab-08-review/) | [templates/agents/dod-reviewer.md](templates/agents/dod-reviewer.md); [templates/agents/cross-model-reviewer.md](templates/agents/cross-model-reviewer.md); [tools/run_labs.py](tools/run_labs.py); [tools/recount_usage.py](tools/recount_usage.py) |
| 10 | LAB-09 [labs/lab-09-skills/](labs/lab-09-skills/) | [templates/skills/release/SKILL.md](templates/skills/release/SKILL.md); [templates/mcp-skill/server.py](templates/mcp-skill/server.py); [templates/mcp-skill/SKILL.md](templates/mcp-skill/SKILL.md); [templates/mcp-skill/mcp.json](templates/mcp-skill/mcp.json); [templates/hooks/pre_skill_shell_guard.py](templates/hooks/pre_skill_shell_guard.py); [tools/skill_doctor.py](tools/skill_doctor.py); [templates/plugin/.claude-plugin/plugin.json](templates/plugin/.claude-plugin/plugin.json) |
| 11 | LAB-10 [labs/lab-10-loops/](labs/lab-10-loops/) (and LAB-07 traces) | [templates/hooks/loop_guard.py](templates/hooks/loop_guard.py); [templates/hooks/drift_gate.py](templates/hooks/drift_gate.py); [templates/hooks/dupcheck.py](templates/hooks/dupcheck.py); [templates/docs/canonical.txt](templates/docs/canonical.txt); [templates/settings/loop-guards.json](templates/settings/loop-guards.json); [templates/settings/scheduled-guardrails.md](templates/settings/scheduled-guardrails.md) |
| 12 | LAB-11 [labs/lab-11-team/](labs/lab-11-team/) (convention arm) | [templates/hooks/commit_subject.py](templates/hooks/commit_subject.py); [templates/agents/team-lead.md](templates/agents/team-lead.md); [templates/agents/worker-reviewer.md](templates/agents/worker-reviewer.md); [templates/settings/team-settings.json](templates/settings/team-settings.json); [templates/worktrees/README.md](templates/worktrees/README.md); [tools/worktree_run.py](tools/worktree_run.py) |
| 13 | LAB-11 [labs/lab-11-team/](labs/lab-11-team/) (policy arm) | [templates/settings/managed-settings.json](templates/settings/managed-settings.json); [templates/settings/sandbox-hardened.json](templates/settings/sandbox-hardened.json); [templates/settings/self-hosted-proxy.json](templates/settings/self-hosted-proxy.json); [templates/hooks/pre_skill_shell_guard.py](templates/hooks/pre_skill_shell_guard.py); [tools/policy_probe.py](tools/policy_probe.py); [templates/settings/proxy-launch.md](templates/settings/proxy-launch.md) |
| 14 | LAB-12 [labs/lab-12-headless/](labs/lab-12-headless/) and LAB-13 [labs/lab-13-governance/](labs/lab-13-governance/) (A) | [templates/ci/fan_out.py](templates/ci/fan_out.py); [templates/ci/test.py](templates/ci/test.py); [templates/ci/dod_step.py](templates/ci/dod_step.py); [templates/ci/parse_results.py](templates/ci/parse_results.py); [templates/ci/workflow.yml](templates/ci/workflow.yml); [templates/settings/telemetry.json](templates/settings/telemetry.json); [templates/settings/self-hosted-proxy.json](templates/settings/self-hosted-proxy.json); [tools/otlp_sink.py](tools/otlp_sink.py); [tools/canary_scan.py](tools/canary_scan.py); [tools/recount_usage.py](tools/recount_usage.py); [tools/price_usage.py](tools/price_usage.py) |
| 15 | LAB-14 [labs/lab-14-case1/](labs/lab-14-case1/); LAB-13 [labs/lab-13-governance/](labs/lab-13-governance/) (B); LAB-15 [labs/lab-15-rollout/](labs/lab-15-rollout/) | [labs/lab-14-case1/grade.py](labs/lab-14-case1/grade.py); [labs/lab-14-case1/validate_key.py](labs/lab-14-case1/validate_key.py); [labs/lab-14-case1/overlay/method/CLAUDE.md](labs/lab-14-case1/overlay/method/CLAUDE.md); [labs/lab-14-case1/overlay/method/roundup/cgi/CLAUDE.md](labs/lab-14-case1/overlay/method/roundup/cgi/CLAUDE.md); [labs/lab-14-case1/overlay/method/.claude/hooks/dod_gate_case1.py](labs/lab-14-case1/overlay/method/.claude/hooks/dod_gate_case1.py); [labs/lab-13-governance/evalsuite.py](labs/lab-13-governance/evalsuite.py); [labs/lab-15-rollout/PROTOCOL.md](labs/lab-15-rollout/PROTOCOL.md); [labs/lab-15-rollout/score_pilot.py](labs/lab-15-rollout/score_pilot.py); [templates/plugin/.claude-plugin/plugin.json](templates/plugin/.claude-plugin/plugin.json); [templates/settings/managed-settings.json](templates/settings/managed-settings.json); [templates/ci/dod_step.py](templates/ci/dod_step.py); [templates/settings/telemetry.json](templates/settings/telemetry.json) |

## Evidence and scope

Historical records retain their original version and inputs.
The upgraded deterministic checks exercise local fixtures.
A live model run requires its own version, provider, model,
effort, permissions, exact base, timing and independent
grade. New model results must be stored separately in
labs/<lab>/results/v2/<run-id>/ and sanitized before release.
LAB-15 is an unrun team-pilot protocol.

A workspace excludes grader keys. The grader must be run
from a trusted context and any access isolation claim needs
an actual permission probe. Keep raw captures private.
The old tag preserves historical shell recipes and graders.

Report discrepancies with chapter, lab, exact runtime and
observed result through the repository Issues page.
License: [MIT](LICENSE).
