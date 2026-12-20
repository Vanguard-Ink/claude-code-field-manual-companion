"""Offline synthetic accounting regression cases."""
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

from tools.price_usage import estimate, reprice
from tools.recount_usage import (
    cumulative_deltas, read_terminal, request_groups, usage_buckets,
)

ROOT = Path(__file__).resolve().parents[2]


def event(out, cache_read=0, cache_write=0, child=0):
    def tokens(n, cr=0, cw=0):
        return {
            "inputTokens": 10, "outputTokens": n,
            "cacheReadInputTokens": cr,
            "cacheCreationInputTokens": cw,
        }
    mu = {"claude-sonnet-x": tokens(out, cache_read, cache_write)}
    if child:
        mu["claude-haiku-x"] = tokens(child)
    return {
        "type": "result", "session_id": "s1",
        "subtype": "success", "is_error": False, "result": "ok",
        "modelUsage": mu, "total_cost_usd": 0.10,
        "usage": {"input_tokens": 0, "output_tokens": 0},
    }


def test_original_runner_cumulative_delta():
    spec = importlib.util.spec_from_file_location(
        "rl", ROOT / "tools" / "run-labs.py"
    )
    rl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rl)
    turns, sid = [], None
    for value, sonnet in [(0.10, 100), (0.25, 300)]:
        record = event(sonnet, child=50)
        for usage in record["modelUsage"].values():
            usage["inputTokens"] = 0
        record["total_cost_usd"] = value
        turn = rl.parse_stream(json.dumps(record))
        rl.apply_delta(turn, turns, sid)
        sid = turn["session_id"]
        turns.append(turn)
    assert [turn["total_tokens"] for turn in turns] == [150, 200]
    assert [round(t["cost_usd"], 2) for t in turns] == [.10, .15]
    assert [t["other_model_tokens"] for t in turns] == [50, 0]


def test_cumulative_repeated_and_resume():
    one = event(100, 25, 30, 7)
    two = event(150, 50, 30, 7)
    first, duplicate, final = cumulative_deltas([one, one, two])
    assert first["claude-sonnet-x"] == {
        "input": 10, "output": 100, "cache_read": 25,
        "cache_write": 30,
    }
    assert all(v == 0 for v in duplicate["claude-sonnet-x"].values())
    assert final["claude-sonnet-x"]["output"] == 50
    assert final["claude-sonnet-x"]["cache_read"] == 25
    assert final["claude-haiku-x"]["output"] == 0


def test_cumulative_backward_is_invalid():
    with pytest.raises(ValueError, match="non-monotonic"):
        cumulative_deltas([event(20), event(10)])


def test_missing_fields_are_unknown():
    record = event(3)
    del record["modelUsage"]["claude-sonnet-x"]["cacheReadInputTokens"]
    assert usage_buckets(record)["claude-sonnet-x"]["cache_read"] is None


@pytest.mark.parametrize("raw", ["junk", '{"type":"assistant"}', "[]"])
def test_malformed_transcript(raw):
    with pytest.raises(ValueError):
        read_terminal(raw)


def test_same_model_child_separate_and_repeated_event():
    def request(ident, child):
        return {
            "type": "assistant", "session_id": "s1",
            "parent_tool_use_id": child,
            "message": {"id": ident, "model": "sonnet",
                        "usage": {"output_tokens": 4}},
        }
    parent = request("p", None)
    child = request("c", "tool1")
    assert request_groups([parent, child, child]) == {
        "parent": {"output": 4}, "child": {"output": 4}
    }


def test_decimal_and_unknown():
    result = reprice({"input": 100, "cache_write": None},
                     {"input": "2.50"})
    assert Decimal(result["costs"]["input"]) == Decimal("0.00025")
    assert result["total"] is None
    assert result["unknown"] == ["cache_write"]


def test_rate_tiers_and_cache_ttl():
    path = ROOT / "labs/lab-03-sessions/rates.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    counts = {"input": 100000, "output": 1000, "cache_read": 0,
              "cache_write_5m": 1000, "cache_write_1h": 0,
              "cache_write": 1000}
    low = estimate(counts, catalog, "anthropic-api",
                   "claude-haiku-5-5", 100000)
    high = estimate(counts, catalog, "anthropic-api",
                    "claude-haiku-5-5", 100001)
    assert Decimal(high["total"]) == Decimal(low["total"]) * 5
    counts.pop("cache_write_5m")
    counts.pop("cache_write_1h")
    unknown = estimate(counts, catalog, "anthropic-api",
                       "claude-sonnet-5-5")
    assert unknown["unknown"] == ["cache_write"]
