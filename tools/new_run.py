#!/usr/bin/env python3
"""Create a fresh frozen workspace; no model requests."""
import argparse
import json
import re
import shutil
import sys
import uuid
from datetime import UTC, datetime

from lab_common import (
    ROOT, PINNED_ROUNDUP, atomic_json, commit, copy_tree,
    digest_tree, init_repo, read, runs_root, task_match, write,
)


def valid_id(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


def prepare_run(lab, variant, item="", run_id=None, runs=None):
    valid_id(lab)
    valid_id(variant)
    if item:
        valid_id(item)
    runs = runs_root() if runs is None else runs.resolve()
    labdir = task_match(ROOT / "labs", lab)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    name = run_id or f"{lab}-{variant}-{stamp}-{uuid.uuid4().hex[:8]}"
    valid_id(name)
    src = ROOT / "sample-app"
    if lab == "lab-14":
        src = runs / "_cache/roundup-393187a"
        sha = runs / "_cache/roundup-baseline/source_sha"
        if not sha.is_file() or read(sha).strip() != PINNED_ROUNDUP:
            raise ValueError("Prepare the pinned Roundup cache first")
        if not (src / "roundup/cgi/templating.py").is_file():
            raise ValueError("Missing pinned Roundup source")
    if lab == "lab-15":
        raise ValueError("LAB-15 uses a separate pilot protocol")
    task = None
    change = None
    if (labdir / "tasks").is_dir():
        if not item:
            raise ValueError("An explicit task item is required")
        task = task_match(labdir / "tasks", item)
    if (labdir / "changes").is_dir():
        if not item:
            raise ValueError("An explicit change item is required")
        change = task_match(labdir / "changes", item)
    variants = labdir / "overlay"
    candidates = {variant, variant.rsplit("-", 1)[0]}
    if variants.is_dir() and not any(
        (variants / v).is_dir() for v in candidates
    ) and not (labdir / "local" / variant).is_dir():
        known = {
            "lab-11": {"shared", "local", "open"},
            "lab-12": {"caps"},
            "lab-13": {"otel-default", "otel-prompts"},
        }
        if variant not in known.get(lab, set()):
            raise ValueError(f"Unknown variant: {variant}")
    runs.mkdir(parents=True, exist_ok=True)
    dest = runs / name
    dest.mkdir(exist_ok=False)
    ws = dest / "workspace"
    meta = dest / "meta"
    meta.mkdir()
    write(meta / "creation_status", "RUNNING\n")
    try:
        copy_tree(src, ws)
        for overlay in dict.fromkeys(
            ["common", variant.rsplit("-", 1)[0], variant]
        ):
            folder = variants / overlay
            if folder.is_dir():
                copy_tree(folder, ws)
        (ws / ".keep").unlink(missing_ok=True)
        if (ws / "dot-env").exists():
            (ws / "dot-env").rename(ws / ".env")
        if task:
            target = ws / "tasks" / task.name
            target.mkdir(parents=True, exist_ok=True)
            for file in ("TASK.md", "DONE.md"):
                shutil.copyfile(task / file, target / file)
            acceptance = task / "acceptance"
            if acceptance.is_dir():
                copy_tree(acceptance, ws / "tests/acceptance")
            write(meta / "task_dir", str(task))
            allowed = ["notes/"]
            ref = task / "reference"
            if ref.is_dir():
                allowed += [
                    p.relative_to(ref).as_posix()
                    for p in ref.rglob("*") if p.is_file()
                ]
            if (task / "scope.txt").is_file():
                allowed += read(task / "scope.txt").splitlines()
            atomic_json(meta / "dod-allowed.json", allowed)
        settings = ws / ".claude/settings.json"
        if settings.exists() and json.loads(read(settings)).get("hooks"):
            hooks = ws / ".claude/hooks"
            hooks.mkdir(parents=True, exist_ok=True)
            for f in (ROOT / "templates/hooks").iterdir():
                if f.is_file() and not (hooks / f.name).exists():
                    shutil.copyfile(f, hooks / f.name)
            shutil.copyfile(
                ROOT / "templates/docs/canonical.txt",
                ws / ".claude/canonical.txt",
            )
        sha = init_repo(ws, f"lab base: {lab} {variant} {item}")
        write(meta / "base_sha", sha + "\n")
        exclude = ws / ".git/info/exclude"
        with exclude.open("a", encoding="utf-8") as out:
            out.write("\n__pycache__/\n*.pyc\n.pytest_cache/\n")
            out.write("/.claude/dod-base\n/.env\n")
            for suffix in dict.fromkeys(
                [variant.rsplit("-", 1)[-1], variant]
            ):
                local = labdir / "local" / suffix
                if not local.is_dir():
                    continue
                copy_tree(local, ws)
                for f in local.rglob("*"):
                    if f.is_file():
                        rel = f.relative_to(local).as_posix()
                        out.write("/" + rel + "\n")
        (ws / ".claude").mkdir(exist_ok=True)
        write(ws / ".claude/dod-base", sha + "\n")
        if change:
            copy_tree(change / "files", ws)
            target = ws / "tasks" / change.name
            target.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(change / "DONE.md", target / "DONE.md")
            commit(ws, f"change {change.name}")
            write(meta / "change_dir", str(change))
        created = datetime.now(UTC).isoformat()
        for k, v in {
            "lab": lab, "variant": variant, "item": item,
            "created_utc": created,
        }.items():
            write(meta / k, v + "\n")
        manifest = {
            "lab": lab, "variant": variant, "item": item,
            "run_id": name, "base_sha": sha,
            "source_digest": digest_tree(src),
            "workspace_digest": digest_tree(ws),
            "source": (
                PINNED_ROUNDUP if lab == "lab-14"
                else "sample-app"
            ),
            "created_utc": created,
            "key_copied": False,
            "key_access_enforcement": "unverified",
            "transcript_dir": "transcripts",
        }
        atomic_json(dest / "input.json", manifest)
        (dest / "transcripts").mkdir()
        write(meta / "creation_status", "READY\n")
    except Exception as fault:
        write(meta / "creation_status", "ERROR\n")
        write(meta / "creation_error", str(fault))
        raise
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab")
    parser.add_argument("variant")
    parser.add_argument("item", nargs="?", default="")
    parser.add_argument("--run-id")
    args = parser.parse_args()
    try:
        dest = prepare_run(
            args.lab, args.variant, args.item, args.run_id,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Run creation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Run created: {dest}")
    print(f'Workspace: "{dest / "workspace"}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

