# Failure Path QA

## Commands exercised

```bash
python3 -m unittest discover -s tests
.venv/bin/mcp-stdio-registration-harness probe -- "$(which python3)" "$PWD/tests/fixtures/stdio/tools_list_error_server.py"
.venv/bin/mcp-stdio-registration-harness probe --json -- "$(which python3)" "$PWD/tests/fixtures/stdio/polluted_server.py"
```

## Expected result

- the `tools_list_error_server.py` fixture should report `tools_list_error`
- the `polluted_server.py` fixture should report `stdout_pollution`
- direct probe coverage should also classify `empty_tools`, `initialize_error`, and `early_exit`
- failing cases should exit `1`

## Actual result

- local unit tests covered `empty_tools`, `initialize_error`, `stdout_pollution`, `early_exit`, and `tools_list_error` as part of `Ran 5 tests ... OK`
- human-readable CLI output surfaced `verdict: tools_list_error`
- JSON output surfaced `verdict: stdout_pollution`
- failing cases returned non-zero status without attempting any repair behavior
