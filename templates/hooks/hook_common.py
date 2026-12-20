"""Bounded event input, paths and atomic hook receipts."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

MAX_EVENT = 1024 * 1024


def unique_fields(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate event field")
        data[key] = value
    return data


def event():
    payload = sys.stdin.buffer.read(MAX_EVENT + 1)
    if len(payload) > MAX_EVENT:
        raise ValueError("event too large")
    data = json.loads(payload.decode("utf-8-sig"),
                      object_pairs_hook=unique_fields)
    if not isinstance(data, dict):
        raise ValueError("expected event object")
    return data


def project(data=None):
    root = Path(os.environ["CLAUDE_PROJECT_DIR"]).resolve()
    if not root.is_dir():
        raise ValueError("missing project directory")
    if data is not None:
        contained(root, data["cwd"], absolute=True)
    return root


def contained(root, value, absolute=False):
    path = Path(value)
    if absolute and not path.is_absolute():
        raise ValueError("expected absolute path")
    path = (root / path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("path outside project")
    return path


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        yield
    finally:
        path.unlink()


def git(root, *args):
    executable = shutil.which("git")
    if not executable:
        raise RuntimeError("git unavailable")
    proc = subprocess.run(
        [executable, "-c", "core.longpaths=true",
         "-C", str(root), *args],
        capture_output=True, timeout=30, check=True,
    )
    return proc.stdout.decode("utf-8")


def verify_root(root):
    actual = git(root, "rev-parse", "--show-toplevel").strip()
    if Path(actual).resolve() != root:
        raise ValueError("worktree root mismatch")


def session_key(data):
    session = data.get("session_id")
    if not isinstance(session, str) or not session.strip():
        raise ValueError("missing session_id")
    return hashlib.sha256(session.encode()).hexdigest()


def context(name, message):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": name,
        "additionalContext": message,
    }}))


def deny(message):
    print(message, file=sys.stderr)
    return 2


def stop_decision(data, message):
    if data.get("stop_hook_active") is not True:
        print(json.dumps({
            "decision": "block", "reason": message[:2000],
        }))
    else:
        print(message[:2000], file=sys.stderr)
    return 0
