#!/usr/bin/env python3
"""Write a new sanitized evidence package; originals stay local."""
import argparse
import csv
import io
import getpass
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from lab_common import ignored, runs_root

OMIT = {
    "_claude-config", "_cache", "workspace", "grade-ws",
    "key", "final.md", "stderr.txt", "context.md", "grade.txt",
}
PRIVATE = {
    "prompt", "prompt_text", "input", "tool_input",
    "user.account_uuid", "user.account_id", "organization.id",
    "email", "authorization", "api_key", "token",
    "content", "command", "cwd", "session_id",
    "earlier_results", "raw", "text", "body", "stdout", "stderr",
    "prompt_preview", "messages", "user.email", "user.id",
    "organization_id", "organization_uuid", "organization.name",
    "host.name", "host.id", "user.name", "user.account_id",
    "isolation_receipt", "source_path",
}
SECRET = re.compile(
    r"(?i)\b(?:sk-ant-[\w-]+|bearer\s+[\w.\-]+|"
    r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})\b"
)
HOME = re.compile(r"(?i)(?:/home/|[A-Za-z]:[\\/]Users[\\/])"
                  r"[^\\/\s\"']+")


def scrub_text(value, markers):
    value = SECRET.sub("[redacted]", value)
    value = HOME.sub("[home]", value)
    for marker in markers:
        value = re.sub(
            re.escape(marker), "[redacted]", value,
            flags=re.IGNORECASE,
        )
    return value


def scrub(value, markers):
    if isinstance(value, dict):
        if str(value.get("key", "")).lower() in PRIVATE:
            return {"key": "[redacted]", "value": "[redacted]"}
        return {
            scrub_text(k, markers): scrub(v, markers)
            for k, v in value.items()
            if k.lower() not in PRIVATE
            and not (k.lower() == "result" and isinstance(v, str))
        }
    if isinstance(value, list):
        return [scrub(v, markers) for v in value]
    if isinstance(value, str):
        return scrub_text(value, markers)
    return value


def clean_file(file, markers):
    raw = file.read_text(encoding="utf-8")
    if file.suffix == ".json":
        obj = scrub(json.loads(raw), markers)
        return json.dumps(obj, ensure_ascii=True, indent=2)
    if file.suffix == ".jsonl":
        return "\n".join(
            json.dumps(scrub(json.loads(line), markers),
                       ensure_ascii=True)
            for line in raw.splitlines() if line.strip()
        )
    # CSV and plain metadata retain aggregate labels only.
    if file.suffix == ".csv":
        rows = csv.DictReader(io.StringIO(raw))
        if not rows.fieldnames:
            return ""
        fields = [key for key in rows.fieldnames
                  if key.lower() not in PRIVATE and key != "result"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: scrub_text(row[key] or "", markers)
                for key in fields
            })
        return output.getvalue()
    if file.parent.name == "meta":
        return scrub_text(raw, markers)
    raise ValueError("Unsupported evidence file: " + file.name)


def pack(source, destination, markers):
    source = source.resolve()
    destination = destination.resolve()
    if not source.is_dir() or source in destination.parents:
        raise ValueError("Use a destination outside the source")
    if destination.exists():
        raise FileExistsError(destination)
    markers = [m for m in markers if m]
    manifest = {"files": {}, "omitted": []}
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=destination.parent)
    os.close(fd)
    scratch = Path(name)
    try:
        with zipfile.ZipFile(scratch, "w",
                             zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(source.rglob("*")):
                if path.is_dir():
                    continue
                rel = path.relative_to(source)
                safe_rel = scrub_text(rel.as_posix(), markers)
                if any(p in OMIT or ignored(p) for p in rel.parts):
                    continue
                if path.is_symlink() or not path.resolve().is_relative_to(source):
                    raise ValueError("Symlink or path escape")
                if path.suffix not in {".json", ".jsonl", ".csv"} and path.parent.name != "meta":
                    manifest["omitted"].append(safe_rel)
                    continue
                if path.parent.name == "meta" and path.name not in {
                    "base_sha", "lab", "variant", "item",
                    "created_utc", "grade", "creation_status",
                }:
                    manifest["omitted"].append(safe_rel)
                    continue
                data = clean_file(path, markers)
                scan = safe_rel + "\n" + data
                if SECRET.search(scan) or HOME.search(scan):
                    raise ValueError("Residual personal identifier")
                if any(m.lower() in scan.lower() for m in markers):
                    raise ValueError("Residual supplied marker")
                archive.writestr(safe_rel, data.encode("utf-8"))
                manifest["files"][safe_rel] = hashlib.sha256(
                    data.encode("utf-8")
                ).hexdigest()
            body = json.dumps(manifest, indent=2, ensure_ascii=True)
            if any(m.lower() in body.lower() for m in markers):
                raise ValueError("Residual manifest marker")
            archive.writestr("pack_manifest.json", body)
        # Exclusive publication protects an earlier clean bundle.
        os.link(scratch, destination)
    finally:
        scratch.unlink(missing_ok=True)
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destination", type=Path)
    ap.add_argument("--source", type=Path, default=runs_root())
    ap.add_argument("--marker", action="append", default=[])
    args = ap.parse_args()
    markers = args.marker + [
        os.getenv("SCRUB_EMAIL", ""), socket.gethostname(),
        getpass.getuser(),
    ]
    # Short user names cause false positives in structural keys.
    markers = [m for m in markers if len(m) >= 4]
    target = args.destination / (
        "lab-runs-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        + ".zip"
    )
    try:
        manifest = pack(args.source, target, markers)
        print(f"Wrote {target}: {len(manifest['files'])} files")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Pack refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

