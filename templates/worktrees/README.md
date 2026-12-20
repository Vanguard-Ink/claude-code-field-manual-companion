# Worktrees and teams

Run tools/worktree_run.py from the companion repository.
Inspect its help for allocation and cleanup. Freeze the base
before assigning task IDs. Each worker receives its own tree.
Preserve results until the lead has reviewed the exact diff.
Git worktrees separate edits; agent teams coordinate tasks.

Copy team-settings.json to the project settings after reviewing
existing hooks. Agent Teams is opt-in through
CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1. Ask the lead to create
a team, assign named roles and require plan approval if useful.
Use /list-agents to inspect live peers when available.
Use @name to address a teammate where the UI supports mentions,
or ask Claude to send a teammate a message. Check /peers in the
command picker before use; it is surface-dependent and unverified.
Use /subtask for a conversation fork, and a named subagent for
a fresh role with its own tools. Record which mode was observed.

Version and account support vary. Team coordination and fork
mode have not been exercised in the installed 2.1.309 runtime.
Source: https://code.claude.com/docs/en/agent-teams
Source: https://code.claude.com/docs/en/sub-agents
