import json
import sys
from pathlib import Path

import pytest

from lab_common import init_repo, git
from new_run import prepare_run
from run_labs import command
from worktree_run import allocate, clean


def test_new_run_frozen_inputs(tmp_path):
    run = prepare_run("lab-07", "gated", "T05",
                      run_id="fixed", runs=tmp_path)
    ws = run / "workspace"
    meta = json.loads((run / "input.json").read_text())
    assert meta["base_sha"] == git(ws, "rev-parse", "HEAD")
    assert meta["key_copied"] is False
    assert not (ws / "key").exists()
    assert (ws / ".claude/hooks/dod_gate.py").exists()
    assert (ws / "tests/acceptance/test_t05_pagination.py").exists()
    assert (run / "meta/dod-allowed.json").exists()
    with pytest.raises(FileExistsError):
        prepare_run("lab-07", "gated", "T05",
                    run_id="fixed", runs=tmp_path)


@pytest.mark.parametrize("lab,variant,item", [
    ("../lab-07", "gated", "T05"),
    ("lab-07", "gated", "../T05"),
    ("lab-07", "../gated", "T05"),
    ("lab-07", "unknown", "T05"),
    ("lab-07", "gated", "T999"),
])
def test_new_run_rejects_bad_selection(tmp_path, lab, variant, item):
    with pytest.raises(ValueError):
        prepare_run(lab, variant, item, runs=tmp_path)
    assert not list(tmp_path.iterdir())


def test_worktree_isolation(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    (repo / "file.txt").write_text("base")
    sha = init_repo(repo, "base")
    destination = tmp_path / "worktrees with spaces"
    manifest = allocate(repo, destination, ["one", "two"])
    assert manifest["base_sha"] == sha
    assert all(row["status"] == "READY"
               for row in manifest["tasks"].values())
    one = destination / "one"
    two = destination / "two"
    (one / "file.txt").write_text("changed")
    assert (two / "file.txt").read_text() == "base"
    result = clean(destination / "manifest.json")
    assert result["tasks"]["one"]["status"] == "READY"
    assert result["tasks"]["two"]["status"] == "REMOVED"
    assert (one / "file.txt").read_text() == "changed"


def test_worktree_duplicate_ids(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    (repo / "file").write_text("base")
    init_repo(repo, "base")
    with pytest.raises(ValueError):
        allocate(repo, tmp_path / "worktrees", ["task", "task"])

