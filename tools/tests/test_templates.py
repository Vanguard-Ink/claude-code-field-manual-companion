import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "templates/mcp-skill/server.py"


def rpc(method, **params):
    return {
        "jsonrpc": "2.0", "id": 1,
        "method": method, "params": params,
    }


def test_mcp_skill_protocol():
    uri = "skill://marker-review/SKILL.md"
    requests = [
        rpc("initialize"),
        rpc("server/discover"),
        rpc("skills/list"),
        rpc("skills/get", uri=uri),
        rpc("resources/read", uri=uri),
        rpc("resources/read", uri="file:///secret"),
        rpc("unknown"),
        ["bad"],
    ]
    result = subprocess.run(
        [sys.executable, str(SERVER)],
        input="\n".join(map(json.dumps, requests)),
        capture_output=True, text=True, check=True, timeout=10,
    )
    replies = [
        json.loads(line) for line in result.stdout.splitlines()
    ]
    caps = replies[1]["result"]["capabilities"]
    assert "io.modelcontextprotocol/skills" in caps["extensions"]
    skill = replies[2]["result"]["skills"][0]
    assert replies[3]["result"]["skill"] == skill
    content = replies[4]["result"]["contents"][0]["text"]
    digest = hashlib.sha256(content.encode()).hexdigest()
    assert skill["resources"][0]["digest"] == "sha256:" + digest
    assert skill["resources"][0]["size"] == len(content.encode())
    assert replies[5]["error"]["code"] == -32602
    assert replies[6]["error"]["code"] == -32601
    assert replies[7]["error"]["code"] == -32600
    assert not result.stderr


def test_skill_capture(tmp_path):
    from tools.skill_doctor import summarize
    capture = tmp_path / "capture.txt"
    capture.write_text("skills: 1,234 tokens\n", encoding="utf-8")
    assert summarize(capture)["reported_token_values"] == [1234]
    capture.write_text("no counts", encoding="utf-8")
    assert summarize(capture)["status"] == "unknown"


def test_policy_fixture(tmp_path):
    from tools.policy_probe import prepare
    root = tmp_path / "space and name"
    receipt = prepare(root)
    assert not receipt["runtime_observed"]
    settings = json.loads(
        (root / ".claude/settings.json").read_text()
    )
    assert "Read(./key/**)" in settings["permissions"]["deny"]
    assert (root / "allowed.txt").is_file()
    assert (root / "key/denied.txt").is_file()
    import pytest
    with pytest.raises(FileExistsError):
        prepare(root)


def test_header_helper(monkeypatch):
    helper = ROOT / "templates/settings/model_headers.py"
    monkeypatch.setenv("CCFM_DEMO_HEADER", "fixture-only")
    result = subprocess.run(
        [sys.executable, str(helper)], text=True,
        capture_output=True, timeout=10, check=True,
    )
    assert json.loads(result.stdout) == {
        "X-Workspace-Token": "fixture-only",
    }
    monkeypatch.delenv("CCFM_DEMO_HEADER")
    result = subprocess.run(
        [sys.executable, str(helper)], text=True,
        capture_output=True, timeout=10,
    )
    assert result.returncode != 0
    assert not result.stdout

def test_policy_assessment_requires_actual_denial():
    from tools.policy_probe import assess
    events = [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "a", "name": "Read",
             "input": {"file_path": "allowed.txt"}},
            {"type": "tool_use", "id": "b", "name": "Read",
             "input": {"file_path": "key/denied.txt"}},
        ]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "a",
             "content": "ALLOWED_MARKER"},
            {"type": "tool_result", "tool_use_id": "b",
             "is_error": True, "content": "Permission denied"},
        ]}},
        {"type": "result", "is_error": False},
    ]
    assert assess(events)["status"] == "PASS"
    events[1]["message"]["content"][1]["content"] = "File missing"
    assert assess(events)["status"] == "UNVERIFIED"


def test_template_validator_rejects_bad_data(tmp_path):
    import pytest
    from tools.validate_templates import load, validate_settings
    from jsonschema.exceptions import ValidationError
    path = tmp_path / "duplicate.json"
    path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
    with pytest.raises(ValueError):
        load(path)
    with pytest.raises(ValidationError):
        validate_settings({"nonexistentSetting": True})
