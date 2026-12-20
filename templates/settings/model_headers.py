"""Local dummy model-gateway header example."""
import json
import os
import sys


def main():
    value = os.environ.get("CCFM_DEMO_HEADER")
    if value != "fixture-only":
        print("Dummy fixture header required", file=sys.stderr)
        return 1
    print(json.dumps({"X-Workspace-Token": value}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
