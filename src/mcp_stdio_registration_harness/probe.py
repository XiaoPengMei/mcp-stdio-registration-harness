from __future__ import annotations

import json
import os
import select
import shlex
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, IO, Sequence

CLIENT_NAME = "mcp-stdio-registration-harness"
CLIENT_VERSION = "0.1.0"
QUIET_PERIOD_SECONDS = 0.2
RESPONSE_TIMEOUT_SECONDS = 2.0


class ProbeProtocolError(RuntimeError):
    pass


@dataclass(slots=True)
class CheckResult:
    name: str
    ok: bool
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass(slots=True)
class Finding:
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


@dataclass(slots=True)
class ProbeReport:
    command: list[str]
    ok: bool
    verdict: str
    phase: str
    checks: list[CheckResult] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    tool_count: int = 0
    tool_names: list[str] = field(default_factory=list)
    server_info: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "command": self.command,
            "ok": self.ok,
            "verdict": self.verdict,
            "phase": self.phase,
            "checks": [check.to_dict() for check in self.checks],
            "findings": [finding.to_dict() for finding in self.findings],
            "toolCount": self.tool_count,
            "toolNames": self.tool_names,
        }
        if self.server_info is not None:
            payload["serverInfo"] = self.server_info
        return payload


class _JsonLineReader:
    def __init__(self, fd: int) -> None:
        self.fd = fd
        self.buffer = b""

    def read_line(self, timeout: float) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while b"\n" not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("timed out waiting for a JSON line on stdout")
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                continue
            chunk = os.read(self.fd, 4096)
            if not chunk:
                raise EOFError("server closed stdout before sending a JSON line")
            self.buffer += chunk

        line, remainder = self.buffer.split(b"\n", 1)
        self.buffer = remainder
        line = line.rstrip(b"\r")
        if not line:
            raise ProbeProtocolError("stdout produced an empty line instead of JSON-RPC")

        try:
            payload = json.loads(line.decode("utf-8"))
        except json.JSONDecodeError as exc:
            preview = line.decode("utf-8", errors="replace")
            raise ProbeProtocolError(f"stdout line is not valid JSON: {preview}") from exc

        if not isinstance(payload, dict):
            raise ProbeProtocolError("JSON-RPC line must decode to an object")
        return payload


def _initialize_request() -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": CLIENT_NAME, "version": CLIENT_VERSION},
        },
    }


def _initialized_notification() -> dict[str, Any]:
    return {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}


def _tools_list_request() -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}


def _write_json_line(stream: IO[bytes], payload: dict[str, Any]) -> None:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8") + b"\n"
    stream.write(body)
    stream.flush()


def _read_available(fd: int, timeout: float) -> bytes:
    ready, _, _ = select.select([fd], [], [], timeout)
    if not ready:
        return b""
    return os.read(fd, 4096)


def _preview_bytes(data: bytes) -> str:
    text = data.decode("utf-8", errors="replace").strip()
    return text or repr(data)


def _terminate_process(process: subprocess.Popen[bytes]) -> str:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1)

    stderr_text = ""
    if process.stderr is not None:
        stderr_text = process.stderr.read().decode("utf-8", errors="replace").strip()

    for stream in (process.stdin, process.stdout, process.stderr):
        if stream is not None and not stream.closed:
            stream.close()

    return stderr_text


def _append_finding(report: ProbeReport, code: str, message: str) -> None:
    report.findings.append(Finding(code=code, message=message))


def _append_check(report: ProbeReport, name: str, ok: bool, detail: str) -> None:
    report.checks.append(CheckResult(name=name, ok=ok, detail=detail))


def _result_object(payload: dict[str, Any], *, phase: str) -> dict[str, Any]:
    result = payload.get("result")
    if not isinstance(result, dict):
        raise ProbeProtocolError(f"{phase} response did not contain an object result")
    return result


def _extract_server_info(result: dict[str, Any]) -> dict[str, Any] | None:
    server_info = result.get("serverInfo")
    if isinstance(server_info, dict):
        return server_info
    return None


def _extract_tool_names(result: dict[str, Any]) -> list[str]:
    tools = result.get("tools")
    if not isinstance(tools, list):
        raise ProbeProtocolError("tools/list response did not contain a tools array")

    tool_names: list[str] = []
    for tool in tools:
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str):
            raise ProbeProtocolError("tools/list returned a tool without a string name")
        tool_names.append(tool["name"])
    return tool_names


