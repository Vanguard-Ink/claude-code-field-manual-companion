"""Scan OTLP JSONL for synthetic canaries and personal markers."""
import argparse
import json
import sys
from pathlib import Path


def walk(node, path, canary, hits):
    if isinstance(node, dict):
        if "key" in node and "value" in node:
            if canary in str(node["key"]):
                hits.append(path + ".key")
            walk(node["value"], path + ".value", canary, hits)
            for key, value in node.items():
                if key not in ("key", "value"):
                    walk(value, path + "." + key, canary, hits)
            return
        for key, value in node.items():
            if canary in key:
                hits.append(path + ".key")
            walk(value, path + "." + key, canary, hits)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            walk(value, f"{path}[{index}]", canary, hits)
    elif isinstance(node, str) and canary in node:
        hits.append(path)


def scan(source, markers):
    hits = []
    lines = 0
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            lines += 1
            record = json.loads(line)
            for marker in markers:
                if not marker:
                    raise ValueError("empty canary")
                walk(record, f"line{lines}", marker, hits)
    return lines, hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("canary", nargs="+")
    args = parser.parse_args()
    try:
        lines, hits = scan(args.source, args.canary)
    except (OSError, ValueError) as exc:
        print("invalid or unreadable export", file=sys.stderr)
        return 2
    if not lines:
        print("nothing to scan: the export is empty")
        return 2
    # Do not echo attribute names that contain canaries.
    for hit in hits:
        for marker in args.canary:
            hit = hit.replace(marker, "[REDACTED]")
        print(hit)
    print(f"{len(hits)} hit(s) in {lines} export line(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
