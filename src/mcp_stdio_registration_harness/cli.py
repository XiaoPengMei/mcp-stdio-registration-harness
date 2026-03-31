from __future__ import annotations

import argparse
import json
from typing import Sequence

from .probe import probe_server, render_human_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mcp-stdio-registration-harness",
        description="Prove local MCP stdio registration with initialize, initialized, and tools/list.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    probe = subparsers.add_parser(
        "probe",
        help="launch one local stdio server command and prove tool registration",
    )
    probe.add_argument("--json", action="store_true", help="print machine-readable JSON verdicts")
    probe.add_argument(
        "server_command",
        nargs=argparse.REMAINDER,
        help="local stdio server command, usually passed after --",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "probe":
        parser.error(f"unsupported command: {args.command}")

    command = list(args.server_command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("probe requires a local server command after --")

    report = probe_server(command)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(render_human_report(report))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
