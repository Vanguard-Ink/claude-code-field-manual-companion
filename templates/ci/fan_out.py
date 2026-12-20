"""Bounded fan-out with one frozen worktree per task."""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

from dod_step import (
    fence, freeze, frozen_config, git, run_tests,
)
from parse_results import parse_results


def validate_tasks(root, base, text):
    files = [line for line in text.splitlines() if line]
    tracked = set(git(
        root, "ls-tree", "-rz", "--name-only", base
    ).split("\0"))
    if not files or len(files) != len(set(files)):
        raise ValueError("empty or duplicate tasks")
    if any(path not in tracked for path in files):
        raise ValueError("tasks must name frozen tracked files")
    config = frozen_config(root, base)
    if any(path not in config["allowed_paths"]
           for path in files):
        raise ValueError("task outside frozen allowlist")
    if any(set(path) & set("*?[!]") for path in files):
        raise ValueError("unsupported path pattern")
    return files


def invoke(wt, file, args, config_dir):
    config_dir.mkdir()
    prompt = f"Migrate {file}. Change only that file."
    argv = [
        args.claude, "-p", prompt, "--model", args.model,
        "--effort", args.effort,
        "--permission-mode", "dontAsk",
        "--tools", "Read,Edit",
        "--allowedTools", f"Read(./**),Edit(./{file})",
        "--max-turns", str(args.max_turns),
        "--max-budget-usd", str(args.budget),
        "--output-format", "json",

        "--strict-mcp-config", "--mcp-config",
        '{"mcpServers":{}}',
        "--bare",
    ]
    return subprocess.run(
        argv, cwd=wt, stdin=subprocess.DEVNULL,
        capture_output=True, encoding="utf-8",
        timeout=args.timeout,
        env={**os.environ, "CLAUDE_CONFIG_DIR": str(config_dir)},
    )


def run_item(root, base, output, file, index, args):
    ident = f"{index:04d}"
    wt = output / f"wt-{ident}"
    row = {"id": ident, "file": file, "rc": None,
           "subtype": "setup-error", "fence": "-", "tests": "-",
           "ok": "no"}
    try:
        git(root, "worktree", "add", "--detach", str(wt), base)
        try:
            config_dir = output / (ident + "-cfg")
            result = invoke(wt, file, args, config_dir)
            raw = result.stdout
            row["rc"] = result.returncode
        except (OSError, subprocess.TimeoutExpired):
            raw = ""
        (output / f"{ident}.json").write_text(
            raw, encoding="utf-8"
        )
        parsed = parse_results(raw, returncode=row["rc"])
        final = parsed["final"] or {}
        row["subtype"] = final.get("subtype", "none")
        row["result_sha256"] = parsed["sha256"]
        try:
            # Staging reveals an index lock and all new paths.
            git(wt, "add", "-A")
            diff = git(wt, "diff", "--cached", "--binary", base)
            (output / f"{ident}.diff").write_text(
                diff, encoding="utf-8"
            )
            row["tree_digest"] = hashlib.sha256(
                (base + "\n" + diff).encode("utf-8")
            ).hexdigest()
            row["fence"] = (
                "changed" if fence(wt, base, [file]) else "ok"
            )
        except subprocess.SubprocessError:
            row["fence"] = "git-error"
        if row["fence"] == "ok":
            config = frozen_config(root, base)
            tests = run_tests(wt, config, args.timeout)
            (output / f"{ident}.test.log").write_text(
                tests.stdout + tests.stderr, encoding="utf-8"
            )
            row["tests"] = (
                "pass" if not tests.returncode else "fail"
            )
        if (parsed["status"] == "PARSED"
                and row["fence"] == "ok"
                and row["tests"] == "pass"
                and not final.get("permission_denials")
                and not fence(wt, base, [file])
                and diff == git(
                    wt, "diff", "--binary", base, "--"
                )):
            row["ok"] = "yes"
            git(root, "worktree", "remove", "--force", str(wt))
    except (OSError, ValueError, KeyError,
            subprocess.SubprocessError) as exc:
        row["ok"] = "no"
        row["reason"] = str(exc)
    return row


def run(root, args):
    base = freeze(root, args.base)
    tasks_text = args.tasks.read_text(encoding="utf-8")
    tasks = validate_tasks(root, base, tasks_text)
    if args.budget * len(tasks) > args.total_budget:
        raise ValueError("aggregate budget exceeded")
    output = root / "runs" / uuid.uuid4().hex
    output.mkdir(parents=True)
    (output / "manifest.txt").write_text(
        tasks_text, encoding="utf-8"
    )
    (output / "start.txt").write_text(base, encoding="utf-8")
    (output / "task-manifest.json").write_text(json.dumps({
        "base": base, "tasks": [
            {"id": f"{index:04d}", "file": file}
            for index, file in enumerate(tasks, 1)
        ],
    }, indent=2), encoding="utf-8")
    rows = []
    for index, file in enumerate(tasks, 1):
        row = run_item(root, base, output, file, index, args)
        rows.append(row)
        (output / "results.json").write_text(
            json.dumps(rows, indent=2), encoding="utf-8"
        )
    fields = ["id", "file", "rc", "subtype", "fence",
              "tests", "ok"]
    with (output / "results.tsv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(
            stream, fields, delimiter="\t", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)
    return output, rows


def positive_decimal(value):
    number = Decimal(value)
    if not number.is_finite() or number <= 0:
        raise argparse.ArgumentTypeError("positive budget")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="HEAD")
    parser.add_argument(
        "--tasks", type=Path, default=Path("tasks.txt")
    )
    parser.add_argument("--model", required=True)
    parser.add_argument(
        "--effort", choices=["low", "medium", "high"],
        required=True,
    )
    parser.add_argument(
        "--budget", type=positive_decimal, required=True
    )
    parser.add_argument("--total-budget", type=positive_decimal,
                        required=True)
    parser.add_argument("--max-turns", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--claude", default="claude")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if not args.live or min(args.max_turns, args.timeout) <= 0:
        parser.error("live opt-in and positive caps required")
    try:
        output, rows = run(Path.cwd(), args)
        print(output)
        return 0 if all(row["ok"] == "yes" for row in rows) else 1
    except (OSError, ValueError, KeyError,
            subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
