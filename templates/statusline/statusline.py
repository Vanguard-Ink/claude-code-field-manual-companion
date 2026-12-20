"""Display the current model and reported context use."""

import json
import math
import sys


def get(data, *keys):
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def number(value):
    if (type(value) in (float, int) and math.isfinite(value)
            and value >= 0):
        return value
    return None


def percent(value):
    value = number(value)
    return "?" if value is None else str(int(value))


def model_context(data):
    model = get(data, "model", "display_name") or "?"
    model = " ".join(str(model).split())
    pct = percent(get(data, "context_window", "used_percentage"))
    return model, pct


def read_input():
    payload = sys.stdin.buffer.read(1048577)
    if len(payload) > 1048576:
        raise ValueError("status input too large")
    return json.loads(payload.decode("utf-8-sig"))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        data = read_input()
        model, pct = model_context(data)
        print(f"[{model}] {pct}% context")
    except (ValueError, OSError) as exc:
        print("Statusline: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
