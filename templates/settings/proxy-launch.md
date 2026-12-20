# Self-hosted Agent Proxy and model gateway

The self-hosted Agent Proxy is an organization feature in
public beta. It requires a supported self-hosted environment
and separate proxy host. Use the official setup procedure to
issue a key, configure a dedicated CA and listener TLS, and
restrict runner network access to the proxy. On the proxy host:

```sh
claude self-hosted-agent-proxy --help
claude self-hosted-agent-proxy run
```

On the runner, inspect help for --agent-proxy-url and
--hide-token-from-sandbox before adding those flags to the
operator's existing runner command. The latter is documented
in 2.1.353 for non-Windows runners. Keep service credentials
in the proxy secret store. Validate a harmless permitted
request and denied destination in a disposable runner.

self-hosted-proxy.json is a separate model-gateway client
settings example for user or managed scope. It uses an
invalid example URL and a dummy model_headers.py helper.
Copy the helper to .claude/model_headers.py, replace the
helper command with an absolute trusted path, and replace
the endpoint only for an approved gateway. The real helper
must emit string-valued JSON headers. customHeadersHelper
applies to model requests and requires at least 2.1.341.
Use otelHeadersHelper separately for the telemetry collector.

Sandbox settings are for supported Bash sandbox environments
(macOS, Linux and WSL2). Managed-only values require actual
administrative deployment. Native Windows Python tooling
runs independently of Claude Code sandbox support.

Runtime and proxy deployment are unverified in Stage 2.
Source: https://code.claude.com/docs/en/self-hosted-agent-proxy-setup
Source: https://code.claude.com/docs/en/settings-reference
Source: https://code.claude.com/docs/en/changelog
