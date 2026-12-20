"""Synthetic equivalents of original CI fence and fan-out cases."""
import importlib.util
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

CI = Path(__file__).resolve().parents[2] / "templates/ci"
sys.path.insert(0, str(CI))
from dod_step import freeze, git, grade
from fan_out import run
from parse_results import parse_results


def terminal(**changes):
    return {
        "type": "result", "subtype": "success",
        "is_error": False, "session_id": "s1", "result": "Done",
        **changes,
    }


def test_old_and_new_results():
    old = parse_results(json.dumps(terminal()))
    new = parse_results(json.dumps(terminal(
        earlier_results=["Started", "Waiting"]
    )))
    assert old["status"] == new["status"] == "PARSED"
    assert old["earlier_results"] == []
    assert new["earlier_results"] == ["Started", "Waiting"]
    assert new["final"]["result"] == "Done"


@pytest.mark.parametrize("result", [
    "junk", "[]", "{}", '"result"',
    '{"type":"result","type":"result"}',
])
def test_reject_malformed_result(result):
    assert parse_results(result)["status"] == "ERROR"


@pytest.mark.parametrize("result", [
    terminal(is_error=True), terminal(subtype="error_max_turns"),
    terminal(earlier_results={"result": "Done"}),
    terminal(earlier_results=[42]),
    terminal(session_id=None),
])
def test_reject_false_done(result):
    assert parse_results(json.dumps(result))["status"] == "ERROR"


def test_nonzero_and_partial_stream():
    raw = json.dumps(terminal())
    assert parse_results(raw, returncode=3)["status"] == "ERROR"
    assert parse_results(
        '{"type":"assistant"}\n' + raw, stream=True
    )["status"] == "PARSED"
    assert parse_results(
        raw + '\n{"type":"assistant"}', stream=True
    )["status"] == "ERROR"
    assert parse_results(
        raw + "\n" + raw, stream=True
    )["status"] == "ERROR"


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=fixture",
        "-c", "user.email=fixture@example.invalid",
        "commit", "-qm", "fixture")
    return freeze(repo, "HEAD")


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "repo with spaces"
    repo.mkdir()
    (repo / ".claude").mkdir()
    (repo / "src").mkdir()
    (repo / "tests").mkdir()
    (repo / ".gitignore").write_text(
        "runs/\n__pycache__/\n.pytest_cache/\n", encoding="utf-8"
    )
    (repo / "src/app.py").write_text("VALUE=1\n", encoding="utf-8")
    (repo / "tests/test_app.py").write_text(
        "from pathlib import Path\n"
        "def test_app():\n"
        "    assert 'BROKEN' not in Path('src/app.py').read_text()\n",
        encoding="utf-8"
    )
    (repo / ".claude/dod.json").write_text(
        json.dumps({"allowed_paths": ["src/app.py"],
                    "test_path": "tests"}), encoding="utf-8"
    )
    git(repo, "init", "-q")
    return repo, commit(repo)


@pytest.mark.parametrize("changed", [
    "tests/test_app.py", ".claude/dod.json", "conftest.py",
    "pytest.ini", "pytest.toml", "lib/conftest.py",
    "src/new.py", ".gitignore",
])
def test_fence_rejects_committed_config_or_test(repository, changed):
    repo, base = repository
    path = repo / changed
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# altered\n", encoding="utf-8")
    commit(repo)
    assert grade(repo, base)["status"] == "BLOCKED"


def test_independent_grade_success_and_failure(repository):
    repo, base = repository
    app = repo / "src/app.py"
    app.write_text("VALUE=2\n", encoding="utf-8")
    receipt = grade(repo, base)
    assert receipt["status"] == "PASSED", receipt
    app.write_text("BROKEN=True\n", encoding="utf-8")
    assert grade(repo, base)["status"] == "BLOCKED"


def test_clean_tree_grade_does_not_create_cache(repository):
    repo, base = repository
    assert git(repo, "status", "--porcelain") == ""
    receipt = grade(repo, base)
    assert receipt["status"] == "PASSED", receipt
    assert receipt["paths"] == []
    assert not (repo / ".pytest_cache").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_post_test_fence_records_rejection_paths(repository, monkeypatch):
    import dod_step

    repo, base = repository

    def mutate(root, config):
        (root / ".gitignore").write_text("changed\n", encoding="utf-8")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(dod_step, "run_tests", mutate)
    receipt = grade(repo, base)
    assert receipt["status"] == "BLOCKED", receipt
    assert receipt["paths"] == [".gitignore"]


def test_unknown_base(repository):
    repo, _ = repository
    assert grade(repo, "deadbeef")["status"] == "ERROR"


def test_unstaged_and_untracked_fence(repository):
    repo, base = repository
    (repo / "tests/new.py").write_text("x", encoding="utf-8")
    assert grade(repo, base)["status"] == "BLOCKED"


def test_original_eleven_fanout_items(repository, monkeypatch):
    import fan_out

    repo, _ = repository
    tasks = [
        "crash.py", "good.py", "bad-fence.py", "turns.py",
        "broke.py", "a/x.py", "b/x.py", "sneaky.py",
        "lock.py", "junk.py", "last.py",
    ]
    for name in tasks:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("VALUE=1\n", encoding="utf-8")
    config = {"allowed_paths": tasks, "test_path": "tests"}
    (repo / ".claude/dod.json").write_text(
        json.dumps(config), encoding="utf-8"
    )
    (repo / "tests/test_app.py").write_text(
        "from pathlib import Path\n"
        "def test_app():\n"
        "    assert 'BROKEN' not in Path('broke.py').read_text()\n",
        encoding="utf-8",
    )
    base = commit(repo)
    taskfile = repo / "tasks.txt"
    taskfile.write_text("\n".join(tasks), encoding="utf-8")

    def fake(wt, file, args, config_dir):
        raw = json.dumps(terminal())
        rc = 0
        if file == "crash.py":
            return SimpleNamespace(returncode=1, stdout="")
        if file == "turns.py":
            raw = json.dumps(terminal(
                subtype="error_max_turns", is_error=True
            ))
            return SimpleNamespace(returncode=1, stdout=raw)
        (wt / file).write_text(
            "BROKEN" if file == "broke.py" else "VALUE=2",
            encoding="utf-8"
        )
        if file in {"bad-fence.py", "sneaky.py"}:
            (wt / "Makefile").write_text("noop:", encoding="utf-8")
        if file == "sneaky.py":
            commit(wt)
        if file == "lock.py":
            index_path = git(
                wt, "rev-parse", "--git-path", "index.lock"
            ).strip()
            Path(index_path).touch()
        if file == "junk.py":
            raw = "junk"
        return SimpleNamespace(returncode=rc, stdout=raw)

    monkeypatch.setattr(fan_out, "invoke", fake)
    args = SimpleNamespace(
        base=base, tasks=taskfile, budget=Decimal("1"),
        total_budget=Decimal("11"), timeout=30,
    )
    output, rows = run(repo, args)
    assert [r["file"] for r in rows] == tasks
    assert [r["ok"] for r in rows] == [
        "no", "yes", "no", "no", "no", "yes",
        "yes", "no", "no", "no", "yes",
    ], rows
    assert rows[2]["fence"] == rows[7]["fence"] == "changed"
    assert rows[4]["tests"] == "fail"
    assert rows[8]["fence"] == "git-error"
    assert (output / "wt-0003").exists()
    assert not (output / "wt-0002").exists()
    assert (output / "manifest.txt").read_text() == "\n".join(tasks)
