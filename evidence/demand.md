# Demand Evidence

- Primary source: `https://github.com/anthropics/claude-code/issues/36914`
- Control brief: `project-foundry/briefs/selected-project.md` selects `mcp-stdio-registration-harness`
- Repeated pain point: developers can launch a local stdio MCP server and still not know whether registration truly completed or whether tool exposure failed before use
- Proof boundary for this release: one local CLI command, local fixture servers only, and one compact report proving `initialize`, proving `tools/list`, and recording that `notifications/initialized` was sent in sequence before tool listing
- Locked non-goals: auth diagnostics, HTTP/SSE transports, config-file parsing, tool invocation, or wider MCP client behavior
