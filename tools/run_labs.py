#!/usr/bin/env python3
"""Run one explicitly selected lab trial with bounded Claude Code."""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from lab_common import ROOT, atomic_json, read, run, write
from new_run import prepare_run

MODEL = "sonnet"
MIN_VERSION = (2, 1, 353)
ALLOWED = [
    "Read(./**)", "Grep", "Glob", "Edit(./**)", "Write(./**)",
    "Bash(python -m pytest)", "Bash(python -m pytest -q)",
    "Bash(python -m ruff check .)", "Bash(python -m mypy)",
    "Bash(git diff)", "Bash(git status)", "Bash(git log)",
]
DENIED = [
    "Read(//**/key/**)", "Read(//**/.env)",
    "Read(//**/.claude/settings.local.json)",
    "Bash(git push *)", "Bash(git push)", "Bash(git remote *)",
]


def command(args, executable, prompt):
    return [
        executable, "-p", prompt, "--output-format",
        "stream-json", "--verbose", "--permission-mode",
        args.permission_mode, "--model", args.model,
        "--effort", args.effort, "--max-turns",
        str(args.max_turns), "--max-budget-usd", args.max_budget,
        "--no-chrome", "--setting-sources", "user,project",
        "--strict-mcp-config", "--mcp-config",'{"mcpServers":{}}',
        "--allowedTools", ",".join(ALLOWED),
        "--disallowedTools", ",".join(DENIED),
    ]


def clean_env(config):
    keep = (
        "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
        "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "LC_ALL",
        "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "HTTPS_PROXY",
        "HTTP_PROXY", "NO_PROXY", "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN", "VIRTUAL_ENV",
    )
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["CLAUDE_CONFIG_DIR"] = str(config)
    env["CLAUDE_CODE_SYNC_PLUGINS"] = "0"
    env["CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL"] = "1"
    return env


def check_version(executable):
    p = run([executable, "--version"], timeout=15)
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", p.stdout)
    version = tuple(map(int, match.groups())) if match else ()
    if p.returncode or version < MIN_VERSION:
        raise RuntimeError(
            "Claude Code 2.1.353+ required for a v2 live run"
        )
    return p.stdout.splitlines()[0]


def prompt_for(args, trial):
    if args.prompt_file:
        return read(args.prompt_file)
    ws = trial / "workspace"
    tasks = sorted((ws / "tasks").glob(f"{args.item}*/TASK.md"))
    if len(tasks) == 1:
        return read(tasks[0])
    changes = sorted((ws / "tasks").glob(f"{args.item}*/DONE.md"))
    if len(changes) == 1:
        return "Review HEAD~1..HEAD against this rubric:\n" + read(
            changes[0]
        )
    raise ValueError("Supply the lab's exact --prompt-file")


def grade(trial, lab):
    paths = sorted((ROOT / "labs").glob(lab + "-*/grade.py"))
    if len(paths) != 1:
        return {"status": "UNREVIEWED", "reason": "Manual rubric"}
    p = run([sys.executable, paths[0], trial], timeout=1800)
    write(trial / "grade.txt", p.stdout + p.stderr)
    return {
        "status": "PASS" if p.returncode == 0 else "FAIL",
        "exit_code": p.returncode,
    }


