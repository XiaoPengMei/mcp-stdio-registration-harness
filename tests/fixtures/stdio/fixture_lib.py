from __future__ import annotations

import json
import sys
from typing import Any


def read_message() -> dict[str, Any]:
    line = sys.stdin.buffer.readline()
    if not line:
        raise SystemExit(0)

    payload = json.loads(line.decode("utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit("input line must decode to a JSON object")
    return payload


def write_message(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")))
    sys.stdout.write("\n")
    sys.stdout.flush()


def expect_method(method: str) -> dict[str, Any]:
    payload = read_message()
    if payload.get("method") != method:
        raise SystemExit(f"expected {method}, got {payload.get('method')}")
    return payload
