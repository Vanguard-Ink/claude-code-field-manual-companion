"""Use a frozen base config and fence before independent tests."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True, check=True, timeout=30,
        encoding="utf-8",
    ).stdout


def freeze(root, base):
    return git(
        root, "rev-parse", "--verify", f"{base}^{{commit}}"
    ).strip()


def changed_paths(root, base):
    diff = git(root, "diff", "--name-only", "-z",
               "--no-renames", base, "--")
    new = git(root, "ls-files", "-z", "--others",
              "--exclude-standard")
    ignored = git(root, "ls-files", "-z", "--others",
                  "--ignored", "--exclude-standard")
    paths = set(filter(None, (diff + new).split("\0")))
    paths.update(
        name for name in ignored.split("\0")
        if Path(name).name in TEST_CONFIG
    )
    return paths


def frozen_config(root, base):
    raw = git(root, "show", f"{base}:.claude/dod.json")
    config = json.loads(raw)
    allow = config["allowed_paths"]
    tracked = set(git(
        root, "ls-tree", "-rz", "--name-only", base
    ).split("\0"))
    if not isinstance(allow, list) or not all(
        isinstance(path, str) and Path(path).as_posix() == path
        and path in tracked and not Path(path).is_absolute()
        and ".." not in
        Path(path).parts for path in allow
    ):
        raise ValueError("invalid allowed_paths")
    return config


TEST_CONFIG = {
    "pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini",
    "pyproject.toml", "tox.ini", "setup.cfg", "conftest.py",
    "Makefile", "pytest.py", ".gitignore",
}


def fence(root, base, allow):
    paths = changed_paths(root, base)
    return sorted(
        name for name in paths
        if name not in allow or Path(name).name in TEST_CONFIG
        or name.startswith((".github/", ".claude/"))
        or (root / name).is_symlink()
        or not (root / name).resolve().is_relative_to(
            root.resolve()
        )
    )


def run_tests(root, config, timeout=120):
    # Fixed argv. The base may select a pytest path only.
    target = config.get("test_path", "tests")
    if not isinstance(target, str) or target.startswith("-"):
        raise ValueError("invalid test_path")
    root = root.resolve()
    path = (root / target).resolve()
    if not path.is_relative_to(root) or not path.exists():
        raise ValueError("test_path outside root or missing")
    # Keep process plumbing, remove inherited API credentials.
    keep = {
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "TEMP",
        "TMP", "TMPDIR", "LANG", "LC_ALL", "HOME",
        "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    }
    env = {
        key: value for key, value in os.environ.items()
        if key.upper() in keep
    }
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q",
         "-p", "no:cacheprovider", str(path)],
        cwd=root, env=env, stdin=subprocess.DEVNULL,
        capture_output=True, encoding="utf-8", timeout=timeout,
    )


def grade(root, base):
    receipt = {"status": "ERROR", "base": base}
    try:
        base = freeze(root, base)
        config = frozen_config(root, base)
        target = Path(config.get("test_path", "tests"))
        allowed = [
            name for name in config["allowed_paths"]
            if not Path(name).is_relative_to(target)
        ]
        bad = fence(root, base, allowed)
        if bad:
            receipt.update(status="BLOCKED", paths=bad)
            return receipt
        before = git(root, "diff", "--binary", base, "--")
        result = run_tests(root, config)
        after = git(root, "diff", "--binary", base, "--")
        bad = fence(root, base, allowed)
        receipt.update(
            base=base, returncode=result.returncode, paths=bad,
            tree_digest=hashlib.sha256(
                (base + "\n" + after).encode("utf-8")
            ).hexdigest(),
            output=(result.stdout + result.stderr)[-2000:],
        )
        if result.returncode or bad or before != after:
            receipt["status"] = "BLOCKED"
        else:
            receipt["status"] = "PASSED"
    except (OSError, subprocess.SubprocessError,
            ValueError, KeyError) as exc:
        receipt["reason"] = str(exc)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=os.getenv("BASE"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if not args.base:
        parser.error("base commit required")
    receipt = grade(args.root, args.base)
    print(json.dumps(receipt))
    return 0 if receipt["status"] == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
