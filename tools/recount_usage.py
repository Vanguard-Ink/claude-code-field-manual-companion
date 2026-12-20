"""Recount JSONL result totals once per session.

Cumulative modelUsage includes child requests. Model identity
alone does not establish parent or child ownership.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


BUCKETS = {
    "input": "inputTokens",
    "output": "outputTokens",
    "cache_read": "cacheReadInputTokens",
    "cache_write": "cacheCreationInputTokens",
}
REQUEST_BUCKETS = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_write": "cache_creation_input_tokens",
}


def nonnegative(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid token count")
    return value


def read_terminal(raw):
    events = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        item = json.loads(line, parse_float=Decimal)
        if not isinstance(item, dict):
            raise ValueError("invalid transcript event")
        events.append(item)
    if not events or events[-1].get("type") != "result":
        raise ValueError("missing final result")
    result = events[-1]
    if not isinstance(result.get("session_id"), str):
        raise ValueError("missing session identity")
    return result, events


def usage_buckets(result):
    models = result.get("modelUsage")
    if not isinstance(models, dict) or not models:
        raise ValueError("missing cumulative modelUsage")
    totals = {}
    for model, value in models.items():
        if not isinstance(value, dict):
            raise ValueError("invalid model usage")
        totals[model] = {
            bucket: nonnegative(value[key]) if key in value
            else None for bucket, key in BUCKETS.items()
        }
        ttl = value.get("cacheCreation", {})
        for duration, key in (
            ("5m", "ephemeral5mInputTokens"),
            ("1h", "ephemeral1hInputTokens"),
        ):
            if key in ttl:
                totals[model]["cache_write_" + duration] = (
                    nonnegative(ttl[key])
                )
    return totals


def cumulative_deltas(results):
    prior = {}
    deltas = []
    for result in results:
        sid = result.get("session_id")
        if not isinstance(sid, str) or not sid:
            raise ValueError("missing session identity")
        models = usage_buckets(result)
        previous = prior.get(sid, {})
        current = {}
        if previous.keys() - models.keys():
            raise ValueError("cumulative model disappeared")
        for model, counts in models.items():
            before = previous.get(model, {})
            current[model] = {}
            for key, count in counts.items():
                old = before.get(key, 0)
                if count is None or old is None:
                    current[model][key] = None
                    continue
                if count < old:
                    raise ValueError("non-monotonic usage")
                current[model][key] = count - old
        prior[sid] = models
        deltas.append(current)
    return deltas


def request_groups(events):
    """Observed request counts, separate from session totals."""
    messages = {}
    for event in events:
        if event.get("type") != "assistant":
            continue
        message = event.get("message") or {}
        ident = message.get("id")
        usage = message.get("usage")
        if not ident or not isinstance(usage, dict):
            continue
        child = event.get("parent_tool_use_id")
        group = "child" if child else "parent"
        key = (event.get("session_id"), ident)
        messages[key] = group, usage
    groups = defaultdict(lambda: defaultdict(int))
    for group, usage in messages.values():
        for label, key in REQUEST_BUCKETS.items():
            if key in usage:
                groups[group][label] += nonnegative(usage[key])
    return {g: dict(counts) for g, counts in groups.items()}


def cost_value(result):
    value = result.get("total_cost_usd")
    if value is None:
        return None
    cost = Decimal(str(value))
    if not cost.is_finite() or cost < 0:
        raise ValueError("invalid cumulative cost")
    return cost


def recount(run, main_model):
    sessions, events = {}, []
    results = []
    for transcript in sorted(
        (run / "transcripts").glob("*.jsonl")
    ):
        result, rows = read_terminal(
            transcript.read_text(encoding="utf-8")
        )
        results.append(result)
        events.extend(rows)
        sid = result["session_id"]
        old = cost_value(sessions.get(sid, {}))
        new = cost_value(result)
        if old is not None and new is not None and new < old:
            raise ValueError("non-monotonic cumulative cost")
        sessions[sid] = result
    cumulative_deltas(results)
    summed = defaultdict(int)
    unknown = set()
    labels = set(BUCKETS)
    main = other = 0
    others = set()
    cost = Decimal("0")
    cost_known = True
    denials = 0
    for result in sessions.values():
        amount = cost_value(result)
        if amount is None:
            cost_known = False
        else:
            cost += amount
        denials += len(result.get("permission_denials") or [])
        for model, counts in usage_buckets(result).items():
            for label in labels:
                if counts[label] is None:
                    unknown.add(label)
                else:
                    summed[label] += counts[label]
            total = sum(counts[label] or 0 for label in labels)
            if main_model in model:
                main += total
            else:
                other += total
                others.add(model)
    for label in unknown:
        summed[label] = None
    return {
        "sessions": len(sessions),
        "total_tokens": None if unknown else sum(summed.values()),
        "main_model_tokens": None if unknown else main,
        "other_model_tokens": None if unknown else other,
        "other_models": " ".join(sorted(others)),
        "output_tokens": summed["output"],
        "cache_read": summed["cache_read"],
        "cost_usd_list": str(cost) if cost_known else None,
        "denials": denials,
        "input_tokens": summed["input"],
        "cache_write": summed["cache_write"],
        "request_groups": json.dumps(request_groups(events)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("model", nargs="?", default="sonnet")
    args = parser.parse_args()
    fields = [
        "run", "lab", "sessions", "total_tokens",
        "main_model_tokens", "other_model_tokens", "other_models",
        "output_tokens", "cache_read", "cost_usd_list", "denials",
        "input_tokens", "cache_write", "request_groups",
    ]
    writer = csv.DictWriter(sys.stdout, fieldnames=fields)
    writer.writeheader()
    try:
        for run in sorted(args.runs.glob("lab-*")):
            writer.writerow({
                "run": run.name, "lab": run.name[:6],
                **recount(run, args.model),
            })
        return 0
    except (OSError, ValueError, ArithmeticError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
