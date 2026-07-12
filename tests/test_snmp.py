"""Tests for the Net-SNMP subprocess boundary."""

import subprocess

import pytest

from cyberpower_prometheus_exporter import snmp
from cyberpower_prometheus_exporter.config import ExporterConfig


def test_run_snmpget_executes_expected_command_and_parses_values(
    monkeypatch,
) -> None:
    captured_command: list[str] = []

    config = ExporterConfig(
        ups_ip="ups.example.test",
        community="monitoring",
        port=9120,
    )
    monkeypatch.setattr(snmp, "CONFIG", config)

    known_oid = next(iter(snmp.OIDS))
    known_key = snmp.OIDS[known_oid]

    stdout = "\n".join(
        [
            f"{known_oid} = INTEGER: 2",
            ".1.3.6.1.4.1.99999.1.0 = INTEGER: 123",
            "this is not valid Net-SNMP output",
        ]
    )

    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        captured_command.extend(command)

        assert text is True
        assert capture_output is True
        assert timeout == snmp.SNMPGET_PROCESS_TIMEOUT_SECONDS

        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout=stdout,
            stderr="",
        )

    timestamps = iter([100.0, 100.125])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert captured_command == [
        "snmpget",
        "-v2c",
        "-c",
        config.community,
        "-t",
        "2",
        "-r",
        "1",
        "-On",
        config.ups_ip,
        *snmp.OIDS.keys(),
    ]

    assert return_code == 0
    assert values == {
        known_key: "INTEGER: 2",
    }
    assert stderr == ""
    assert duration == 0.125


def test_run_snmpget_returns_command_error_information(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=command,
            returncode=1,
            stdout="",
            stderr="  Timeout: No Response from UPS  \n",
        )

    timestamps = iter([10.0, 12.5])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == 1
    assert values == {}
    assert stderr == "Timeout: No Response from UPS"
    assert duration == 2.5


def test_run_snmpget_describes_nonzero_exit_without_stderr(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=command,
            returncode=2,
            stdout="",
            stderr="",
        )

    timestamps = iter([10.0, 10.25])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == 2
    assert values == {}
    assert stderr == "snmpget exited with status 2"
    assert duration == 0.25


def test_run_snmpget_describes_empty_unrecognized_output(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout="unexpected output",
            stderr="",
        )

    timestamps = iter([10.0, 10.125])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == 0
    assert values == {}
    assert stderr == "snmpget returned no recognized values"
    assert duration == 0.125


def test_run_snmpget_handles_missing_command(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError

    timestamps = iter([20.0, 20.01])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == snmp.COMMAND_NOT_FOUND_RETURN_CODE
    assert values == {}
    assert stderr == "snmpget command not found"
    assert duration == pytest.approx(0.01)


def test_run_snmpget_handles_process_timeout(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(command, timeout)

    timestamps = iter([30.0, 40.0])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == snmp.COMMAND_TIMEOUT_RETURN_CODE
    assert values == {}
    assert stderr == (
        f"snmpget timed out after {snmp.SNMPGET_PROCESS_TIMEOUT_SECONDS} seconds"
    )
    assert duration == 10.0


def test_run_snmpget_handles_operating_system_error(
    monkeypatch,
) -> None:
    def fake_run(
        command: list[str],
        *,
        text: bool,
        capture_output: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        raise PermissionError("permission denied")

    timestamps = iter([50.0, 50.5])

    monkeypatch.setattr(snmp.subprocess, "run", fake_run)
    monkeypatch.setattr(snmp.time, "time", lambda: next(timestamps))

    return_code, values, stderr, duration = snmp.run_snmpget()

    assert return_code == snmp.COMMAND_EXECUTION_ERROR_RETURN_CODE
    assert values == {}
    assert stderr == "Unable to execute snmpget: permission denied"
    assert duration == 0.5


def test_oid_names_are_unique() -> None:
    names = list(snmp.OIDS.values())

    assert len(names) == len(set(names))
