"""Legacy direct test entry point (safe to import)."""
import sys
from pathlib import Path


def main():
    import pytest

    path = Path(__file__).resolve().parent
    return pytest.main([str(path / "tests/test_accounting.py"), "-q"])


if __name__ == "__main__":
    sys.exit(main())
