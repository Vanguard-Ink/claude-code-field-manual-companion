"""Exercise the local receiver and existing canary fixtures."""
import gzip
import json
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

import pytest

from tools.canary_scan import scan
from tools.otlp_sink import decode_payload, make_handler, MAX_BYTES

ROOT = Path(__file__).resolve().parents[2]


def test_preserve_existing_canary_fixture():
    fixture = ROOT / "tools/fixtures"
    assert len(scan(fixture / "otlp-canary-dirty.jsonl",
                    ["CANARY-7f3a"])[1]) == 3
    assert scan(fixture / "otlp-canary-clean.jsonl",
                ["CANARY-7f3a"])[1] == []


def test_canary_in_json_key(tmp_path):
    path = tmp_path / "out.jsonl"
    path.write_text('{"CANARY": "x"}\n', encoding="utf-8")
    assert len(scan(path, ["CANARY"])[1]) == 1


def test_bounded_gzip_and_bad_payload():
    raw = gzip.compress(b" " * (MAX_BYTES + 1))
    with pytest.raises(ValueError):
        decode_payload(raw, "gzip", "/v1/metrics")
    with pytest.raises(ValueError):
        decode_payload(b"{}", "", "/v1/metrics")


def test_otlp_local_http(tmp_path):
    path = tmp_path / "captures.jsonl"
    server = HTTPServer(("127.0.0.1", 0), make_handler(path))
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({})
    )
    headers = {"Content-Type": "application/json",
               "Authorization": "Bearer CANARY"}
    try:
        request = urllib.request.Request(
            url + "/v1/metrics", headers=headers,
            data=b'{"resourceMetrics":[]}'
        )
        with opener.open(request, timeout=5) as response:
            assert response.status == 200
        record = json.loads(path.read_text(encoding="utf-8"))
        assert record["path"] == "/v1/metrics"
        assert not scan(path, ["CANARY"])[1]
        with pytest.raises(urllib.error.HTTPError) as error:
            opener.open(urllib.request.Request(
                url + "/unexpected", headers=headers, data=b"{}"
            ), timeout=5)
        assert error.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as error:
            opener.open(urllib.request.Request(
                url + "/v1/metrics",
                headers={"Content-Type": "text/plain"},
                data=b"invalid OTLP payload",
            ), timeout=5)
        assert error.value.code == 415
        assert len(path.read_text(encoding="utf-8").splitlines()) == 1
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_reconciliation_deduplicates_delta_and_preserves_missing():
    import importlib.util
    source = ROOT / "labs/lab-13-governance/compare_otel.py"
    spec = importlib.util.spec_from_file_location("reconcile", source)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def point(start, end, number):
        return {
            "startTimeUnixNano": str(start),
            "timeUnixNano": str(end), "asInt": str(number),
            "attributes": [
                {"key": "session.id",
                 "value": {"stringValue": "s1"}},
                {"key": "type", "value": {"stringValue": "input"}},
            ],
        }

    first = point(1, 2, 10)
    second = point(2, 3, 5)
    def payload(mode, points):
        return {"body": {"resourceMetrics": [{"scopeMetrics": [{
            "metrics": [{"name": "claude_code.token.usage",
                         "sum": {"aggregationTemporality": mode,
                                 "dataPoints": points}}]
        }]}]}}

    totals, audit = mod.read_metrics([
        payload(1, [first, second, first])
    ])
    assert totals["s1"]["input"] == 15
    assert audit["duplicates"] == 1
    result = mod.compare(totals, {"s1": {"input": 15}})
    assert not result[0]["different"]
    assert "cache_read" in result[0]["missing"]
    totals, audit = mod.read_metrics([
        payload(2, [point(1, 3, 15), point(1, 2, 10)])
    ])
    assert totals["s1"]["input"] == 15
