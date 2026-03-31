from __future__ import annotations

import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.fixtures.stdio.fixture_lib import expect_method, write_message


def main() -> int:
    initialize = expect_method("initialize")
    write_message(
        {
            "jsonrpc": "2.0",
            "id": initialize.get("id"),
            "result": {
                "protocolVersion": "2025-03-26",
                "serverInfo": {"name": "healthy-stdio-fixture", "version": "0.1.0"},
                "capabilities": {"tools": {}},
            },
        }
    )

    initialized = expect_method("notifications/initialized")
    if "id" in initialized:
        return 2

    tools_list = expect_method("tools/list")
    write_message(
        {
            "jsonrpc": "2.0",
            "id": tools_list.get("id"),
            "result": {
                "tools": [
                    {"name": "sum", "description": "add two numbers"},
                    {"name": "status", "description": "show harness health"},
                ]
            },
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
