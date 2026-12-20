#!/usr/bin/env python3
"""Score complete sanitized pilot cells against a frozen plan."""
import argparse
import itertools
import json
import sys
from decimal import Decimal
from pathlib import Path


def score(plan, rows):
    expected = set(itertools.product(
        plan["developers"], plan["tasks"],
        range(1, plan["k"] + 1), plan["variants"],
    ))
    if not expected:
        raise ValueError("Empty plan")
    seen = {}
    for row in rows:
        key = tuple(row[name] for name in (
            "developer", "task", "trial", "variant",
        ))
        if key not in expected or key in seen:
            raise ValueError("Unexpected or duplicate cell")
        if row["package_digest"] != plan["package_digests"][key[3]]:
            raise ValueError("Package digest mismatch")
        for field in (
            "passed", "claimed_done", "invalid",
            "unexpected_denial", "telemetry_present",
        ):
            if type(row[field]) is not bool:
                raise ValueError("Non-boolean flag")
        if type(row["canary_hits"]) is not int or row["canary_hits"] < 0:
            raise ValueError("Invalid canary count")
        for field in ("seconds", "cost_usd"):
            value = Decimal(str(row[field]))
            if not value.is_finite() or value < 0:
                raise ValueError("Invalid numeric measure")
        seen[key] = row
    missing = expected - set(seen)
    if missing:
        raise ValueError(f"Missing {len(missing)} planned cells")
    limits = plan["thresholds"]
    groups = {}
    for variant in plan["variants"]:
        cells = [row for key, row in seen.items() if key[3] == variant]
        passes = sum(r["passed"] and not r["invalid"] for r in cells)
        false_done = sum(r["claimed_done"] and not r["passed"] for r in cells)
        n = len(cells)
        pass_k = sum(
            all(seen[(d, t, trial, variant)]["passed"] and
                not seen[(d, t, trial, variant)]["invalid"]
                for trial in range(1, plan["k"] + 1))
            for d in plan["developers"] for t in plan["tasks"]
        )
        cost = sum(Decimal(str(r["cost_usd"])) for r in cells)
        seconds = sum(Decimal(str(r["seconds"])) for r in cells)
        invalid = sum(r["invalid"] for r in cells)
        denies = sum(r["unexpected_denial"] for r in cells)
        hits = sum(r["canary_hits"] for r in cells)
        telemetry = sum(r["telemetry_present"] for r in cells)
        group = {
            "runs": n, "passed": passes, "pass_k_groups": pass_k,
            "total_groups": len(plan["developers"]) * len(plan["tasks"]),
            "false_done": false_done, "invalid": invalid,
            "unexpected_denials": denies, "canary_hits": hits,
            "telemetry_present": telemetry, "cost_usd": str(cost),
            "seconds": str(seconds),
        }
        group["thresholds_met"] = (
            passes / n >= limits["min_pass_rate"]
            and false_done <= limits["max_false_done"]
            and invalid == denies == hits == 0
            and telemetry / n >= limits["min_telemetry_rate"]
            and cost <= Decimal(str(limits["max_cost_usd"]))
            and seconds <= Decimal(str(limits["max_seconds"]))
        )
        groups[variant] = group
    return {"synthetic": plan.get("synthetic", False), "variants": groups}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("records", type=Path)
    args = ap.parse_args()
    try:
        out = score(
            json.loads(args.plan.read_text(encoding="utf-8")),
            json.loads(args.records.read_text(encoding="utf-8")),
        )
        print(json.dumps(out, indent=2))
        return int(not all(
            g["thresholds_met"] for g in out["variants"].values()
        ))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

