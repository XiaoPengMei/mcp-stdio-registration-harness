from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures"


def cli_env() -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": str(SRC_DIR)}


class CliTests(unittest.TestCase):
    def test_cli_emits_json_for_healthy_server(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "mcp_stdio_registration_harness",
                "probe",
                "--json",
                "--",
                sys.executable,
                str(FIXTURES / "stdio" / "healthy_server.py"),
            ],
            capture_output=True,
            env=cli_env(),
            text=True,
        )

        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["verdict"], "healthy")
        self.assertEqual(payload["toolCount"], 2)
        self.assertEqual(payload["toolNames"], ["sum", "status"])

    def test_cli_human_output_returns_failure_exit_code(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "mcp_stdio_registration_harness",
                "probe",
                "--",
                sys.executable,
                str(FIXTURES / "stdio" / "tools_list_error_server.py"),
            ],
            capture_output=True,
            env=cli_env(),
            text=True,
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL mcp-stdio-registration-harness probe", result.stdout)
        self.assertIn("verdict: tools_list_error", result.stdout)
        self.assertIn("tools_list_error", result.stdout)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
