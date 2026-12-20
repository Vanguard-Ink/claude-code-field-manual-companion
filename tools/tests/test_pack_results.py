import json
import zipfile

import pytest

from pack_results import pack


def test_sanitized_pack(tmp_path):
    source = tmp_path / "raw"
    source.mkdir()
    path = source / "run.json"
    path.write_text(json.dumps({
        "prompt_text": "secret-prompt",
        "owner": "Planted.User@example.com",
        "host": "secret-host",
        "usage": {"input_tokens": 34},
    }))
    raw = path.read_bytes()
    target = tmp_path / "pack.zip"
    manifest = pack(source, target, ["secret-host"])
    assert "run.json" in manifest["files"]
    with zipfile.ZipFile(target) as archive:
        text = archive.read("run.json").decode()
        assert "secret-prompt" not in text
        assert "example.com" not in text
        assert "secret-host" not in text
        assert json.loads(text)["usage"]["input_tokens"] == 34
    assert path.read_bytes() == raw
    with pytest.raises(FileExistsError):
        pack(source, target, ["secret-host"])


def test_pack_malformed_refused(tmp_path):
    source = tmp_path / "raw"
    source.mkdir()
    (source / "bad.json").write_text("{bad")
    dest = tmp_path / "pack.zip"
    with pytest.raises(ValueError):
        pack(source, dest, [])
    assert not dest.exists()