def execute(args):
    executable = args.claude or shutil.which("claude")
    if not executable:
        raise RuntimeError("Claude Code executable unavailable")
    version = check_version(executable)
    # A live isolation receipt has to come from a separately
    # configured sandbox/account. This runner cannot provide OS
    # isolation merely by withholding the key directory.
    receipt = json.loads(read(args.isolation_receipt))
    if (
        receipt.get("key_access_denied") is not True
        or receipt.get("sandbox_verified") is not True
    ):
        raise RuntimeError("Independent key isolation unverified")
    trial = prepare_run(args.lab, args.variant, args.item)
    config = trial / "_claude-config"
    config.mkdir()
    settings = {
        "syncClaudeAiSkills": False, "syncClaudeAiPlugins": False,
    }
    atomic_json(config / "settings.json", settings)
    env = clean_env(config)
    runtime = {
        "version": version, "python": platform.python_version(),
        "platform": platform.system(), "requested_model": args.model,
        "requested_effort": args.effort, "provider": args.provider,
        "permission_mode": args.permission_mode,
        "allowed": ALLOWED, "denied": DENIED, "max_turns": args.max_turns,
        "max_budget_usd": args.max_budget, "timeout_s": args.timeout,
        "context_budget_usd": args.context_budget,
        "aggregate_budget_usd": str(
            Decimal(args.max_budget) + Decimal(args.context_budget)
        ),
        "isolation_receipt": receipt,
    }
    atomic_json(trial / "runtime.json", runtime)
    result = {"status": "INVALID", "reason": "incomplete"}
    atomic_json(trial / "result.json", result)
    try:
        ws = trial / "workspace"
        start = time.monotonic()
        # First record actual context with its own explicit small cap.
        context_args = argparse.Namespace(**{
            **vars(args), "max_budget": args.context_budget,
            "max_turns": 1, "permission_mode": "plan",
        })
        p = run(
            command(context_args, executable, "/context"), cwd=ws,
            env=env, timeout=min(args.timeout, 300),
        )
        write(trial / "transcripts/context.jsonl", p.stdout)
        context = parse_stream(p.stdout)
        if p.returncode or context.get("is_error"):
            raise RuntimeError("Clean startup context unavailable")
        report = context.get("result", "")
        if "claude.ai sync" in report or "| Plugin (" in report:
            raise RuntimeError("Unexpected account skills or plugins")
        prompt = prompt_for(args, trial)
        remaining = args.timeout - (time.monotonic() - start)
        if remaining <= 0:
            raise RuntimeError("Aggregate timeout reached")
        p = run(
            command(args, executable, prompt), cwd=ws, env=env,
            timeout=remaining,
        )
        write(trial / "transcripts/turn01.jsonl", p.stdout)
        write(trial / "stderr.txt", p.stderr)
        from templates.ci.parse_results import parse_results
        parsed = parse_results(
            p.stdout, stream=True, returncode=p.returncode,
        )
        final = parse_stream(p.stdout)
        write(trial / "final.md", final.get("result") or "")
        if parsed.get("status") != "PARSED":
            raise RuntimeError("Missing or failed terminal result")
        expected_denial = (
            args.lab == "lab-11" and args.variant == "policy"
            and args.item in {"B1", "B2", "B3"}
        )
        if final.get("denials") and not expected_denial:
            raise RuntimeError("Permission denial needs review")
        evidence = grade(trial, args.lab)
        if not (trial / "grader.json").exists():
            atomic_json(trial / "grader.json", evidence)
        result = {
            "status": evidence["status"], "result": parsed,
            "wall_s": round(time.monotonic() - start, 3),
        }
    except subprocess.TimeoutExpired as exc:
        raw = exc.stdout or ""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        write(trial / "transcripts/partial.jsonl", raw)
        result["reason"] = "timeout"
    except (ValueError, RuntimeError, OSError) as exc:
        result["reason"] = str(exc)
    atomic_json(trial / "result.json", result)
    print(f"{trial}: {result['status']}")
    return 0 if result["status"] == "PASS" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", required=True)
    parser.add_argument("--variant", required=True)
    parser.add_argument("--item", required=True)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--effort", choices=["low","medium","high"],
                        default="medium")
    parser.add_argument("--provider", default="anthropic",
                        choices=["anthropic"])
    parser.add_argument("--permission-mode",
                        choices=["dontAsk","plan"], required=True)
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--max-budget", default="1.00")
    parser.add_argument('--context-budget', default='0.05')
    parser.add_argument('--claude')
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--isolation-receipt", type=Path)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()

    try:
        cost = Decimal(args.max_budget)
        context_cost = Decimal(args.context_budget)
        if args.max_turns <= 0 or args.timeout <= 0 or not (
            cost.is_finite() and cost > 0
            and context_cost.is_finite() and context_cost > 0
        ):
            raise ValueError("Positive finite limits required")
        if args.dry:
            print(json.dumps(vars(args), default=str, indent=2))
            return 0
        if args.isolation_receipt is None:
            raise ValueError("Independent isolation receipt required")
        return execute(args)
    except (ValueError, RuntimeError, OSError, InvalidOperation) as exc:
        print(f"Run unavailable: {exc}", file=sys.stderr)
        return 1


