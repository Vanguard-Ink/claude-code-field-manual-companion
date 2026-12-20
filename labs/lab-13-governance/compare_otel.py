"""Reconcile recorded OTLP metrics with cumulative transcripts."""
import argparse
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

tools = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(tools))
from recount_usage import (
    cost_value, cumulative_deltas, read_terminal, usage_buckets,
)

BUCKETS = {"input": "input", "output": "output",
           "cacheRead": "cache_read",
           "cacheCreation": "cache_write"}


def attrs(values):
    return {
        item["key"]: next(iter(item["value"].values()), None)
        for item in values or []
    }


def identity(values):
    # Keep agent and effort series apart.
    return json.dumps(values, sort_keys=True, default=str)


def value_present(value):
    return bool(value) and value not in (
        "<REDACTED>", "REDACTED", "[REDACTED]"
    )


def read_metrics(records):
    series, seen, prompts = {}, {}, defaultdict(int)
    duplicate = missing_time = 0
    for record in records:
        body = record["body"]
        for resource in body.get("resourceMetrics", []):
            source = resource.get("resource", {})
            ra = attrs(source.get("attributes"))
            for scope in resource.get("scopeMetrics", []):
                scope_id = identity(scope.get("scope", {}))
                for metric in scope.get("metrics", []):
                    name = metric["name"]
                    if name not in (
                        "claude_code.cost.usage",
                        "claude_code.token.usage",
                    ):
                        continue
                    data = metric.get("sum", {})
                    mode = data.get("aggregationTemporality")
                    if mode not in (1, 2):
                        raise ValueError("unknown temporality")
                    for point in data.get("dataPoints", []):
                        values = attrs(point.get("attributes"))
                        pa = {**ra, **values}
                        key = name, scope_id, identity(pa)
                        start = point.get("startTimeUnixNano")
                        end = point.get("timeUnixNano")
                        raw = point.get(
                            "asDouble", point.get("asInt")
                        )
                        value = Decimal(str(raw))
                        if not value.is_finite() or value < 0:
                            raise ValueError("invalid count")
                        stamp = key, start, end
                        if start is not None and end is not None:
                            if stamp in seen:
                                if seen[stamp] != value:
                                    raise ValueError("conflict")
                                duplicate += 1
                                continue
                            seen[stamp] = value
                        else:
                            missing_time += 1
                        previous = series.get((key, start))
                        if previous and previous[0] != mode:
                            raise ValueError("mixed temporality")
                        if mode == 1 and previous:
                            value += previous[2]
                        elif mode == 2 and previous and end:
                            old_end = previous[1]
                            if (old_end and
                                    int(end) < int(old_end)):
                                continue
                        series[(key, start)] = (
                            mode, end, value, pa
                        )
        for resource in body.get("resourceLogs", []):
            for scope in resource.get("scopeLogs", []):
                for log in scope.get("logRecords", []):
                    a = attrs(log.get("attributes"))
                    for key in ("prompt", "prompt_text"):
                        if value_present(a.get(key)):
                            prompts["prompt_text"] += 1
                    for key in ("response", "text"):
                        if value_present(a.get(key)):
                            prompts["response_text"] += 1
    totals = defaultdict(lambda: defaultdict(Decimal))
    for (key, _), (_, _, value, pa) in series.items():
        name = key[0]
        sid = str(pa.get("session.id", "unknown"))
        if name.endswith("token.usage"):
            bucket = BUCKETS.get(pa.get("type"), "unknown")
            totals[sid][bucket] += value
        else:
            totals[sid]["cost"] += value
    return totals, {
        "duplicates": duplicate,
        "missing_timestamps": missing_time,
        "content_attributes": dict(prompts),
    }


def read_transcripts(runs):
    records = []
    sessions = {}
    for run in runs:
        for path in sorted((run / "transcripts").glob("*.jsonl")):
            raw = path.read_text(encoding="utf-8")
            result, _ = read_terminal(raw)
            records.append(result)
            sessions[result["session_id"]] = result
    cumulative_deltas(records)
    totals = {}
    for sid, result in sessions.items():
        counts = usage_buckets(result).values()
        row = {}
        for label in BUCKETS.values():
            values = [item[label] for item in counts]
            row[label] = None if None in values else sum(values)
        row["cost"] = cost_value(result)
        totals[sid] = row
    return totals


def compare(otel, transcripts):
    rows = []
    for sid in sorted(otel.keys() | transcripts.keys()):
        metric = otel.get(sid, {})
        transcript = transcripts.get(sid, {})
        gaps, differences = [], []
        for name in [*BUCKETS.values(), "cost"]:
            before, after = transcript.get(name), metric.get(name)
            if before is None or after is None:
                gaps.append(name)
            elif before != after:
                differences.append(name)
        rows.append({
            "session": sid, "transcript": transcript,
            "otel": dict(metric), "missing": gaps,
            "different": differences,
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("runs", type=Path, nargs="*")
    parser.add_argument("--max-cost", type=Decimal)
    args = parser.parse_args()
    try:
        records = [json.loads(line, parse_float=Decimal)
                   for line in args.capture.read_text(
                       encoding="utf-8"
                   ).splitlines() if line.strip()]
        otel, audit = read_metrics(records)
        rows = compare(otel, read_transcripts(args.runs))
        spent = sum(row.get("cost", 0) for row in otel.values())
        cap = args.max_cost
        alert = cap is not None and spent > cap
        report = {"sessions": rows, **audit, "alert": alert}
        print("Prompt and response text in OTel events")
        print(json.dumps(report, default=str, indent=2))
        # Inspection without transcripts is allowed. A requested
        # A reconciliation requires matching observations.
        mismatch = any(row["missing"] or row["different"]
                       for row in rows)
        return 1 if (
            alert or audit["content_attributes"]
            or (args.runs and (not rows or mismatch
                              or audit["missing_timestamps"]))
        ) else 0
    except (ValueError, ArithmeticError, OSError,
            KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
