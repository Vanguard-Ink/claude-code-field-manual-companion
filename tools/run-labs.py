#!/usr/bin/env python3
"""Compatibility entry point for the scoped v2 runner."""
from run_labs import apply_delta, main, parse_stream

if __name__ == "__main__":
    raise SystemExit(main())