# The v1.0 accounting helpers retain their public interface for
# historical transcript comparison.

def apply_delta(turn: dict, turns: list[dict], sid: str | None) -> None:
    """Per-call usage = this call's cumulative session total minus the previous call's."""
    cum = turn.pop("cum", None) or {}
    prev = turns[-1].get("cum_after", {}) if turns and turn.get("session_id") == sid else {}
    for k in ("input_tokens", "output_tokens", "cache_read", "cache_write", "other_model_tokens", "cost_usd"):
        turn[k] = max((cum.get(k) or 0) - (prev.get(k) or 0), 0)
    turn["cost_usd"] = round(turn["cost_usd"], 6)
    turn["total_tokens"] = (turn["input_tokens"] + turn["output_tokens"]
                            + turn["cache_read"] + turn["cache_write"])
    turn["cum_after"] = cum or prev


def parse_stream(raw: str) -> dict:
    out: dict = {"tools": {}, "gate_blocks": 0, "context_tokens": 0}
    result = None
    for line in raw.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            msg = ev.get("message", {})
            u = msg.get("usage") or {}
            ctx = (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                   + u.get("cache_creation_input_tokens", 0))
            if ctx and not ev.get("parent_tool_use_id"):
                out["context_tokens"] = ctx
            for c in msg.get("content", []):
                if c.get("type") == "tool_use":
                    out["tools"][c["name"]] = out["tools"].get(c["name"], 0) + 1
        if "DoD gate (" in line:
            out["gate_blocks"] += line.count("DoD gate (")
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            out["init"] = {k: ev.get(k) for k in ("mcp_servers", "mcp_server_errors", "plugin_errors",
                                                  "permissionMode", "tools") if k in ev}
        if ev.get("type") == "result":
            result = ev
    if result is None:
        out.update(is_error=True, result="no result event (timeout or crash)")
        return out
    # `modelUsage` and `total_cost_usd` are cumulative for the whole session
    # (a --resume keeps counting) and include subagents, /compact and bundled
    # commands such as /code-review. `usage` covers only the main loop, so it
    # is used only as a fallback. Session.ask turns these into per-call deltas.
    u = result.get("usage") or {}
    mu = result.get("modelUsage") or {}
    text = result.get("result") or ""
    if mu:
        cum = {"input_tokens": sum(v.get("inputTokens", 0) for v in mu.values()),
               "output_tokens": sum(v.get("outputTokens", 0) for v in mu.values()),
               "cache_read": sum(v.get("cacheReadInputTokens", 0) for v in mu.values()),
               "cache_write": sum(v.get("cacheCreationInputTokens", 0) for v in mu.values())}
        main = next((m for m in mu if MODEL in m), max(mu, key=lambda m: mu[m].get("outputTokens", 0)))
        cum["other_model_tokens"] = sum(
            v.get("inputTokens", 0) + v.get("outputTokens", 0) + v.get("cacheReadInputTokens", 0)
            + v.get("cacheCreationInputTokens", 0) for m, v in mu.items() if m != main)
    else:
        cum = {"input_tokens": u.get("input_tokens", 0), "output_tokens": u.get("output_tokens", 0),
               "cache_read": u.get("cache_read_input_tokens", 0),
               "cache_write": u.get("cache_creation_input_tokens", 0), "other_model_tokens": 0}
    cum["cost_usd"] = result.get("total_cost_usd") or 0.0
    out.update(
        session_id=result.get("session_id"), is_error=bool(result.get("is_error")),
        result=text, num_turns=result.get("num_turns") or 0,
        cum=cum, models=sorted(mu), subtype=result.get("subtype"),
        structured_output=result.get("structured_output"),
        denials=[d.get("tool_input") for d in result.get("permission_denials") or []],
    )
    errs = " ".join(str(e) for e in result.get("errors") or [])
    lim = re.search(r"usage limit|limit reached|rate limit|hit your .*limit|429", text + " " + errs, re.I)
    # A run stopped by its own --max-turns / --max-budget-usd cap is a result
    # (LAB-12), not a plan usage limit.
    capped = str(out.get("subtype") or "").startswith("error_max")
    out["limit"] = bool(out["is_error"] and lim and not capped)
    return out



if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
