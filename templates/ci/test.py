"""Run pytest from a pinned base configuration."""
import argparse
import sys
from pathlib import Path

from dod_step import freeze, frozen_config, run_tests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        base = freeze(args.root, args.base)
        result = run_tests(
            args.root, frozen_config(args.root, base)
        )
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        return result.returncode
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
