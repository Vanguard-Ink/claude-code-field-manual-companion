# MCP Server Skills

The sample serves one static, read-only skill over stdio.
Copy mcp.json to .mcp.json at the companion root, or register
the same command in a disposable project with the absolute
script path. Inspect and approve the local server explicitly.
Confirm /mcp and /skills show field-manual:marker-review.
Capture /skill-doctor before and after enabling the server
when the command is offered. Save the exact output privately;
use tools/skill_doctor.py for a normalized summary.

The sample uses the documented Skills extension with MCP
2026-07-28 discovery, skills/list, skills/get and resources/read.
It provides a legacy initialize handshake for older clients.
Claude Code support starts at 2.1.331, connector support
at 2.1.347 and GA is recorded in 2.1.353. Account, provider,
model, feature flags and organization policy determine access.

Offline JSON-RPC fixture checks cover handshake and resource
digest. Claude Code 2.1.353 on Windows successfully connected
to the stdio server in an isolated local configuration.
Namespaced skill discovery and actual model invocation remain
pending an authenticated supported session. No credentials or third-party server
are needed for offline tests.

Sources checked 2026-12-20:
https://code.claude.com/docs/en/mcp
https://modelcontextprotocol.io/extensions/skills/overview
https://claude.com/docs/connectors/building/skills
