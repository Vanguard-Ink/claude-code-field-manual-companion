"""Report syntax feedback for the actual edited file."""

import ast
import sys

from hook_common import contained, context, event, project


def main():
    try:
        data = event()
        root = project(data)
        if data.get("hook_event_name") != "PostToolUse":
            raise ValueError("unexpected event")
        if data.get("tool_name") not in {"Write", "Edit"}:
            raise ValueError("unsupported edit tool")
        filename = data["tool_input"]["file_path"]
        path = contained(root, filename, absolute=True)
        if not path.is_file():
            raise ValueError("edited file is missing")
        if path.suffix == ".py":
            ast.parse(path.read_bytes(), filename=str(path))
    except (OSError, KeyError, ValueError, TypeError,
            SyntaxError) as exc:
        context("PostToolUse", "Edit check failed: "
                + str(exc)[:500])
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
