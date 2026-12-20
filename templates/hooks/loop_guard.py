"""Counter for repeated failures by session and command."""

import hashlib
import json
import sys
import time

from hook_common import (
    atomic,
    context,
    event,
    exclusive,
    project,
    session_key,
)

EXPIRY_SECONDS = 1800


def fingerprint(data):
    command = data["tool_input"]["command"]
    error = data["error"]
    if not isinstance(command, str) or not isinstance(error, str):
        raise ValueError("invalid failure details")
    lines = error.splitlines()
    failures = sorted(
        " ".join(line.split()[:2])
        for line in lines
        if line.startswith(("FAILED ", "ERROR "))
    )
    first = lines[0] if lines else ""
    parts = (data["tool_name"], command, first, failures)
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def update(path, data):
    current = {}
    if path.exists():
        current = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(current, dict):
            raise ValueError("bad counter state")
    if data["hook_event_name"] == "PostToolUse":
        path.unlink(missing_ok=True)
        return 0
    sig = fingerprint(data)
    now = time.time()
    use = data["tool_use_id"]
    if not isinstance(use, str) or not use:
        raise ValueError("missing tool_use_id")
    seen = []
    if (sig == current.get("fingerprint")
            and now - current["time"] <= EXPIRY_SECONDS):
        seen = current["seen"]
        if not isinstance(seen, list):
            raise ValueError("invalid seen event IDs")
    if use not in seen:
        seen.append(use)
    if len(seen) > 256:
        raise ValueError("failure budget exhausted")
    count = len(seen)
    atomic(path, json.dumps({
        "fingerprint": sig, "count": count,
        "seen": seen, "time": now,
    }))
    return count


def main():
    name = "PostToolUseFailure"
    try:
        data = event()
        root = project(data)
        name = data["hook_event_name"]
        if name not in {"PostToolUse", "PostToolUseFailure"}:
            raise ValueError("unexpected event")
        if data["tool_name"] not in {"Bash", "PowerShell"}:
            return 0
        state = root.parent / "meta/loop"
        key = session_key(data)
        path = state / (key + ".json")
        with exclusive(state / (key + ".lock")):
            count = update(path, data)
        if count >= 3:
            context(name, f"Loop guard: same failure {count} "
                    "times. Stop editing. Write notes/blocked.md "
                    "with failed output and two hypotheses.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("Loop guard ERROR: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
