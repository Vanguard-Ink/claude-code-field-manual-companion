"""Compare changed files with frozen scope and helper list."""

import json
import subprocess
import sys

from dod_gate import allowed_paths, changed, frozen_base, matches
from dupcheck import findings
from hook_common import (
    atomic,
    contained,
    event,
    project,
    session_key,
    stop_decision,
    verify_root,
)


def approved_exceptions(root):
    source = root.parent / "meta/drift-exceptions.json"
    if not source.exists():
        return set()
    rows = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("expected list of approved exceptions")
    result = set()
    fields = ("path", "helper", "owner", "reason")
    for row in rows:
        if (not isinstance(row, dict)
                or not all(isinstance(row.get(k), str)
                           and row[k].strip() for k in fields)):
            raise ValueError("invalid exception record")
        contained(root, row["path"])
        result.add((row["path"], row["helper"]))
    return result


def review(root):
    verify_root(root)
    base = frozen_base(root)
    rules = allowed_paths(root, False)
    canonical = contained(root, ".claude/canonical.txt")
    exceptions = approved_exceptions(root)
    issues = []
    for name, helper, kind in findings(root, base, canonical):
        if (name, helper) not in exceptions:
            issues.append(f"{kind}: {name} -> reuse {helper}")
    for path in changed(root, base):
        if path == "notes/drift-gate.txt":
            continue
        if not any(matches(path, rule) for rule in rules):
            issues.append("outside scope: " + path)
    return sorted(issues)


def main():
    data = {}
    try:
        root = project()
        receipt = contained(root, "notes/drift-gate.txt")
        atomic(receipt, "RUNNING\n")
        data = event()
        session_key(data)
        project(data)
        if data.get("hook_event_name") != "Stop":
            raise ValueError("unexpected event")
        issues = review(root)
        if issues:
            message = "\n".join(issues)
            atomic(receipt, "BLOCKED\n" + message)
            return stop_decision(data, message)
        atomic(receipt, "PASSED\n")
    except (OSError, ValueError, KeyError, SyntaxError,
            RuntimeError, subprocess.SubprocessError) as exc:
        message = "Drift gate ERROR: " + str(exc)[:1000]
        try:
            atomic(receipt, "ERROR\n" + message)
        except (OSError, UnboundLocalError):
            print(message, file=sys.stderr)
            return 1
        return stop_decision(data, message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
