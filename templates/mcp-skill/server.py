"""Read-only Skills over MCP stdio example."""
import hashlib
import json
from pathlib import Path
import sys

VERSION = "2026-07-28"
EXTENSION = "io.modelcontextprotocol/skills"
URI = "skill://marker-review/SKILL.md"
INFO = {"name": "field-manual", "version": "2.0.0"}
DESCRIPTION = "Report the three benign marker review questions."
CAPABILITIES = {"resources": {}, "extensions": {EXTENSION: {}}}


def complete(**fields):
    return {
        "resultType": "complete", "ttlMs": 0,
        "cacheScope": "public", **fields,
    }


def entry(data):
    digest = hashlib.sha256(data).hexdigest()
    return {
        "uri": URI,
        "frontmatter": {
            "name": "marker-review", "description": DESCRIPTION,
        },
        "resources": [{
            "uri": URI, "digest": "sha256:" + digest,
            "size": len(data),
        }],
    }


def dispatch(method, params, data):
    if method == "server/discover":
        return complete(
            supportedVersions=[VERSION],
            capabilities=CAPABILITIES,
            _meta={"io.modelcontextprotocol/serverInfo": INFO},
        )
    if method == "initialize":
        return {
            "protocolVersion": params.get(
                "protocolVersion", "2025-11-25"
            ) if params.get("protocolVersion") in {
                "2024-11-05", "2025-03-26", "2025-06-18",
                "2025-11-25"
            } else "2025-11-25",
            "capabilities": {"resources": {}},
            "serverInfo": INFO,
        }
    if method == "ping":
        return {}
    if method == "resources/list":
        return {"resources": []}
    if method == "tools/list":
        return {"tools": []}
    if method == "skills/list":
        if params.get("cursor") is not None:
            raise ValueError("Unexpected cursor")
        return complete(skills=[entry(data)])
    if method in {"skills/get", "resources/read"}:
        if params.get("uri") != URI:
            raise ValueError("Unknown resource")
        if method == "skills/get":
            return complete(skill=entry(data))
        return complete(contents=[{
            "uri": URI, "mimeType": "text/markdown",
            "text": data.decode("utf-8"),
        }])
    raise KeyError("Unknown method")


def reply(request, data):
    if not isinstance(request, dict):
        raise ValueError("Expected object")
    method = request.get("method")
    if request.get("jsonrpc") != "2.0":
        raise ValueError("Expected JSON-RPC 2.0")
    if not isinstance(method, str):
        raise ValueError("Missing method")
    if "id" not in request:
        return None
    params = request.get("params", {})
    base = {"jsonrpc": "2.0", "id": request["id"]}
    try:
        if not isinstance(params, dict):
            raise ValueError("Expected params object")
        result = dispatch(method, params, data)
        return dict(base, result=result)
    except KeyError:
        return dict(base, error={
            "code": -32601, "message": "Method not found",
        })
    except ValueError:
        return dict(base, error={
            "code": -32602, "message": "Invalid params",
        })


def main():
    data = Path(__file__).with_name("SKILL.md").read_bytes()
    for line in sys.stdin.buffer:
        try:
            if len(line) > 65536:
                raise ValueError("Request too large")
            request = json.loads(line)
            response = reply(request, data)
        except (ValueError, UnicodeError):
            response = {
                "jsonrpc": "2.0", "id": None,
                "error": {
                    "code": -32600,
                    "message": "Invalid request",
                },
            }
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
