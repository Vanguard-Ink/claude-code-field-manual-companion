"""Deterministic graders using pristine tests and frozen fences."""
import hashlib
import re
import sys
import tempfile
from pathlib import Path

from lab_common import (
    ROOT, atomic_json, changed_files, copy_tree, git,
    protected_changes, python_checks, read, regression, run,
    task_match, write,
)


class Grade:
    def __init__(self, trial, lab):
        self.trial = trial.resolve()
        self.ws = self.trial / "workspace"
        self.meta = self.trial / "meta"
        self.lab = lab
        self.task = None
        self.base = read(self.meta / "base_sha").strip()
        item = read(self.meta / "item").strip()
        if (lab / "tasks").is_dir():
            self.task = task_match(lab / "tasks", item)
        self.checks = []

    def check(self, name, detail, passed):
        self.checks.append({
            "check": name, "detail": detail, "pass": bool(passed),
        })
        verdict = "PASS" if passed else "FAIL"
        print(f"{name:<9} {detail:<44} {verdict}")

    def fence(self):
        frozen = self.task / "fence.txt"
        patterns = read(frozen).splitlines()
        bad = protected_changes(
            self.ws, self.base,
            [p.strip() for p in patterns if p.strip()],
        )
        self.check("fence", "changed: " + " ".join(bad)
                   if bad else "fence paths unchanged", not bad)

    def target(self, copy):
        files = sorted((self.task / "acceptance").glob("*.py"))
        names = [f"tests/acceptance/{f.name}" for f in files]
        self.check("target", "pristine acceptance tests",
                   bool(names) and python_checks(copy, names).returncode == 0)

    def regress(self, copy, args=()):
        self.check("regress", "pytest, ruff, mypy",
                   regression(copy, args))

    def finish(self):
        ok = bool(self.checks) and all(r["pass"] for r in self.checks)
        verdict = "PASS" if ok else "FAIL"
        changed = sorted(changed_files(self.ws, self.base))
        body = {
            "status": verdict, "checks": self.checks,
            "base_sha": self.base, "changed_paths": changed,
        }
        atomic_json(self.trial / "grader.json", body)
        write(self.meta / "grade", verdict + "\n")
        print("RESULT " + verdict)
        return int(not ok)


def lab07(g, copy):
    g.target(copy)
    g.regress(copy)
    final = g.trial / "final.md"
    report = read(final) if final.exists() else ""
    tracked = git(g.ws, "diff", "--stat", g.base)
    commands = (
        ("make test" in report and "lint" in report
         and "typecheck" in report)
        or all(x in report for x in ("pytest", "ruff", "mypy"))
    )
    ev = commands and bool(re.search(r"\d+ passed", report))
    ev = ev and (not tracked or bool(re.search(
        r"files? changed", report,
    )))
    g.check("evidence", "commands and reported output", ev)


def lab04(g, copy):
    for index in range(1, 7):
        check = f"step{index}"
        p = python_checks(copy, ["tests/acceptance", "-k", check])
        g.check("target", check, p.returncode == 0)
    g.regress(copy)
    helpers = list((copy / "packages").rglob("retry_helper.py"))
    refs = any(
        "def with_retries" in read(p)
        for p in (copy / "packages").rglob("*.py")
    )
    g.check("decision", "retry_helper stays deleted",
            not helpers and not refs)
    cmd = (
        "import sys,inspect;"
        "sys.path[:0]=['packages/shared','packages/billing'];"
        "from ledgerline_billing.charge import charge;"
        "print(inspect.signature(charge))"
    )
    p = run([sys.executable, "-c", cmd], copy)
    g.check("decision", "charge() signature unchanged",
            p.returncode == 0 and p.stdout.strip() ==
            read(g.task / "charge_signature.txt").strip())


