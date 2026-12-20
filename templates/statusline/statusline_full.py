"""Display model, effort, context, estimated cost and cache."""

import sys

from statusline import (
    get,
    model_context,
    number,
    percent,
    read_input,
)


def render(data):
    model, pct = model_context(data)
    effort = get(data, "effort", "level") or "-"
    effort = " ".join(str(effort).split())
    cost = number(get(data, "cost", "total_cost_usd"))
    estimate = "$?" if cost is None else f"${cost:.2f}"
    hit = number(get(data, "prompt_cache", "hit_ratio"))
    cache = "cache ?"
    if hit is not None and hit <= 1:
        cache = "cache " + percent(hit * 100) + "%"
        if get(data, "prompt_cache", "warm") is False:
            cache += " (cold)"
    return (f"[{model}/{effort}] {pct}% ctx | "
            f"{estimate} est | {cache}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        print(render(read_input()))
    except (ValueError, OSError) as exc:
        print("Statusline: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
