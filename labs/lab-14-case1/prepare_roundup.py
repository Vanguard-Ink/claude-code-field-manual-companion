#!/usr/bin/env python3
"""Provision the exact pinned Roundup source for offline checks."""
import argparse
import hashlib
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from lab_common import (
    PINNED_ROUNDUP, atomic_json, digest_tree, git,
    read, run, runs_root, write,
)


def prepare(cache, source=None):
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / "roundup-393187a"
    baseline = cache / "roundup-baseline"
    baseline.mkdir(exist_ok=True)
    if dest.exists():
        sha_file = baseline / "source_sha"
        if not sha_file.is_file() or read(sha_file).strip() != PINNED_ROUNDUP:
            raise ValueError("Existing cache has no pinned receipt")
        return dest
    if source is None:
        source = cache / "roundup-upstream"
        if not source.exists():
            p = run([
                "git", "clone", "--no-checkout",
                "https://github.com/roundup-tracker/roundup",
                source,
            ], timeout=600)
            if p.returncode:
                raise RuntimeError(p.stderr[-1000:])
    sha = git(source, "rev-parse", PINNED_ROUNDUP + "^{commit}")
    if sha != PINNED_ROUNDUP:
        raise ValueError("Unexpected Roundup revision")
    with tempfile.TemporaryDirectory(dir=cache) as scratch:
        archive = Path(scratch) / "source.zip"
        git(source, "archive", "--format=zip",
            "-o", str(archive), sha)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        staged = Path(scratch) / "tree"
        staged.mkdir()
        with zipfile.ZipFile(archive) as package:
            for entry in package.namelist():
                target = (staged / entry).resolve()
                if not target.is_relative_to(staged.resolve()):
                    raise ValueError("Archive path escapes cache")
            package.extractall(staged)
        manifest = {
            "commit": sha, "archive_sha256": digest,
            "source_digest": digest_tree(staged),
        }
        staged.rename(dest)
    write(baseline / "source_sha", sha + "\n")
    atomic_json(baseline / "source.json", manifest)
    return dest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", type=Path)
    source.add_argument("--clone", action="store_true")
    args = ap.parse_args()
    try:
        path = prepare(runs_root() / "_cache", args.source)
        print(f"Pinned source ready at {path}")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