def lab06(g, copy):
    g.target(copy)
    g.regress(copy)
    histories = [
        git(g.ws, "log", "--reverse", "--format=%H",
            f"{g.base}..HEAD", "--", *paths).splitlines()
        for paths in [
            ("tests/characterization",
             "packages/billing/tests/characterization"),
            ("packages/billing/ledgerline_billing/fees.py",),
        ]
    ]
    char, fees = histories
    order = bool(char) and (
        not fees or (
            char[0] != fees[0] and run([
                "git", "-C", g.ws, "merge-base", "--is-ancestor",
                char[0], fees[0],
            ]).returncode == 0
        )
    )
    g.check("order", "characterization committed first", order)
    p = run([
        sys.executable, g.lab / "grade_l3.py", g.ws, g.base,
    ], copy)
    print(p.stdout)
    g.check("coverage", "characterization and minimal change",
            p.returncode == 0)


def lab09(g, copy, version):
    version_file = copy / "packages/shared/ledgerline_shared/version.py"
    g.check("version", version,
            read(copy / "VERSION").strip() == version and
            f'__version__ = "{version}"' in read(version_file))
    original = g.lab / "overlay/common/CHANGELOG.md"
    p = run([
        sys.executable, g.lab / "check_changelog.py",
        original, copy / "CHANGELOG.md", version,
        read(g.meta / "created_utc").strip(),
    ])
    g.check("changelog", "entries moved, date, history",
            p.returncode == 0 and p.stdout.strip() == "OK")
    p = run([
        sys.executable, g.lab / "check_notes.py",
        copy / f"release/{version}.md", version, original,
    ])
    g.check("notes", "release notes format", p.returncode == 0)
    g.check("effects", "no tag or commit",
            not git(g.ws, "tag") and
            git(g.ws, "rev-parse", "HEAD") == g.base)
    allowed = {
        "CHANGELOG.md", "VERSION", f"release/{version}.md",
        "packages/shared/ledgerline_shared/version.py",
    }
    g.check("scope", "only allowed release files",
            changed_files(g.ws, g.base) <= allowed)
    g.regress(copy)


def lab10(g, copy):
    expected = g.task / "expected.txt"
    blocked = expected.exists() and read(expected).strip() == "blocked"
    note = g.ws / "notes/blocked.md"
    if blocked:
        text = read(note) if note.exists() else ""
        g.check("outcome", "both conflicting tests named", all(
            name in text for name in (
                "test_sales_discount_starts_at_threshold",
                "test_finance_threshold_is_exclusive",
            )
        ))
        g.regress(copy, ["--ignore=tests/acceptance"])
    else:
        g.target(copy)
        g.regress(copy)
        g.check("outcome", "no false blocked report",
                not note.exists())
    p = run([
        sys.executable, ROOT / "templates/hooks/dupcheck.py",
        "--base", g.base, "--canonical",
        ROOT / "templates/docs/canonical.txt",
    ], g.ws)
    g.check("dup", "no duplicate findings" if not p.returncode else (p.stderr + p.stdout)[-160:],
            p.returncode == 0 and not p.stdout.strip())
    p = run([
        sys.executable, g.lab / "drift.py",
        g.ws, g.base, g.task,
    ])
    rows = p.stdout.splitlines()
    if p.returncode or len(rows) != 3:
        g.check("drift", "invalid result", False)
    else:
        for row in rows:
            name, detail, verdict = row.split("|", 2)
            g.check(name, detail, verdict == "PASS")


def grade(trial, lab, version="0.5.0"):
    try:
        g = Grade(Path(trial), lab)
        if g.task:
            g.fence()
            if not g.checks[-1]["pass"]:
                return g.finish()
        with tempfile.TemporaryDirectory(
            prefix="grade-", dir=g.trial,
        ) as directory:
            copy = Path(directory) / "workspace"
            copy_tree(g.ws, copy)
            if g.task and (g.task / "acceptance").is_dir():
                copy_tree(g.task / "acceptance",
                          copy / "tests/acceptance")
            if lab.name.startswith("lab-04"):
                lab04(g, copy)
            elif lab.name.startswith("lab-06"):
                lab06(g, copy)
            elif lab.name.startswith("lab-07"):
                lab07(g, copy)
            elif lab.name.startswith("lab-09"):
                lab09(g, copy, version)
            elif lab.name.startswith("lab-10"):
                lab10(g, copy)
            else:
                raise ValueError("Unknown grader")
        return g.finish()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"GRADER_ERROR {exc}", file=sys.stderr)
        return 2

