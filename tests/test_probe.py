from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PROBE_SPEC = importlib.util.spec_from_file_location(
    "mcp_stdio_registration_harness.probe",
    SRC_DIR / "mcp_stdio_registration_harness" / "probe.py",
)
if PROBE_SPEC is None or PROBE_SPEC.loader is None:
    raise RuntimeError("failed to load probe module for tests")
PROBE_MODULE = importlib.util.module_from_spec(PROBE_SPEC)
sys.modules[PROBE_SPEC.name] = PROBE_MODULE
PROBE_SPEC.loader.exec_module(PROBE_MODULE)
probe_server = PROBE_MODULE.probe_server
render_human_report = PROBE_MODULE.render_human_report


def fixture_command(script_name: str) -> list[str]:
    return [os.environ.get("PYTHON_BIN", sys.executable), str(FIXTURES / "stdio" / script_name)]


class ProbeServerTests(unittest.TestCase):
    def test_healthy_server_reports_tool_exposure(self) -> None:
        report = probe_server(fixture_command("healthy_server.py"))

        self.assertTrue(report.ok)
        self.assertEqual(report.verdict, "healthy")
        self.assertEqual(report.phase, "done")
        self.assertEqual(report.tool_count, 2)
        self.assertEqual(report.tool_names, ["sum", "status"])
        self.assertEqual(report.server_info, {"name": "healthy-stdio-fixture", "version": "0.1.0"})
        self.assertTrue(all(check.ok for check in report.checks))

    def test_failure_fixtures_classify_each_registration_break(self) -> None:
        cases = [
            ("empty_tools_server.py", "empty_tools", "tools_list", "empty_tools"),
            ("initialize_error_server.py", "initialize_error", "initialize", "initialize_error"),
            ("polluted_server.py", "stdout_pollution", "pre_initialize", "stdout_pollution"),
            ("early_exit_server.py", "early_exit", "pre_initialize", "early_exit"),
            ("tools_list_error_server.py", "tools_list_error", "tools_list", "tools_list_error"),
        ]

        for script_name, verdict, phase, finding_code in cases:
            with self.subTest(script_name=script_name):
                report = probe_server(fixture_command(script_name))
                self.assertFalse(report.ok)
                self.assertEqual(report.verdict, verdict)
                self.assertEqual(report.phase, phase)
                self.assertIn(finding_code, [finding.code for finding in report.findings])

    def test_human_report_mentions_verdict_and_tools(self) -> None:
        report = probe_server(fixture_command("healthy_server.py"))
        rendered = render_human_report(report)

        self.assertIn("PASS mcp-stdio-registration-harness probe", rendered)
        self.assertIn("verdict: healthy", rendered)
        self.assertIn("tool count: 2", rendered)
        self.assertIn("tool names: sum, status", rendered)


if __name__ == "__main__":
    unittest.main()
