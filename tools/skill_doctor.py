"""Normalize a manually captured /skill-doctor report."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def summarize(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    totals = []
    pattern = r"(?i)\b([\d,]+)\s+tokens\b"
    for number in re.findall(pattern, text):
        totals.append(int(number.replace(",", "")))
    return {
        "capture_sha256": hashlib.sha256(raw).hexdigest(),
        "reported_token_values": totals,
        "status": "observed" if totals else "unknown",
        "note": "Values in capture order; do not sum totals.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--before", type=Path)
    args = parser.parse_args()
    current = summarize(args.capture)
    if args.before:
        before = summarize(args.before)
        a = before["reported_token_values"]
        b = current["reported_token_values"]
        current["before"] = before
        current["delta_tokens"] = (
            b[0] - a[0] if len(a) == len(b) == 1 else None
        )
    report = json.dumps(current, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(report + "\n")
    else:
        print(report)


if __name__ == "__main__":
    main()
