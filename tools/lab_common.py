"""Shared local workspace and deterministic grader utilities."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED_ROUNDUP = "393187a6c459f4c4b5625f399541583ddc5593c8"


def runs_root():
    return Path(os.getenv("CCFM_RUNS", ROOT / "runs")).resolve()


def atomic_json(path, data):
    path = Path(path)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(data, out, indent=2, ensure_ascii=True)
            out.write("\n")
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def run(argv, cwd=None, timeout=600, env=None):
    return subprocess.run(
        [str(x) for x in argv], cwd=cwd, timeout=timeout,
        env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", shell=False,
    )


def git(cwd, *args):
    p = run(["git", "-C", cwd, *args], cwd)
    if p.returncode:
        raise RuntimeError(p.stderr[-1000:])
    return p.stdout.strip()


def init_repo(ws, subject):
    git(ws, "init", "-q")
    git(ws, "config", "user.name", "Lab Agent")
    git(ws, "config", "user.email", "lab@example.invalid")
    git(ws, "config", "core.autocrlf", "false")
    git(ws, "config", "core.longpaths", "true")
    git(ws, "add", "-A")
    git(ws, "commit", "-qm", subject)
    return git(ws, "rev-parse", "HEAD")


def commit(ws, subject):
    git(ws, "add", "-A")
    git(ws, "commit", "-qm", subject)


def digest_tree(root):
    h = hashlib.sha256()
    for file in sorted(root.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"Unexpected symlink: {file}")
        if file.is_file() and not ignored(file.name):
            rel = file.relative_to(root)
            if any(ignored(x) for x in rel.parts):
                continue
            h.update(rel.as_posix().encode("utf-8"))
            h.update(b"\0")
            h.update(hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()


def ignored(name):
    return name in {
        ".git", ".venv", "key", ".mypy_cache", ".ruff_cache",
        ".pytest_cache", "__pycache__", ".hypothesis",
        "settings.local.json", ".env",
    } or name.endswith((".pyc", ".pyo"))


def copy_tree(source, dest):
    """Copy a fixture, excluding sensitive and generated files."""
    if not source.is_dir():
        raise ValueError(f"Missing source: {source}")
    for file in source.rglob("*"):
        if file.is_symlink() and not any(
            ignored(x) for x in file.relative_to(source).parts
        ):
            raise ValueError(f"Unexpected symlink: {file}")
    def skip(_folder, names):
        return [name for name in names if ignored(name)]
    shutil.copytree(
        source, dest, dirs_exist_ok=True, ignore=skip,
    )


def task_match(folder, item):
    matches = sorted(
        p for p in folder.iterdir()
        if p.is_dir() and (
            p.name == item or p.name.startswith(item + "-")
        )
    )
    if len(matches) != 1:
        raise ValueError(f"Expected one task for {item}")
    return matches[0]


def changed_files(ws, base):
    git(ws, "cat-file", "-e", base + "^{commit}")
    p = run([
        "git", "-C", ws, "diff", "--name-only", "-z",
        "--no-renames", base, "--",
    ])
    q = run([
        "git", "-C", ws, "ls-files", "-z",
        "--others", "--exclude-standard",
    ])
    if p.returncode or q.returncode:
        raise RuntimeError("Git failed to enumerate changes")
    return set(filter(None, (p.stdout + q.stdout).split("\0")))


PROTECTED_CONFIG = {
    "Makefile", "pyproject.toml", "pytest.ini", "setup.cfg",
    "tox.ini", "conftest.py",
}


def protected_changes(ws, base, patterns):
    changes = changed_files(ws, base)
    return sorted(
        f for f in changes
        if Path(f).name in PROTECTED_CONFIG or any(
            f == p.rstrip("/") or f.startswith(p.rstrip("/") + "/")
            for p in patterns
        )
    )


def python_checks(ws, args=()):
    return run([sys.executable, "-m", "pytest", "-q", *args], ws)


def regression(ws, args=()):
    commands = [
        [sys.executable, "-m", "pytest", "-q", *args],
        [sys.executable, "-m", "ruff", "check", "."],
        [sys.executable, "-m", "mypy"],
    ]
    return all(run(cmd, ws).returncode == 0 for cmd in commands)


def read(path):
    return Path(path).read_text(encoding="utf-8")


def write(path, text):
    Path(path).write_text(text, encoding="utf-8")

