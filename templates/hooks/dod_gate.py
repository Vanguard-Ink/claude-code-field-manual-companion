"""Stop gate with external frozen base and atomic receipts."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from hook_common import (
    atomic,
    contained,
    event,
    exclusive,
    git,
    project,
    session_key,
    stop_decision,
    verify_root,
)

CONFIG_NAMES = {
    "Makefile", "pyproject.toml", "pytest.ini", "setup.cfg",
    "tox.ini", "conftest.py", "requirements-dev.txt",
    "requirements.txt", ".gitignore",
}
GENERATED_ROOTS = {
    ".mypy_cache", ".ruff_cache", ".pytest_cache", ".venv",
}
CONTROL = {
    ".claude/dod-base", ".claude/gate-on",
    "notes/dod-status.txt",
}
PROTECTED = (
    "tests/acceptance/", "migrations/", ".github/",
    "clients/generated/", "vendor/", ".claude/",
)
SAMPLE_COMMANDS = [
    ["-m", "pytest", "-p", "no:cacheprovider", "-q"],
    ["-m", "ruff", "check", "."],
    ["-m", "mypy"],
]
CASE_COMMANDS = [[
    "-m", "pytest", "-p", "no:cacheprovider", "-q",
    "test/test_templating.py", "test/test_cgi.py",
    "test/test_templating_menu.py",
]]
CASE_ALLOW = [
    "roundup/cgi/templating.py",
    "test/test_templating_menu.py", "CHANGES.txt", "notes/",
]


def paths(root, *args):
    raw = git(root, *args, "-z")
    return set(raw.strip("\0").split("\0")) - {""}


def changed(root, base):
    result = paths(root, "diff", "--no-renames", "--name-only",
                   base)
    result |= paths(root, "diff", "--no-renames", "--name-only",
                    "--cached", base)
    result |= paths(root, "diff", "--no-renames", "--name-only",
                    "HEAD", base)
    result |= paths(root, "ls-files", "--others",
                    "--exclude-standard")
    return result - CONTROL


def frozen_base(root):
    local = contained(root, ".claude/dod-base")
    base = local.read_text(encoding="utf-8").strip()
    expected = root.parent / "meta/base_sha"
    trusted = expected.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("invalid base hash")
    if base != trusted:
        raise ValueError("base differs from trusted receipt")
    if git(root, "rev-parse", base + "^{commit}").strip() != base:
        raise ValueError("invalid frozen commit")
    return base


def matches(path, rule):
    return path == rule.rstrip("/") or (
        rule.endswith("/") and path.startswith(rule)
    )


def allowed_paths(root, case):
    if case:
        return CASE_ALLOW
    path = root.parent / "meta/dod-allowed.json"
    allowed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(allowed, list) or not allowed:
        raise ValueError("missing trusted edit scope")
    if any(not isinstance(item, str) or not item
           for item in allowed):
        raise ValueError("invalid trusted edit scope")
    return allowed


def fence(root, base, case=False):
    allowed = allowed_paths(root, case)
    bad = []
    for path in changed(root, base):
        contained(root, path)
        name = Path(path).name
        protected = (
            name.casefold() in
            {item.casefold() for item in CONFIG_NAMES}
            or any(matches(path, rule) for rule in PROTECTED)
        )
        in_scope = any(matches(path, rule) for rule in allowed)
        if case and path == "test/test_templating_menu.py":
            protected = False
        if protected or not in_scope:
            bad.append(path)
    # Even ignored configuration can affect test discovery.
    ignored = paths(root, "ls-files", "--others", "--ignored",
                    "--exclude-standard")
    for path in ignored:
        parts = Path(path).parts
        if (parts[0] in GENERATED_ROOTS
                or "__pycache__" in parts
                or path.endswith(".pyc")
                or path in CONTROL):
            continue
        if (path.startswith(".claude/")
                or Path(path).name.casefold() in {
                    item.casefold() for item in CONFIG_NAMES
                }):
            bad.append(path)
    return sorted(set(bad))


def digest(root):
    h = hashlib.sha256()
    h.update(git(root, "rev-parse", "HEAD").encode())
    h.update(git(root, "ls-files", "--stage", "-z").encode())
    names = paths(root, "ls-files", "--cached", "--others",
                  "--exclude-standard")
    for name in sorted(names - CONTROL):
        path = contained(root, name)
        if path != root / name:
            raise ValueError("linked path in worktree")
        h.update(name.encode() + b"\0")
        if path.is_file():
            with path.open("rb") as stream:
                h.update(hashlib.file_digest(
                    stream, "sha256").digest())
        elif not path.exists():
            h.update(b"deleted")
        else:
            raise ValueError("unexpected tracked object")
    return h.hexdigest()


def run_checks(root, case=False):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    # No incoming event content is used as a command.
    for args in CASE_COMMANDS if case else SAMPLE_COMMANDS:
        result = subprocess.run(
            [sys.executable, *args], cwd=root, env=env,
            timeout=600, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        log = result.stdout + result.stderr
        if result.returncode:
            if "No module named " + args[1] in log:
                raise RuntimeError(log[-1000:])
            return False, log[-1500:]
    return True, "approved checks exited 0"


def write_status(path, record, state, detail):
    record.update(state=state, detail=detail,
                  timestamp=time.time())
    atomic(path, state + "\n" + json.dumps(record) + "\n")


def verify(root, data, path, record, case=False):
    session_key(data)
    if data.get("hook_event_name") not in {
        "Stop", "SubagentStop",
    }:
        raise ValueError("unexpected event")
    contained(root, data["cwd"], absolute=True)
    verify_root(root)
    base = frozen_base(root)
    record.update(session_id=data["session_id"], base=base,
                  head=git(root, "rev-parse", "HEAD").strip())
    bad = fence(root, base, case)
    if bad:
        return "BLOCKED", "fenced paths: " + ", ".join(bad)
    before = digest(root)
    scope = allowed_paths(root, case)
    good, detail = run_checks(root, case)
    if not good:
        return "BLOCKED", detail
    after = digest(root)
    if (before != after or base != frozen_base(root)
            or scope != allowed_paths(root, case)
            or fence(root, base, case)):
        return "BLOCKED", "tree changed during checks"
    record["tree_digest"] = after
    return "PASSED", detail


def main(case=False):
    parser = argparse.ArgumentParser()
    parser.parse_args()
    root = project()
    path = contained(root, "notes/dod-status.txt")
    record = {"workspace": str(root), "started": time.time()}
    lock = root.parent / "meta/dod.lock"
    data = {}
    try:
        with exclusive(lock):
            write_status(path, record, "RUNNING", "checking")
            try:
                data = event()
                state, detail = verify(root, data, path,
                                       record, case)
            except (OSError, ValueError, KeyError, RuntimeError,
                    subprocess.SubprocessError) as exc:
                state, detail = "ERROR", str(exc)
            write_status(path, record, state, detail)
    except OSError as exc:
        print("DoD cannot write receipt or lock: " + str(exc),
              file=sys.stderr)
        return 1
    if state != "PASSED":
        return stop_decision(data, f"DoD {state}: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
