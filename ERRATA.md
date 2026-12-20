# Errata - Claude Code Field Manual v2.0

Checked 2026-12-20. The original first-edition source remains
at v1.0 (728133a874bc0339f2610b0cda1d927532c894e2).
Corrections here apply to the local second-edition candidate.

| Area | v2.0 correction and compatibility |
| --- | --- |
| Setup | Python 3.11+ core and native Windows entry points. Pinned test dependencies in requirements-test.txt. |
| Repository hygiene | Tracked bytecode removed, ignored cache/run folders, import-safe pytest collection. |
| Ch 01-05 | Statusline and usage reporting use Python. Record missing fields as unknown. Use exact provider, model and cache TTL for repricing. |
| Ch 04 | autoCompactWindow / --autocompact require version and model support; near-400k default rollout is documented in 2.1.334. Actual context window remains unmeasured. |
| Ch 05, 09, 12 | Subagent effort, forked context and worktrees have different scope and usage attribution. Confirm actual role/model and runtime mode. Agent Teams is opt-in. |
| Ch 08, 10, 13 | PreSkillShellCommand and failure handling use event-specific decisions. Independent fence and grader still determine acceptance. |
| Ch 10 | MCP Server Skills require supported client, account, provider and model. Direct support from 2.1.331, connectors from 2.1.347, GA documented in 2.1.353. |
| Ch 11 | Recurring tasks are documented up to 30 days in a continuing session. Check actual expiry, budget and cancellation. |
| Ch 13 | Hardened sandbox settings need effective OS support and managed deployment. Native Windows has distinct limits. The self-hosted Agent Proxy is public beta. |
| Ch 13, 14 | customHeadersHelper from 2.1.341 sends model gateway headers. otelHeadersHelper serves collection separately. The runner hide-token flag from 2.1.353 excludes Windows. |
| Ch 14 | Headless result includes a final status and optional earlier_results. A prior successful turn cannot substitute for final grade. |
| Ch 15 | LAB-15 is an unrun pilot. Report per-developer completeness before any claimed outcomes. |

## Evidence status

The checkout was cloned at the exact v1.0 tag. All eight
original record.csv files contain headers only. No original
transcript JSONL is tracked at that tag. The source manuscript
reports 197 valid runs; the clone cannot independently verify
those counts. Preserve printed figures with their original
conditions and treat them as first-edition manuscript evidence.

The native Windows host has Python 3.11.15 and installed
Claude Code 2.1.309. A separate local npm-supplied 2.1.353
binary was verified by version and help. Its plugin validator
recognized the release skill and reviewer agent; catalog
warnings were present. The isolated Claude config reports no
authentication. The local stdio MCP server connected using
2.1.353. Live trials, real MCP skill invocation,
natural compaction, policy enforcement, proxy deployment and
actual telemetry exporter observations remain pending.
The local fixtures establish deterministic behavior. Remote
CI matrix jobs can be observed after the Stage 10 publication.

## Sources (retrieved 2026-12-20)

- https://code.claude.com/docs/en/changelog
- https://code.claude.com/docs/en/settings-reference
- https://code.claude.com/docs/en/hooks
- https://code.claude.com/docs/en/sub-agents
- https://code.claude.com/docs/en/agent-teams
- https://code.claude.com/docs/en/mcp
- https://code.claude.com/docs/en/self-hosted-agent-proxy
- https://code.claude.com/docs/en/monitoring-usage
- https://platform.claude.com/docs/en/about-claude/pricing

Report corrections with chapter, page, lab, runtime version,
exact setup and observed evidence.
