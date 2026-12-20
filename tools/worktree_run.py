#!/usr/bin/env python3
"""Allocate independent worktrees at one frozen commit."""
import argparse
import json
import sys
from pathlib import Path

from lab_common import atomic_json, git
from new_run import valid_id


def allocate(repo, destination, tasks, base="HEAD"):
    repo = Path(repo).resolve()
    destination = Path(destination).resolve()
    tasks = [valid_id(task) for task in tasks]
    if not tasks or len(set(tasks)) != len(tasks):
        raise ValueError("Task IDs must be distinct")
    if destination == repo or repo in destination.parents:
        raise ValueError("Use a sibling worktree directory")
    sha = git(repo, "rev-parse", base + "^{commit}")
    destination.mkdir(parents=True, exist_ok=False)
    manifest = {
        "repo": str(repo), "base_sha": sha,
        "tasks": {
            task: {"path": str(destination / task),
                   "status": "RESERVED"}
            for task in tasks
        },
    }
    file = destination / "manifest.json"
    atomic_json(file, manifest)
    for task, row in manifest["tasks"].items():
        try:
            git(repo, "worktree", "add", "--detach",
                row["path"], sha)
            row["status"] = "READY"
        except RuntimeError as exc:
            row["status"] = "ERROR"
            row["error"] = str(exc)
        atomic_json(file, manifest)
    return manifest


def clean(manifest_file):
    file = Path(manifest_file).resolve()
    root = file.parent
    manifest = json.loads(file.read_text(encoding="utf-8"))
    repo = Path(manifest["repo"]).resolve()
    for task, row in manifest["tasks"].items():
        valid_id(task)
        path = Path(row["path"]).resolve()
        if path.parent != root or path.name != task:
            raise ValueError("Manifest path escapes allocation")
        if row["status"] != "READY":
            continue
        # Git refuses dirty worktrees. Keep failed evidence.
        try:
            git(repo, "worktree", "remove", str(path))
            row["status"] = "REMOVED"
        except RuntimeError as exc:
            row["cleanup_error"] = str(exc)
        atomic_json(file, manifest)
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    add = sub.add_parser("allocate")
    add.add_argument("repo")
    add.add_argument("destination")
    add.add_argument("tasks", nargs="+")
    add.add_argument("--base", default="HEAD")
    rm = sub.add_parser("cleanup")
    rm.add_argument("manifest")
    args = ap.parse_args()
    try:
        if args.command == "allocate":
            data = allocate(
                args.repo, args.destination, args.tasks, args.base,
            )
        else:
            data = clean(args.manifest)
        print(json.dumps(data, indent=2))
        expected = "READY" if args.command == "allocate" else "REMOVED"
        return int(any(
            row["status"] != expected
            for row in data["tasks"].values()
        ))
    except (OSError, RuntimeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

