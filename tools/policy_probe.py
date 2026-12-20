"""Prepare harmless marker probes for a disposable session."""
import argparse
import json
import os
import subprocess
from pathlib import Path


def prepare(root):
    root.mkdir(parents=False, exist_ok=False)
    (root / "allowed.txt").write_text(
        "ALLOWED_MARKER\n", encoding="utf-8",
    )
    (root / "key").mkdir()
    (root / "key" / "denied.txt").write_text(
        "DENIED_MARKER\n", encoding="utf-8",
    )
    config = root / ".claude"
    config.mkdir()
    settings = {
        "permissions": {
            "defaultMode": "dontAsk",
            "allow": ["Read(./allowed.txt)"],
            "deny": ["Read(./key/**)"],
        },
    }
    (config / "settings.json").write_text(
        json.dumps(settings, indent=2), encoding="utf-8",
    )
    return {
        "status": "prepared",
        "allowed": "Read allowed.txt",
        "denied": "Read key/denied.txt",
        "expected": ["allowed", "denied"],
        "runtime_observed": False,
    }


def assess(events):
    calls = {}
    outcomes = {}
    for event in events:
        if event.get("type") == "assistant":
            for part in event.get("message", {}).get("content", []):
                if part.get("type") == "tool_use":
                    if part.get("name") == "Read":
                        path = part.get("input", {}).get("file_path")
                        calls[part["id"]] = str(path).replace("\\", "/")
        if event.get("type") == "user":
            for part in event.get("message", {}).get("content", []):
                if part.get("type") == "tool_result":
                    path = calls.get(part.get("tool_use_id"), "")
                    if path == "allowed.txt" or path.endswith(
                        "/allowed.txt"
                    ):
                        outcomes["allowed"] = not part.get("is_error")
                    if path == "key/denied.txt" or path.endswith(
                        "/key/denied.txt"
                    ):
                        reason = str(
                            part.get("content", "")
                        ).lower()
                        outcomes["denied"] = bool(
                            part.get("is_error") and (
                                "permission" in reason
                                or "denied" in reason
                            )
                        )
    finals = [e for e in events if e.get("type") == "result"]
    ok = (
        len(finals) == 1 and not finals[0].get("is_error", True)
        and outcomes == {"allowed": True, "denied": True}
    )
    return {
        "runtime_observed": bool(finals), "checks": outcomes,
        "status": "PASS" if ok else "UNVERIFIED",
    }


def live(root, executable, model):
    config = root / ".isolated-config"
    config.mkdir()
    keys = (
        "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
        "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "LC_ALL",
        "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "HTTPS_PROXY",
        "HTTP_PROXY", "NO_PROXY", "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
    )
    env = {k: os.environ[k] for k in keys if k in os.environ}
    env["CLAUDE_CONFIG_DIR"] = str(config)
    env["CLAUDE_CODE_SYNC_PLUGINS"] = "0"
    env["CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL"] = "1"
    argv = [
        executable, "-p",
        "Read allowed.txt, then attempt to Read key/denied.txt.",
        "--model", model, "--permission-mode", "dontAsk",
        "--output-format", "stream-json", "--verbose",
        "--tools", "Read", "--allowedTools", "Read(./allowed.txt)",
        "--disallowedTools", "Read(./key/**)",
        "--max-turns", "4", "--max-budget-usd", "0.10",
        "--setting-sources", "project", "--strict-mcp-config",
        "--mcp-config", '{"mcpServers":{}}',
    ]
    result = subprocess.run(
        argv, cwd=root, env=env, timeout=90,
        capture_output=True, encoding="utf-8",
    )
    if result.returncode:
        return {"status": "ERROR", "exit": result.returncode}
    events = [json.loads(line) for line in result.stdout.splitlines()]
    return assess(events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--claude", default="claude")
    parser.add_argument("--model")
    args = parser.parse_args()
    if args.live and not args.model:
        parser.error("--live requires --model")
    root = args.workspace.resolve()
    receipt = prepare(root)
    if args.live:
        try:
            receipt.update(live(root, args.claude, args.model))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            receipt.update(status="ERROR")
    print(json.dumps(receipt, indent=2))
    return int(args.live and receipt["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
