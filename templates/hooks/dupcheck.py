"""Check changed Python for likely canonical duplicates."""

import argparse
import ast
import difflib
import re
import subprocess
import sys
from pathlib import Path

from dod_gate import changed
from hook_common import contained, git, verify_root

SKIP = {"tests", "test", "vendor", "generated", ".claude"}


def candidate(name):
    path = Path(name)
    return path.suffix == ".py" and not (
        set(path.parts) & SKIP
    )


def functions(src):
    tree = ast.parse(src)
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = ast.Module(body=node.body, type_ignores=[])
            dump = ast.dump(body, annotate_fields=False)
            dump = re.sub(r"Name\('[^']*'", "Name('v'", dump)
            dump = re.sub(r"arg\('[^']*'", "arg('a'", dump)
            out[node.name] = dump
    return out


def added_lines(root, base, name, old_names):
    if name not in old_names:
        return contained(root, name).read_text(
            encoding="utf-8").splitlines()
    diff = git(root, "diff", "-U0", base, "--", name)
    return [line[1:] for line in diff.splitlines()
            if line.startswith("+")
            and not line.startswith("+++")]


def findings(root, base, canonical):
    verify_root(root)
    rules = []
    text = canonical.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            raw, helper, home = line.split("\t")
            rules.append((re.compile(raw), helper, home))
    names = git(root, "ls-tree", "-r", "--name-only",
                "-z", base).strip("\0").split("\0")
    old = {}
    for name in names:
        if candidate(name) and name.startswith("packages/"):
            old[name] = functions(
                git(root, "show", f"{base}:{name}", "--"))
    issues = set()
    for name in sorted(changed(root, base)):
        path = contained(root, name)
        if not candidate(name) or not path.is_file():
            continue
        for line in added_lines(root, base, name, names):
            for pattern, helper, home in rules:
                if (name != home and pattern.search(line)
                        and not line.lstrip().startswith("#")):
                    issues.add((name, helper, "canonical"))
        current = functions(path.read_text(encoding="utf-8"))
        for function, shape in current.items():
            if function in old.get(name, {}) or len(shape) < 200:
                continue
            for prior, definitions in old.items():
                if prior == name:
                    continue
                for reference, body in definitions.items():
                    ratio = difflib.SequenceMatcher(
                        None, shape, body).ratio()
                    if ratio >= 0.8:
                        helper = f"{prior}:{reference}"
                        issues.add((name, helper, "AST shape"))
    return sorted(issues)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--canonical",
                        default=".claude/canonical.txt")
    args = parser.parse_args()
    try:
        result = findings(Path.cwd().resolve(), args.base,
                          Path(args.canonical))
    except (OSError, ValueError, SyntaxError,
            subprocess.SubprocessError) as exc:
        print("dupcheck ERROR: " + str(exc), file=sys.stderr)
        return 2
    for name, helper, kind in result:
        print(f"{kind}: {name} -> reuse {helper}")
    return int(bool(result))


if __name__ == "__main__":
    sys.exit(main())
