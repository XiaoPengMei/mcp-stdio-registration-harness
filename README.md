# mcp-stdio-registration-harness

`mcp-stdio-registration-harness` is a deliberately small local proof for one narrow workflow: launch one local MCP stdio server command, run the minimal registration handshake, and prove whether `initialize` completes, `notifications/initialized` is sent in sequence, and `tools/list` exposes tools or fails.

The CLI surface stays intentionally minimal:

```bash
mcp-stdio-registration-harness probe -- <server-command...>
mcp-stdio-registration-harness probe --json -- <server-command...>
python -m mcp_stdio_registration_harness probe -- <server-command...>
```

## Supported scope in v1

- local stdio subprocess commands only
- newline-delimited JSON-RPC on stdout only
- one strict proof sequence:
  1. spawn the child command
  2. fail if stdout emits bytes before the handshake starts
  3. send `initialize`
  4. wait for the initialize response
  5. send `notifications/initialized`
  6. send `tools/list`
  7. report whether tools were exposed

## Out of scope

- HTTP or SSE transports
- auth or token diagnostics
- `.mcp.json` parsing or wider config ecosystems
- invoking tools
- full MCP client behavior beyond the minimal registration proof

## Local install

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
```

## Fixture-driven examples

Healthy tools exposure:

```bash
mcp-stdio-registration-harness probe -- "$(which python3)" "$PWD/tests/fixtures/stdio/healthy_server.py"
```

JSON verdict for a failing `tools/list` path:

```bash
mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/tools_list_error_server.py"
```

## Verification commands

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/python -m pip wheel --no-deps --no-build-isolation . -w dist
.venv/bin/mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/healthy_server.py"
.venv/bin/mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/tools_list_error_server.py"
```

The test suite uses only tiny local fixture servers. No external network services are required.

## Project structure

- `src/mcp_stdio_registration_harness/probe.py` - the strict stdio probe and report model
- `src/mcp_stdio_registration_harness/cli.py` - the single CLI entrypoint
- `tests/fixtures/stdio/` - tiny local fake stdio MCP servers for healthy and failing paths
- `tests/test_probe.py` - direct probe coverage for all fixture classes
- `tests/test_cli.py` - CLI output and exit-code coverage
- `evidence/` - demand, selection, QA, and release notes
