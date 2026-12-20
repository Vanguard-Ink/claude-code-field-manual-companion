"""Validate templates against local documented contracts."""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"


def unique_object(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("Duplicate JSON key: " + key)
        output[key] = value
    return output


def load(path):
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
    )


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_settings(data):
    from jsonschema import validate
    schema = load(ROOT / "tools/schemas/settings-subset.json")
    validate(data, schema)
    for groups in data.get("hooks", {}).values():
        for group in groups:
            for hook in group["hooks"]:
                args = hook.get("args", [])
                for path in args:
                    if path.endswith(".py"):
                        name = Path(path).name
                        require(
                            (TEMPLATES / "hooks" / name).is_file(),
                            "Missing hook: " + name,
                        )
    helper = data.get("customHeadersHelper")
    if helper:
        name = Path(helper.split()[-1]).name
        require(
            (TEMPLATES / "settings" / name).is_file(),
            "Missing model header helper",
        )
    line = data.get("statusLine", {}).get("command", "")
    if line.endswith(".py"):
        name = Path(line.split()[-1]).name
        require(
            (TEMPLATES / "statusline" / name).is_file(),
            "Missing statusline",
        )


def validate_map(data):
    require(
        [row["chapter"] for row in data] == list(range(1, 16)),
        "Incomplete chapter map",
    )
    for row in data:
        for item in row["labs"] + row["files"]:
            path = (ROOT / item).resolve()
            require(
                path.is_relative_to(ROOT) and path.exists(),
                "Missing chapter path: " + item,
            )


def validate_mcp(data):
    servers = data["mcpServers"]
    require(bool(servers), "Empty MCP config")
    for server in servers.values():
        require(server["type"] == "stdio", "Expected stdio")
        require(server["command"] == "python", "Expected Python")
        for arg in server["args"]:
            path = arg.replace("${CLAUDE_PROJECT_DIR:-.}/", "")
            require((ROOT / path).is_file(), "Missing MCP server")


def validate_plugin(data):
    require(data["version"] == "2.0.0", "Wrong plugin version")
    require(
        re.fullmatch("[a-z][a-z0-9-]*", data["name"]),
        "Invalid plugin name",
    )
    plugin = TEMPLATES / "plugin"
    require(
        (plugin / "skills/release/SKILL.md").is_file(),
        "Missing plugin skill",
    )
    require(
        (plugin / "agents/dod-reviewer.md").is_file(),
        "Missing plugin reviewer",
    )


def verify():
    paths = sorted(TEMPLATES.rglob("*.json"))
    for path in paths:
        data = load(path)
        if path.parent.name == "settings":
            validate_settings(data)
        elif path.name == "chapter-map.json":
            validate_map(data)
        elif path.name == "mcp.json":
            validate_mcp(data)
        elif path.name == "plugin.json":
            validate_plugin(data)
        print("PASS", path.relative_to(ROOT).as_posix())
    print(f"{len(paths)} template JSON files OK")
    return len(paths)


if __name__ == "__main__":
    verify()
