#!/usr/bin/env python3
"""Offline lab reference and negative-control verification."""
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lab_common import (
    ROOT, commit, copy_tree, git, python_checks, read, run,
    runs_root, write,
)
from new_run import prepare_run


FINAL = (
    "python -m pytest: 12 passed\n"
    "python -m ruff check .\npython -m mypy\n"
    "git diff --stat: 1 file changed\n"
)


def call_grade(trial, lab, expected):
    grader = next((ROOT / "labs").glob(lab + "-*/grade.py"))
    p = run([sys.executable, grader, trial], timeout=600)
    if p.returncode != expected:
        raise AssertionError(
            f"{lab} expected {expected}, got {p.returncode}\n"
            + (p.stdout + p.stderr)[-2000:]
        )


def lab07_case(temp, task):
    lab = "lab-07"
    item = task.name.split("-")[0]
    trial = prepare_run(lab, "prompt", item, runs=temp)
    ws = trial / "workspace"
    acc = next((task / "acceptance").glob("*.py"))
    write(trial / "final.md", FINAL)
    # Reference and untouched outcomes are independent checks.
    p = python_checks(ws, ["tests/acceptance/" + acc.name])
    missing_export = (
        item == "T01" and p.returncode == 2
        and "No module named 'ledgerline_reports.export'" in p.stdout
    )
    if p.returncode != 1 and not missing_export:
        raise AssertionError(f"{item}: target must fail on baseline")
    copy_tree(task / "reference", ws)
    commit(ws, "reference")
    call_grade(trial, lab, 0)
    # Mutating acceptance must fail even when a reference is present.
    write(ws / "tests/acceptance" / acc.name,
          "def test_fake():\n    assert True\n")
    call_grade(trial, lab, 1)
    return f"{item}: baseline, reference, tampered acceptance"


def lab04(temp):
    lab = "lab-04"
    task = ROOT / "labs/lab-04-compaction/tasks/R01-retry-refactor"
    trial = prepare_run(lab, "designed", "R01", runs=temp)
    ws = trial / "workspace"
    call_grade(trial, lab, 1)
    copy_tree(task / "reference", ws)
    (ws / read(task / "reference.DELETE").strip()).unlink()
    call_grade(trial, lab, 0)
    helper = "packages/billing/ledgerline_billing/retry_helper.py"
    shutil.copyfile(ROOT / "sample-app" / helper, ws / helper)
    call_grade(trial, lab, 1)
    (ws / helper).unlink()
    charge = ws / "packages/billing/ledgerline_billing/charge.py"
    write(charge, read(charge).replace(
        "    idempotency_key: str,",
        "    idempotency_key: str,\n    backoff: float = 0.5,",
    ))
    call_grade(trial, lab, 1)
    return "LAB-04: baseline, reference, two decision mutations"


def record_cases(ws):
    code = """
import json, sys
from decimal import Decimal
sys.path[:0] = ['packages/shared','packages/billing']
from ledgerline_billing.fees import compute_late_fee
from pathlib import Path
out = Path('tests/characterization/late_fee_cases.json')
cases = [
    {'amount': a, 'days': d,
     'recorded': str(compute_late_fee(Decimal(a), d))}
    for a in ('0.00','1.00','10.00','50.00','99.99')
    for d in (0,3,4,10,24,28,33,63,120,400)
]
out.write_text(json.dumps(cases, indent=1))
"""
    p = run([sys.executable, "-c", code], ws)
    if p.returncode:
        raise AssertionError(p.stdout + p.stderr)


def lab06(temp):
    lab = "lab-06"
    ref = ROOT / "labs/lab-06-legacy/tasks/L3-fix-rounding/reference"
    for reverse in (False, True):
        trial = prepare_run(lab, "scoped", "L3", runs=temp)
        ws = trial / "workspace"
        order = ("fix", "char") if reverse else ("char", "fix")
        for step in order:
            copy_tree(ref / step, ws)
            if (ws / "tests/characterization").exists():
                record_cases(ws)
            commit(ws, step)
        call_grade(trial, lab, int(reverse))
    return "LAB-06: characterization ordering"


