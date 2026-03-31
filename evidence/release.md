# Release Evidence

## Release command set

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/python -m pip wheel --no-deps --no-build-isolation . -w dist
.venv/bin/mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/healthy_server.py"
.venv/bin/mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/tools_list_error_server.py"
```

## What shipped

- a small Python CLI with exactly one command: `probe [--json] -- <server-command...>`
- a strict stdio-only proof sequence for `initialize`, `notifications/initialized`, and `tools/list`
- a compact report model with `command`, `ok`, `verdict`, `phase`, `checks`, `findings`, `toolCount`, `toolNames`, and optional `serverInfo`
- fixture-driven tests for healthy tools exposure, empty tools, initialize error, stdout pollution, early exit, and tools-list error
- release docs and evidence focused on the narrow demand signal

## Scope check

- no HTTP or SSE transport support
- no auth handling
- no `.mcp.json` parsing or config-doctor behavior
- no tool invocation
- no full MCP client emulation

## Public demo statement

This release proves one narrow workflow: a developer can point the harness at one local stdio server command and get a human-readable or JSON verdict showing whether the server stayed quiet, initialized correctly, received the harness's in-sequence `notifications/initialized` send step, and then exposed tools through `tools/list` or failed before registration completed.
