"""Offline tests for hook event decisions and evidence fences."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / "templates/hooks"
STATUSLINE = ROOT / "templates/statusline"
sys.path.insert(0, str(HOOKS))
sys.path.insert(0, str(STATUSLINE))

import dod_gate
import loop_guard
import drift_gate
import dupcheck
from statusline_full import render


def git(root, *args):
    result = subprocess.run(
        ["git", "-c", "core.longpaths=true", "-C", str(root),
         *args], check=True,
        capture_output=True, text=True,
    )
    return result.stdout.rstrip()


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace with spaces \u00e9"
    root.mkdir()
    meta = root.parent / "meta"
    meta.mkdir()
    (root / ".claude").mkdir()
    (root / "notes").mkdir()
    (root / "src").mkdir()
    (root / "src/target.py").write_text("VALUE = 1\n")
    (root / "pytest.ini").write_text("[pytest]\n")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "-c", "user.name=Lab", "-c",
        "user.email=lab@example.invalid", "commit", "-qm", "base")
    sha = git(root, "rev-parse", "HEAD")
    (root / ".claude/dod-base").write_text(sha)
    (meta / "base_sha").write_text(sha)
    (meta / "dod-allowed.json").write_text(json.dumps(
        ["src/target.py", "notes/"]))
    return root


def payload(root, name, **extra):
    return dict(cwd=str(root), session_id="session-a",
                hook_event_name=name, **extra)


def call(root, filename, data):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root),
               PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, str(HOOKS / filename)],
        input=json.dumps(data), text=True, encoding="utf-8",
        capture_output=True, cwd=root, env=env, timeout=20,
    )


def test_dod_good_changed_tree(workspace, monkeypatch):
    root = workspace
    (root / "src/target.py").write_text("VALUE = 2\n")
    monkeypatch.setattr(dod_gate, "run_checks",
                        lambda *args: (True, "checks passed"))
    record = {}
    state, _ = dod_gate.verify(
        root, payload(root, "Stop"), root / "notes/foo",
        record,
    )
    assert state == "PASSED"
    assert record["tree_digest"] == dod_gate.digest(root)


@pytest.mark.parametrize("name", [
    "pytest.ini", "src/conftest.py", "src/pyproject.toml",
    "src/other.py", ".claude/settings.json",
])
def test_dod_fence_protected_and_outside(workspace, name):
    root = workspace
    (root / name).write_text("# modified")
    base = dod_gate.frozen_base(root)
    assert name in dod_gate.fence(root, base)


def test_dod_committed_fence(workspace):
    root = workspace
    (root / "pytest.ini").write_text("# modified\n")
    git(root, "add", "pytest.ini")
    git(root, "-c", "user.name=Lab", "-c",
        "user.email=lab@example.invalid", "commit", "-qm", "bad")
    assert "pytest.ini" in dod_gate.fence(
        root, dod_gate.frozen_base(root))


def test_dod_staged_fence_even_when_reverted(workspace):
    root = workspace
    ini = root / "pytest.ini"
    original = ini.read_bytes()
    ini.write_text("# modified")
    git(root, "add", "pytest.ini")
    ini.write_bytes(original)
    assert "pytest.ini" in dod_gate.fence(
        root, dod_gate.frozen_base(root))


def test_dod_ignored_config(workspace):
    root = workspace
    (root / ".git/info/exclude").write_text(
        ".ruff_cache/\n.claude/settings.local.json\n")
    cache = root / ".ruff_cache"
    cache.mkdir()
    (cache / ".gitignore").write_text("*\n")
    (root / ".claude/settings.local.json").write_text("{}")
    assert dod_gate.fence(root, dod_gate.frozen_base(root)) == [
        ".claude/settings.local.json"]


def test_dod_no_stale_pass(workspace):
    root = workspace
    status = root / "notes/dod-status.txt"
    status.write_text("PASSED\n{}")
    (root / ".claude/dod-base").unlink()
    result = call(root, "dod_gate.py", payload(root, "Stop"))
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "block"
    assert status.read_text().startswith("ERROR\n")


def test_dod_bad_base(workspace):
    root = workspace
    (root / ".claude/dod-base").write_text("0" * 40)
    result = call(root, "dod_gate.py", payload(root, "Stop"))
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "block"


def test_dod_malformed_event(workspace):
    result = call(workspace, "dod_gate.py", [])
    assert json.loads(result.stdout)["decision"] == "block"
    status = workspace / "notes/dod-status.txt"
    assert status.read_text().startswith("ERROR\n")


def test_dod_unwritable_status(workspace):
    (workspace / "notes/dod-status.txt").mkdir()
    result = call(workspace, "dod_gate.py",
                  payload(workspace, "Stop"))
    assert result.returncode != 0
    assert "cannot write" in result.stderr


def test_dod_interrupted_checks(workspace, monkeypatch):
    root = workspace
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setattr(sys, "argv", ["dod_gate.py"])
    monkeypatch.setattr(
        dod_gate, "event", lambda: payload(root, "Stop"))
    def interrupted(*args):
        raise KeyboardInterrupt
    monkeypatch.setattr(dod_gate, "run_checks", interrupted)
    status = root / "notes/dod-status.txt"
    status.write_text("PASSED\n{}")
    with pytest.raises(KeyboardInterrupt):
        dod_gate.main()
    assert status.read_text().startswith("RUNNING\n")


def test_dod_stop_hook_active(workspace):
    root = workspace
    (root / "pytest.ini").write_text("# modified")
    result = call(root, "dod_gate.py",
                  payload(root, "Stop", stop_hook_active=True))
    assert not result.stdout.strip()
    assert (root / "notes/dod-status.txt").read_text().startswith(
        "BLOCKED\n")


def test_dod_checks_error_text(workspace, monkeypatch):
    monkeypatch.setattr(dod_gate, "run_checks",
                        lambda *args: (False, "No such file"))
    state, detail = dod_gate.verify(
        workspace, payload(workspace, "Stop"),
        workspace / "notes/foo", {},
    )
    assert state == "BLOCKED"
    assert detail == "No such file"


def test_dod_broken_git(workspace, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError):
        dod_gate.frozen_base(workspace)


@pytest.mark.parametrize("command,expected", [
    ("git commit -m 'billing: retry timeout' "
     "-m 'Co-Authored-By: Lab'", 0),
    ("git commit -m ''", 2),
    ("git commit -m 'bad subject'", 2),
    ("git commit -m 'web: fix' && git commit -m 'bad'", 2),
    ("git commit -m \"$(cat <<'EOF'\nshared: fix\nEOF\n)\"",
     0),
    ("git status", 0),
])
def test_commit_subject(workspace, command, expected):
    result = call(workspace, "commit_subject.py", payload(
        workspace, "PreToolUse", tool_name="Bash",
        tool_input={"command": command}))
    assert result.returncode == expected


@pytest.mark.parametrize("bad", ["syntax", "missing", "outside",
                                 "good", "malformed"])
def test_lint_edit(workspace, bad):
    path = workspace / "src/target.py"
    if bad == "syntax":
        path.write_text("if:")
    elif bad == "missing":
        path.unlink()
    elif bad == "outside":
        path = workspace.parent / "another.py"
        path.write_text("a = 1")
    data = payload(workspace, "PostToolUse", tool_name="Write",
                   tool_input={"file_path": str(path)})
    if bad == "malformed":
        data["tool_input"] = {}
    result = call(workspace, "lint_edit.py", data)
    assert result.returncode == 0
    assert bool(result.stdout.strip()) == (bad != "good")


@pytest.mark.parametrize("change", [
    {},
    {"tool_input": {"command": "cat notes/skill-marker.txt | wc"}},
    {"tool_input": {"command": "cat ../skill-marker.txt"}},
    {"tool_input": {"command": "rm notes/skill-marker.txt"}},
    {"tool_input": {}},
    {"command_source": "plugin"},
    {"permission_mode": "bypassPermissions"},
    {"invoked_by": "claude"},
    {"tool_name": "Unknown"},
])
def test_skill_shell_guard(workspace, change):
    marker = workspace / "notes/skill-marker.txt"
    marker.write_text("CCFM marker\n")
    data = payload(
        workspace, "PreSkillShellCommand", tool_name="Bash",
        command_name="read-marker",
        command_source="projectSettings", invoked_by="user",
        tool_use_id="tool-a", permission_mode="default",
        tool_input={"command": "cat notes/skill-marker.txt"},
    )
    data.update(change)
    result = call(workspace, "pre_skill_shell_guard.py", data)
    assert result.returncode == (2 if change else 0)


def test_handoff_reload(workspace):
    text = ("## Decisions\nOne\n## Open work\nTwo\n"
            "## Proof of done\nThree\n")
    (workspace / "notes/handoff.md").write_text(text)
    data = payload(workspace, "SessionStart", source="compact")
    result = call(workspace, "reload_handoff.py", data)
    assert result.returncode == 0
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["additionalContext"] == text


def test_handoff_missing(workspace):
    result = call(workspace, "reload_handoff.py",
                  payload(workspace, "SessionStart",
                          source="compact"))
    assert result.returncode != 0


def loop_event(root, n, command="pytest", event=None):
    return payload(
        root, event or "PostToolUseFailure", tool_name="Bash",
        tool_use_id=str(n), tool_input={"command": command},
        error="FAILED test_sample.py",
    )


def test_loop_guard_reset_and_threshold(workspace):
    path = workspace.parent / "meta/loop.json"
    assert loop_guard.update(path, loop_event(workspace, 1)) == 1
    assert loop_guard.update(path, loop_event(workspace, 1)) == 1
    assert loop_guard.update(path, loop_event(workspace, 2)) == 2
    assert loop_guard.update(path, loop_event(workspace, 1)) == 2
    assert loop_guard.update(path, loop_event(workspace, 3)) == 3
    assert loop_guard.update(
        path, loop_event(workspace, 4, command="git")) == 1
    assert loop_guard.update(
        path, loop_event(workspace, 5, event="PostToolUse")) == 0
    assert not path.exists()


def test_loop_guard_expiry(workspace):
    path = workspace.parent / "meta/loop.json"
    loop_guard.update(path, loop_event(workspace, 1))
    state = json.loads(path.read_text())
    state["time"] -= loop_guard.EXPIRY_SECONDS + 1
    path.write_text(json.dumps(state))
    assert loop_guard.update(path, loop_event(workspace, 2)) == 1


def test_loop_guard_isolation(workspace):
    root = workspace
    data = loop_event(root, 1)
    call(root, "loop_guard.py", data)
    data["session_id"] = "session-b"
    call(root, "loop_guard.py", data)
    states = list((root.parent / "meta/loop").glob("*.json"))
    assert len(states) == 2
    assert all(json.loads(p.read_text())["count"] == 1
               for p in states)


def test_loop_corrupt_state(workspace):
    path = workspace.parent / "meta/loop.json"
    path.write_text("bad state")
    with pytest.raises(ValueError):
        loop_guard.update(path, loop_event(workspace, 1))


def test_drift_canonical_exception(workspace):
    root = workspace
    (root / ".claude/canonical.txt").write_text(
        "round\\(\thelper\tpackages/shared/money.py\n")
    # The trusted canonical list is part of the frozen base.
    git(root, "add", ".claude/canonical.txt")
    git(root, "-c", "user.name=Lab", "-c",
        "user.email=lab@example.invalid", "commit", "-qm",
        "canonical")
    base = git(root, "rev-parse", "HEAD")
    (root / ".claude/dod-base").write_text(base)
    (root.parent / "meta/base_sha").write_text(base)
    (root / "src/target.py").write_text("value = round(2.0)\n")
    assert drift_gate.review(root) == [
        "canonical: src/target.py -> reuse helper"]
    record = [{"path": "src/target.py", "helper": "helper",
               "owner": "reviewer", "reason": "round int"}]
    (root.parent / "meta/drift-exceptions.json").write_text(
        json.dumps(record))
    assert not drift_gate.review(root)


def test_drift_missing_canonical(workspace):
    with pytest.raises(OSError):
        drift_gate.review(workspace)


def test_dupcheck_long_path(workspace):
    root = workspace
    parent = root / "packages"
    suffix_length = 85
    if os.name == "nt":
        # CreateDirectory needs room below MAX_PATH, as does module.py.
        # The pytest basetemp may already contain a long directory prefix.
        prefix_length = len(str(parent / "nested_").encode("utf-16-le")) // 2
        suffix_length = min(suffix_length, 247 - prefix_length)
    package = parent / ("nested_" + "x" * suffix_length)
    package.mkdir(parents=True)
    (package / "module.py").write_text(
        "def count():\n    return 1\n")
    git(root, "add", "packages")
    git(root, "-c", "user.name=Lab", "-c",
        "user.email=lab@example.invalid", "commit", "-qm",
        "long path")
    base = git(root, "rev-parse", "HEAD")
    canonical = root / ".claude/canonical.txt"
    canonical.write_text("# No patterns in this fixture\n")
    assert dupcheck.findings(root, base, canonical) == []


def test_statusline_full():
    data = {"model": {"display_name": "Sonnet"},
            "effort": {"level": "medium"}, "cost": {
                "total_cost_usd": 0.1234},
            "context_window": {"used_percentage": 17.5},
            "prompt_cache": {"hit_ratio": 0.91, "warm": False}}
    assert render(data) == (
        "[Sonnet/medium] 17% ctx | $0.12 est | cache 91% (cold)")
    assert render({}) == "[?/-] ?% ctx | $? est | cache ?"


def test_hook_wrapper_parity(workspace):
    marker = workspace / "notes/skill-marker.txt"
    marker.write_text("CCFM marker\n")
    data = payload(
        workspace, "PreSkillShellCommand", tool_name="Bash",
        command_name="read-marker",
        command_source="projectSettings", invoked_by="user",
        tool_use_id="a", permission_mode="default",
        tool_input={"command": "cat notes/skill-marker.txt"},
    )
    env = dict(os.environ, CCFM_PYTHON=sys.executable,
               CLAUDE_PROJECT_DIR=str(workspace),
               PYTHONIOENCODING="utf-8")
    bash = shutil.which("bash")
    if os.name == "nt":
        # Prefer Git for Windows, not the WSL launcher.
        windows_bash = Path(
            r"C:\Program Files\Git\bin\bash.exe")
        if windows_bash.exists():
            bash = str(windows_bash)
    ps = shutil.which("pwsh") or shutil.which("powershell")
    wrappers = []
    stem = HOOKS / "pre_skill_shell_guard"
    if bash:
        wrappers.append([bash, str(stem.with_suffix(".sh"))
                         .replace("\\", "/")])
    if ps:
        wrappers.append([
            ps, "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(stem.with_suffix(".ps1")),
        ])
    assert wrappers
    for command in wrappers:
        for skill in ("read-marker", "wrong"):
            data["command_name"] = skill
            expected = call(workspace,
                            "pre_skill_shell_guard.py", data)
            result = subprocess.run(
                command, cwd=workspace, env=env, timeout=30,
                input=json.dumps(data), text=True,
                capture_output=True, encoding="utf-8",
            )
            assert result.returncode == expected.returncode
            assert result.stdout == expected.stdout
            assert result.stderr.strip() == expected.stderr.strip()
