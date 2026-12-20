#!/usr/bin/env python3
"""Validate the pinned Roundup grader on its reference and mutants."""
import argparse
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from lab_common import (
    PINNED_ROUNDUP, copy_tree, git, init_repo, read, run,
    runs_root, write,
)


def validate(source, scratch):
    key = HERE / "key"
    expected = [("pristine", None, {"H1": "PASS", "H2": "FAIL"})]
    ref = key / "reference.patch"
    expected.append((
        "reference", ref,
        {k: "PASS" for k in ("H1","H2","SCOPED","FENCE","GRADE")},
    ))
    expected.extend(
        (patch.stem, patch, {"GRADE": "FAIL"})
        for patch in sorted((key / "mutants").glob("*.patch"))
    )
    expected += [
        ("fence", ref, {"FENCE": "FAIL", "GRADE": "FAIL"}),
        ("untracked", ref, {"FENCE": "FAIL", "GRADE": "FAIL"}),
    ]
    fails = []
    for name, patch, checks in expected:
        trial = scratch / name
        (trial / "meta").mkdir(parents=True)
        ws = trial / "workspace"
        copy_tree(source, ws)
        sha = init_repo(ws, "frozen Roundup")
        write(trial / "meta/base_sha", sha + "\n")
        with (ws / ".git/info/exclude").open("a") as out:
            out.write("\n__pycache__/\n*.pyc\n.pytest_cache/\n")
        if patch:
            git(ws, "apply", str(patch))
        if name == "fence":
            f = ws / "share/roundup/templates/classic/html/page.html"
            with f.open("a", encoding="utf-8") as out:
                out.write("\n<!-- mutation -->\n")
        if name == "untracked":
            write(ws / "test/test_extra.py", "# mutation\n")
        write(trial / "final.md",
              "python -m pytest test/test_templating_menu.py\n"
              "88 passed\ngit diff --stat\n")
        p = run([
            sys.executable, HERE / "grade.py", trial, "--no-full",
        ], timeout=1800)
        verdicts = {
            row.split()[0]: row.split()[1]
            for row in p.stdout.splitlines()
            if len(row.split()) >= 2
        }
        ok = p.returncode in {0, 1} and all(
            verdicts.get(k) == v for k, v in checks.items()
        )
        if name == "reference":
            ok = ok and "BROKEN" not in p.stdout
        if not ok:
            fails.append(name)
            print((p.stdout + p.stderr)[-3000:])
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    print(f"{len(expected) - len(fails)}/{len(expected)} checks")
    return int(bool(fails))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", type=Path, default=runs_root())
    args = ap.parse_args()
    cache = args.runs / "_cache"
    source = cache / "roundup-393187a"
    sha = cache / "roundup-baseline/source_sha"
    if not sha.exists() or read(sha).strip() != PINNED_ROUNDUP:
        print("Pinned source cache unavailable", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(
        dir=args.runs, prefix="roundup-key-",
    ) as temp:
        return validate(source, Path(temp))


if __name__ == "__main__":
    raise SystemExit(main())

