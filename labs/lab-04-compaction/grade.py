#!/usr/bin/env python3
"""Run the independent, portable lab-04-compaction grader."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from lab_grades import grade


if __name__ == "__main__":
    raise SystemExit(grade(sys.argv[1], HERE, *sys.argv[2:]))

