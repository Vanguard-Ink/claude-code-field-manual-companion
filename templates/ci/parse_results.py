"""Parse print-mode evidence. A parsed result is not a grade."""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def checked_result(value):
    if not isinstance(value, dict):
        raise ValueError("result must be an object")
    if value.get("type") != "result":
        raise ValueError("missing result event")
    if not isinstance(value.get("subtype"), str):
        raise ValueError("missing subtype")
    if type(value.get("is_error")) is not bool:
        raise ValueError("missing error flag")
    if not isinstance(value.get("session_id"), str):
        raise ValueError("missing session ID")
    if not value["session_id"]:
        raise ValueError("empty session ID")
    if value["subtype"] == "success" and not value["is_error"]:
        if not isinstance(value.get("result"), str):
            raise ValueError("missing result text")
    earlier = value.get("earlier_results", [])
    if not isinstance(earlier, list):
        raise ValueError("earlier_results must be a list")
    if not all(isinstance(item, str) for item in earlier):
        raise ValueError("unsupported earlier_results item")
    return value


def parse_results(raw, *, stream=False, returncode=0):
    receipt = {
        "status": "ERROR",
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "returncode": returncode,
        "earlier_results": [],
        "final": None,
    }
    try:
        if stream:
            events = [decode(line) for line in raw.splitlines()
                      if line.strip()]
            if not events or not all(
                isinstance(e, dict) and
                isinstance(e.get("type"), str) for e in events
            ):
                raise ValueError("invalid stream")
            rows = [checked_result(e) for e in events
                    if e["type"] == "result"]
            if not rows or rows[-1] != events[-1]:
                raise ValueError("missing terminal result")
            if len(rows) != 1:
                raise ValueError("ambiguous terminal results")
            final = rows[-1]
        else:
            final = checked_result(decode(raw))
        receipt.update(
            final=final,
            earlier_results=final.get("earlier_results", []),
        )
        if returncode != 0 or final["is_error"]:
            raise ValueError("process or result error")
        if final["subtype"] != "success":
            raise ValueError("unsuccessful final subtype")
        receipt["status"] = "PARSED"
    except (ValueError, TypeError) as exc:
        receipt["reason"] = str(exc)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--stream", action="store_true")
    parser.add_argument("--returncode", type=int, required=True)
    args = parser.parse_args()
    try:
        raw = args.source.read_text(encoding="utf-8")
        result = parse_results(
            raw, stream=args.stream, returncode=args.returncode
        )
        print(json.dumps(result))
        return 0 if result["status"] == "PARSED" else 1
    except (OSError, UnicodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
