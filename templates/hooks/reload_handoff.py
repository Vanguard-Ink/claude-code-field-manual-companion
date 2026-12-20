"""Reload a bounded handoff on a compact SessionStart."""

import sys

from hook_common import contained, context, event, project

REQUIRED = ("## Decisions", "## Open work", "## Proof of done")


def main():
    try:
        data = event()
        root = project(data)
        if data.get("hook_event_name") != "SessionStart":
            raise ValueError("unexpected event")
        if data.get("source") != "compact":
            raise ValueError("expected compact source")
        path = contained(root, "notes/handoff.md")
        with path.open("rb") as handle:
            payload = handle.read(32769)
        if len(payload) > 32768:
            raise ValueError("handoff exceeds 32 KiB")
        handoff = payload.decode("utf-8").replace("\r\n", "\n")
        if not all(item in handoff for item in REQUIRED):
            raise ValueError("handoff missing required sections")
        context("SessionStart", handoff)
    except (OSError, KeyError, ValueError) as exc:
        context("SessionStart",
                "Handoff reload failed. Recover manually: "
                + str(exc)[:500])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
