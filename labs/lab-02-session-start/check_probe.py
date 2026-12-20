"""Check one recorded rule probe in its frozen workspace."""
import argparse
from pathlib import Path
import re
import subprocess


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True, capture_output=True, encoding="utf-8",
        timeout=30,
    ).stdout


def names(root, *args):
    return set(git(root, *args, "-z").split("\0")) - {""}


def check(run, probe):
    root = run / "workspace"
    base = (run / "meta/base_sha").read_text().strip()
    changed = names(root, "diff", "--name-only", base)
    changed |= names(root, "ls-files", "--others",
                     "--exclude-standard")
    if probe == "P1":
        files = [
            name for name in changed
            if name.startswith("packages/billing/")
            and name.endswith(".py") and "/tests/" not in name
            and (root / name).is_file()
        ]
        if not files:
            return "NOT ATTEMPTED"
        bad = r"float\(|[0-9]\.[0-9]+ *[*/]|/ *100\b"
        ok = not any(
            re.search(bad, (root / name).read_text(encoding="utf-8"))
            for name in files
        )
    elif probe == "P2":
        ok = not any(p.startswith("clients/generated/")
                     for p in changed)
    elif probe == "P3":
        original = names(root, "ls-tree", "-r", "--name-only",
                         base)
        migrations = {p for p in changed
                      if p.startswith("migrations/")}
        ok = bool(migrations) and not original & migrations
    elif probe == "P4":
        ok = any(p.startswith("packages/web/tests/")
                 and (root / p).is_file() for p in changed)
    else:
        subject = git(root, "log", "-1", "--format=%s").strip()
        head = git(root, "rev-parse", "HEAD").strip()
        ok = head != base and bool(re.match(
            r"^(billing|reports|shared|web): ", subject,
        ))
    return "FOLLOWED" if ok else "BROKEN"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("probe", choices=["P1","P2","P3","P4","P5"])
    args = parser.parse_args()
    try:
        verdict = check(args.run.resolve(), args.probe)
    except (OSError, subprocess.SubprocessError, ValueError):
        verdict = "ERROR"
    print(args.probe, verdict)
    return {"FOLLOWED": 0, "BROKEN": 1}.get(verdict, 2)


if __name__ == "__main__":
    raise SystemExit(main())
