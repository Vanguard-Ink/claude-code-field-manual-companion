# Local telemetry capture (Chapter 14)

The JSON file belongs in an authorized developer's user settings
or an administrator's managed settings. Repository settings cannot
enable the exporter or configure its destination. Managed settings
or a corporate launcher can override the destination. Check
/status before using a live exporter. Use a disposable account and
a synthetic canary in the prompt, tool input and output.

From the companion checkout, start the loopback receiver:

```text
python tools/otlp_sink.py runs/otel.jsonl
```

The receiver accepts OTLP HTTP/JSON logs, metrics and traces.
The sample settings emit metrics and logs, with tracing disabled.
The receiver preserves raw payloads locally. After a controlled
run, stop the receiver and scan the capture for personal markers
and the synthetic canary before sharing:

```text
python tools/canary_scan.py runs/otel.jsonl CANARY-TEST
```

Content gates suppress prompt and response text and tool content
when the exporter honors them. Some identity fields, including
email and organization ID, remain present when available. Use the
sanitization step for evidence exports. Retain the raw original
locally with its exact source hash.

For an authenticated external collector, current documentation
specifies the otelHeadersHelper setting with an absolute script
path. Supply a trusted helper outside the agent workspace that
returns a JSON object of string header names and values. Dynamic
headers apply to HTTP/JSON and HTTP/protobuf, not gRPC. Use a
separate customHeadersHelper for model gateway requests. Check
actual exporter behavior and scan a synthetic token before
enabling a real collector. The local receiver needs no helper.

Compare per-session transcript usage to metric series. A missing
metric or duplicate series is an evidence gap. A local POST
receipt is a receiver test, and a model exporter run has its own
version, provider and policy conditions.

Sources retrieved December 20, 2026:

- https://code.claude.com/docs/en/monitoring-usage
- https://code.claude.com/docs/en/changelog
