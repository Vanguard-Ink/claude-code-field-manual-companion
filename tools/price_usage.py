"""Reprice token buckets using dated USD list rates."""
import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path


def reprice(counts, rates):
    costs = {}
    for bucket, count in counts.items():
        if count is None:
            costs[bucket] = None
            continue
        if type(count) is not int or count < 0:
            raise ValueError("invalid token count")
        rate = rates.get(bucket)
        if count == 0:
            costs[bucket] = Decimal(0)
        elif rate is None:
            costs[bucket] = None
        else:
            amount = Decimal(str(rate))
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid rate")
            costs[bucket] = amount * count / 1_000_000
    missing = [bucket for bucket, value in costs.items()
               if value is None]
    # Missing cache-write TTL cannot be assumed to be 5 minutes.
    total = (
        None if missing else sum(costs.values(), Decimal(0))
    )
    return {
        "kind": "list_price_recomputation",
        "currency": "USD",
        "total": str(total) if total is not None else None,
        "costs": {k: str(v) if v is not None else None
                  for k, v in costs.items()},
        "unknown": missing,
    }


def estimate(counts, catalog, provider, model, prompt=None):
    if catalog.get("currency") != "USD":
        raise ValueError("unsupported currency")
    rates = catalog["providers"][provider][model]
    if "tiers" in rates:
        if type(prompt) is not int or prompt < 0:
            raise ValueError("per-request prompt length required")
        tier = "up_to_100k" if prompt <= 100000 else "over_100k"
        rates = rates["tiers"][tier]
    # Split write totals only if both TTLs reconcile.
    counts = dict(counts)
    total_write = counts.get("cache_write")
    if "cache_write_5m" in counts and "cache_write_1h" in counts:
        a = counts["cache_write_5m"]
        b = counts["cache_write_1h"]
        if all(v is not None for v in (total_write, a, b)):
            if a + b != total_write:
                raise ValueError("inconsistent cache-write TTLs")
        counts.pop("cache_write", None)
    elif total_write is not None:
        # Unsplit aggregate is deliberately unpriced unless zero.
        counts.pop("cache_write_5m", None)
        counts.pop("cache_write_1h", None)
    elif "cache_write_5m" in counts or "cache_write_1h" in counts:
        counts.setdefault("cache_write_5m", None)
        counts.setdefault("cache_write_1h", None)
        counts.pop("cache_write", None)
    for bucket in ("input", "output", "cache_read"):
        counts.setdefault(bucket, None)
    if not any(key.startswith("cache_write") for key in counts):
        counts["cache_write"] = None
    receipt = reprice(counts, rates)
    receipt.update(
        rate_date=catalog["as_of"], provider=provider, model=model
    )
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("usage", type=Path)
    parser.add_argument("rates", type=Path)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--prompt-tokens", type=int)
    args = parser.parse_args()
    try:
        usage = json.loads(args.usage.read_text(encoding="utf-8"))
        rates = json.loads(args.rates.read_text(encoding="utf-8"))
        result = estimate(
            usage, rates, args.provider, args.model,
            args.prompt_tokens
        )
        print(json.dumps(result, indent=2))
        return 0 if not result["unknown"] else 1
    except (ValueError, OSError, KeyError,
            ArithmeticError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
