"""Allow only the approved marker read in a project skill."""

import sys
from pathlib import Path

from hook_common import contained, deny, event, project

ALLOWED = {
    "Bash": "cat notes/skill-marker.txt",
    "PowerShell": (
        "Get-Content -LiteralPath notes/skill-marker.txt"
    ),
}


def main():
    try:
        data = event()
        root = project(data)
        if data.get("hook_event_name") != "PreSkillShellCommand":
            raise ValueError("unexpected event")
        if (
            data.get("command_name") != "read-marker"
            or data.get("command_source") != "projectSettings"
            or data.get("invoked_by") != "user"
            or not data.get("tool_use_id")
        ):
            raise ValueError("skill origin or invocation denied")
        if data.get("permission_mode") not in {
            "default", "dontAsk", "acceptEdits",
        }:
            raise ValueError("permission mode denied")
        command = data["tool_input"]["command"]
        if command != ALLOWED[data["tool_name"]]:
            raise ValueError("command outside exact allowlist")
        if Path(data["cwd"]).resolve() != root:
            raise ValueError("command must run at project root")
        marker = root / "notes/skill-marker.txt"
        if (not contained(root, marker).is_file()
                or marker.resolve() != marker):
            raise ValueError("marker missing or linked")
        with marker.open(encoding="utf-8") as stream:
            if stream.read(64) != "CCFM marker\n":
                raise ValueError("unexpected marker content")
    except (OSError, KeyError, ValueError, TypeError) as exc:
        return deny("Skill shell denied: " + str(exc)[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main())