def probe_server(command: Sequence[str]) -> ProbeReport:
    if not command:
        raise ValueError("probe command must not be empty")

    report = ProbeReport(
        command=[str(part) for part in command],
        ok=False,
        verdict="spawn_failed",
        phase="spawn",
    )
    process: subprocess.Popen[bytes] | None = None
    stderr_text = ""

    try:
        process = subprocess.Popen(
            report.command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        _append_check(report, "spawn", True, "process started successfully")

        if process.stdin is None or process.stdout is None:
            raise ProbeProtocolError("child process did not expose stdin/stdout pipes")

        reader = _JsonLineReader(process.stdout.fileno())
        initial_bytes = _read_available(process.stdout.fileno(), QUIET_PERIOD_SECONDS)
        if initial_bytes:
            report.verdict = "stdout_pollution"
            report.phase = "pre_initialize"
            _append_check(report, "stdout_quiet", False, "detected stdout bytes before initialize")
            _append_finding(
                report,
                "stdout_pollution",
                f"server wrote stdout bytes before initialize: {_preview_bytes(initial_bytes)}",
            )
            return report

        _append_check(report, "stdout_quiet", True, "stdout stayed quiet before initialize")

        if process.poll() is not None:
            report.verdict = "early_exit"
            report.phase = "pre_initialize"
            _append_check(report, "process_liveness", False, "server exited before initialize")
            _append_finding(
                report,
                "early_exit",
                f"server exited before initialize with code {process.returncode}",
            )
            return report

        report.phase = "initialize"
        _write_json_line(process.stdin, _initialize_request())
        initialize_response = reader.read_line(RESPONSE_TIMEOUT_SECONDS)
        if initialize_response.get("error") is not None:
            report.verdict = "initialize_error"
            _append_check(report, "initialize", False, "initialize returned an error payload")
            _append_finding(
                report,
                "initialize_error",
                f"initialize returned error: {initialize_response['error']}",
            )
            return report

        initialize_result = _result_object(initialize_response, phase="initialize")
        report.server_info = _extract_server_info(initialize_result)
        _append_check(report, "initialize", True, "initialize returned a result payload")

        report.phase = "initialized"
        _write_json_line(process.stdin, _initialized_notification())
        _append_check(report, "initialized_notification", True, "sent notifications/initialized")

        if process.poll() is not None:
            report.verdict = "early_exit"
            _append_check(report, "process_liveness", False, "server exited before tools/list")
            _append_finding(
                report,
                "early_exit",
                f"server exited before tools/list with code {process.returncode}",
            )
            return report

        report.phase = "tools_list"
        _write_json_line(process.stdin, _tools_list_request())
        tools_list_response = reader.read_line(RESPONSE_TIMEOUT_SECONDS)
        if tools_list_response.get("error") is not None:
            report.verdict = "tools_list_error"
            _append_check(report, "tools_list", False, "tools/list returned an error payload")
            _append_finding(
                report,
                "tools_list_error",
                f"tools/list returned error: {tools_list_response['error']}",
            )
            return report

        tools_result = _result_object(tools_list_response, phase="tools/list")
        report.tool_names = _extract_tool_names(tools_result)
        report.tool_count = len(report.tool_names)
        _append_check(report, "tools_list", True, "tools/list returned a tools array")

        if report.tool_count == 0:
            report.verdict = "empty_tools"
            _append_check(report, "tool_exposure", False, "tools/list returned zero tools")
            _append_finding(report, "empty_tools", "tools/list succeeded but exposed zero tools")
            return report

        report.ok = True
        report.verdict = "healthy"
        report.phase = "done"
        _append_check(report, "tool_exposure", True, f"exposed {report.tool_count} tools")
        return report
    except FileNotFoundError as exc:
        report.verdict = "spawn_failed"
        report.phase = "spawn"
        _append_check(report, "spawn", False, str(exc))
        _append_finding(report, "spawn_failed", str(exc))
        return report
    except EOFError as exc:
        report.verdict = "early_exit"
        _append_check(report, report.phase, False, str(exc))
        _append_finding(report, "early_exit", str(exc))
        return report
    except TimeoutError as exc:
        report.verdict = "timeout"
        _append_check(report, report.phase, False, str(exc))
        _append_finding(report, "timeout", str(exc))
        return report
    except OSError as exc:
        report.verdict = "spawn_failed"
        _append_check(report, report.phase, False, str(exc))
        _append_finding(report, "spawn_failed", str(exc))
        return report
    except (ProbeProtocolError, json.JSONDecodeError) as exc:
        report.verdict = "protocol_error"
        _append_check(report, report.phase, False, str(exc))
        _append_finding(report, "protocol_error", str(exc))
        return report
    finally:
        if process is not None:
            stderr_text = _terminate_process(process)
            if stderr_text and not report.ok:
                _append_finding(report, "stderr", stderr_text)


def render_human_report(report: ProbeReport) -> str:
    status = "PASS" if report.ok else "FAIL"
    lines = [
        f"{status} mcp-stdio-registration-harness probe",
        f"command: {shlex.join(report.command)}",
        f"verdict: {report.verdict}",
        f"phase: {report.phase}",
        f"tool count: {report.tool_count}",
        f"tool names: {', '.join(report.tool_names) if report.tool_names else '(none)'}",
    ]
    if report.server_info is not None:
        lines.append(f"server info: {json.dumps(report.server_info, sort_keys=True)}")

    lines.append("checks:")
    for check in report.checks:
        marker = "OK" if check.ok else "FAIL"
        lines.append(f"- {marker} {check.name}: {check.detail}")

    if report.findings:
        lines.append("findings:")
        for finding in report.findings:
            lines.append(f"- {finding.code}: {finding.message}")

    return "\n".join(lines)
