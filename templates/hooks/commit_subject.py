"""Enforce package-prefixed git commit subjects."""

import re
import shlex
import sys

from hook_common import deny, event

PREFIX = re.compile(r"^(billing|reports|shared|web): \S")
COMMIT = re.compile(r"\bgit(?:\.exe)?\s+commit\b")
HEREDOC = re.compile(
    r'''^git commit -m "\$\(cat <<'?(\w+)'?\r?\n'''
    r"(.*?)\r?\n\1\r?\n\)\u0022\s*$", re.S,
)


def subject(command):
    """Recognize simple invocations and the common heredoc."""
    if not COMMIT.search(command):
        return None
    match = HEREDOC.fullmatch(command.strip())
    if match:
        return match[2].splitlines()[0] if match[2] else ""
    if any(mark in command for mark in ("$", "`", "\n")):
        raise ValueError("ambiguous commit command")
    lexer = shlex.shlex(
        command, posix=True, punctuation_chars=";&|<>",
    )
    lexer.whitespace_split = True
    args = list(lexer)
    if args[:2] not in (["git", "commit"],
                        ["git.exe", "commit"]):
        raise ValueError("ambiguous commit invocation")
    if any(re.fullmatch(r"[;&|<>]+", arg) for arg in args):
        raise ValueError("ambiguous commit command")
    for i, arg in enumerate(args[2:], start=2):
        if arg in {"-m", "--message"}:
            if i + 1 >= len(args):
                return ""
            lines = args[i + 1].splitlines()
            return lines[0] if lines else ""
        if arg.startswith("--message="):
            return arg.partition("=")[2]
        if arg.startswith("-m") and len(arg) > 2:
            return arg[2:]
    raise ValueError("commit subject unavailable for review")


def main():
    try:
        data = event()
        if data.get("hook_event_name") != "PreToolUse":
            raise ValueError("unexpected event")
        if data.get("tool_name") not in {"Bash", "PowerShell"}:
            return 0
        text = subject(data["tool_input"]["command"])
        if text is not None and not PREFIX.match(text):
            raise ValueError("subject must start with package")
    except (KeyError, ValueError, TypeError, OSError) as exc:
        return deny("Commit review: " + str(exc)
                    + ". Example: billing: retry timeouts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
