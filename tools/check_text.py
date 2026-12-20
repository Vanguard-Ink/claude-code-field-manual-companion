"""Check current edition text and tracked artifact hygiene."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = set(map(chr, [
    0x2013, 0x2014, 0x2018, 0x2019, 0x201A,
    0x201B, 0x201C, 0x201D, 0x201E, 0x201F,
]))
TEXT = {
    ".py", ".md", ".json", ".yml", ".yaml", ".toml",
    ".txt", ".sh", ".ps1", ".csv", ".ini", ".cfg",
}


def git_paths(*args):
    result = subprocess.run(
        ["git", "-c", "core.safecrlf=false", *args, "-z"], cwd=ROOT, check=True,
        stdout=subprocess.PIPE, timeout=30,
    )
    return set(result.stdout.decode("utf-8").split("\0")) - {""}


def verify():
    tracked = git_paths("ls-files")
    changed = git_paths("diff", "--name-only", "v1.0")
    changed |= git_paths("ls-files", "--others", "--exclude-standard")
    changed |= {"README.md", "ERRATA.md"}
    errors = []
    for name in sorted(tracked):
        path = Path(name)
        if (
            path.suffix.lower() in {".pyc", ".pyo"}
            or any(part in {
                "__pycache__", ".venv", ".pytest_cache", "runs"
            } for part in path.parts)
        ):
            errors.append("Tracked cache: " + name)
    count = 0
    for name in sorted(changed):
        path = ROOT / name
        if not path.is_file():
            continue
        if path.suffix.lower() not in TEXT and path.name not in {
            ".gitignore", ".gitattributes",
        }:
            continue
        count += 1
        for number, line in enumerate(
            path.read_text(encoding="utf-8-sig").splitlines(), 1
        ):
            if FORBIDDEN.intersection(line):
                errors.append(f"{name}:{number}: punctuation")
            if re.search(r"\bFACT-[0-9]{2,}\b", line):
                errors.append(f"{name}:{number}: ledger ID")
    for error in errors:
        print(error)
    if errors:
        raise SystemExit(1)
    print(
        f"PASS {count} changed text files; zero tracked caches"
    )


if __name__ == "__main__":
    verify()
