"""Local OTLP/HTTP-JSON receiver: output.jsonl [port].

Accept only three OTLP signal paths, bounded plain/gzip JSON.
Raw captures may contain sensitive data. Scan before sharing.
"""
import argparse
import gzip
import io
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MAX_BYTES = 4 * 1024 * 1024
SIGNALS = {
    "/v1/metrics": "resourceMetrics",
    "/v1/logs": "resourceLogs",
    "/v1/traces": "resourceSpans",
}


def decode_payload(raw, encoding, signal):
    if encoding == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
            raw = f.read(MAX_BYTES + 1)
    elif encoding not in ("", "identity"):
        raise ValueError("unsupported content encoding")
    if len(raw) > MAX_BYTES:
        raise ValueError("payload too large")
    body = json.loads(raw)
    if not isinstance(body, dict) or not isinstance(
        body.get(SIGNALS[signal]), list
    ):
        raise ValueError("invalid OTLP signal payload")
    return body


def make_handler(out):
    class Sink(BaseHTTPRequestHandler):
        def do_POST(self):
            self.connection.settimeout(5)
            rejection = None
            if self.path not in SIGNALS:
                rejection = 404
            elif self.headers.get_content_type() != "application/json":
                rejection = 415
            try:
                size = int(self.headers.get("Content-Length", ""))
                if not 0 < size <= MAX_BYTES:
                    self.send_error(rejection or 413)
                    return
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError("incomplete payload")
                # Consume bounded request bodies before closing the socket.
                # Windows may reset a connection with unread input.
                if rejection:
                    self.send_error(rejection)
                    return
                body = decode_payload(
                    raw, self.headers.get("Content-Encoding", ""),
                    self.path
                )
            except (ValueError, OSError, EOFError):
                self.send_error(rejection or 400)
                return
            try:
                with out.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps({
                        "path": self.path, "body": body
                    }) + "\n")
            except OSError:
                self.send_error(500)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    return Sink


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("port", nargs="?", type=int, default=4318)
    args = parser.parse_args()
    with HTTPServer(
        ("127.0.0.1", args.port), make_handler(args.output)
    ) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