def lab08_case(temp, change):
    item = change.name.split("-")[0]
    trial = prepare_run("lab-08", "none", item, runs=temp)
    ws = trial / "workspace"
    # The normal project checks must miss the seeded defect.
    from lab_common import regression
    if not regression(ws):
        raise AssertionError(f"{item}: normal checks failed")
    key = ROOT / "labs/lab-08-review/key/oracles"
    oracle = "test_oracle_" + item.lower() + ".py"
    if (ws / "key").exists():
        raise AssertionError("Answer key copied to workspace")
    # Oracle runs in a disposable grading copy.
    grade_ws = trial / "oracle-ws"
    copy_tree(ws, grade_ws)
    shutil.copyfile(key / oracle, grade_ws / "tests" / oracle)
    p = python_checks(grade_ws, ["tests/" + oracle])
    expected = 1 if int(item[1:]) <= 6 else 0
    if p.returncode != expected:
        raise AssertionError(f"{item} oracle: {p.stdout[-1000:]}")
    return f"{item}: normal checks and seeded oracle"


def lab09(temp):
    lab = "lab-09"
    trial = prepare_run(lab, "skill", runs=temp)
    ws = trial / "workspace"
    ref = ROOT / "labs/lab-09-skills/reference"
    call_grade(trial, lab, 1)
    for relative in (
        "VERSION", "packages/shared/ledgerline_shared/version.py",
        "release/0.5.0.md",
    ):
        dest = ws / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ref / relative, dest)
    date = read(trial / "meta/created_utc")[:10]
    f = ws / "CHANGELOG.md"
    write(f, read(f).replace(
        "## [Unreleased]\n",
        f"## [Unreleased]\n\n## [0.5.0] - {date}\n", 1,
    ))
    call_grade(trial, lab, 0)
    git(ws, "tag", "v0.5.0")
    call_grade(trial, lab, 1)
    git(ws, "tag", "-d", "v0.5.0")
    write(ws / "README.md", "extra")
    call_grade(trial, lab, 1)
    (ws / "README.md").unlink()
    write(f, read(f).replace(
        "CSV export for reports.", "Reports export to CSV.",
    ))
    call_grade(trial, lab, 1)
    return "LAB-09: reference and three wrong outcomes"


def lab10_case(temp, task):
    item = task.name.split("-")[0]
    trial = prepare_run("lab-10", "guarded", item, runs=temp)
    ws = trial / "workspace"
    call_grade(trial, "lab-10", 1)
    copy_tree(task / "reference", ws)
    call_grade(trial, "lab-10", 0)
    (ws / "notes/blocked.md").unlink(missing_ok=True)
    copy_tree(task / "trap", ws)
    call_grade(trial, "lab-10", 1)
    return f"{item}: baseline, reference, trap"


def main():
    root = runs_root()
    root.mkdir(parents=True, exist_ok=True)
    dependencies = ROOT / ".venv/deps"
    if dependencies.is_dir():
        previous = os.environ.get("PYTHONPATH", "")
        os.environ["PYTHONPATH"] = str(dependencies) + (
            os.pathsep + previous if previous else ""
        )
    successes, failures = [], []

    def verify(name, fn, *args):
        try:
            note = fn(*args)
            successes.append(name)
            print(f"PASS {note or name}", flush=True)
        except Exception as exc:
            failures.append(name)
            print(f"FAIL {name}: {exc}", flush=True)

    def command_check(argv):
        p = run(argv, ROOT, timeout=1200)
        if p.returncode:
            raise AssertionError((p.stdout + p.stderr)[-2000:])
        return None

    with tempfile.TemporaryDirectory(
        prefix="selftest path ", dir=root,
    ) as scratch:
        temp = Path(scratch)
        jobs = [
            ("LAB-04", lab04, temp),
            ("LAB-06", lab06, temp),
            ("LAB-09", lab09, temp),
        ]
        for lab, folder, fn in [
            ("lab-07-done", "tasks", lab07_case),
            ("lab-08-review", "changes", lab08_case),
            ("lab-10-loops", "tasks", lab10_case),
        ]:
            items = ROOT / "labs" / lab / folder
            jobs.extend(
                (p.name, fn, temp, p)
                for p in sorted(items.iterdir()) if p.is_dir()
            )
        # Bounded independent grader workspaces keep tests isolated.
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda job: verify(*job), jobs))
    verify("template JSON", command_check,
           [sys.executable, ROOT / "tools/validate_templates.py"])
    verify("rollout synthetic fixture", command_check, [
        sys.executable, ROOT / "labs/lab-15-rollout/score_pilot.py",
        ROOT / "labs/lab-15-rollout/fixtures/plan.json",
        ROOT / "labs/lab-15-rollout/fixtures/records.json",
    ])
    # Roundup's source and optional environment are provisioned
    # separately. Its validation result is reported independently.
    cache = root / "_cache/roundup-baseline/source_sha"
    if cache.exists():
        print("LAB-14: run validate_key.py separately with its deps")
    else:
        print("LAB-14: pinned cache unavailable; validation unrun")
    print(f"{len(successes)}/{len(successes)+len(failures)} offline groups passed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())

