"""Call Net-SNMP and map CyberPower OIDs to exporter field names.

The exporter deliberately uses the system ``snmpget`` command instead of a
Python SNMP library. This module contains that external-process boundary so the
rest of the package only works with named raw values.
"""

import re
import subprocess
import time

from cyberpower_prometheus_exporter.config import CONFIG

SNMPGET_PROCESS_TIMEOUT_SECONDS = 10
COMMAND_NOT_FOUND_RETURN_CODE = 127
COMMAND_TIMEOUT_RETURN_CODE = 124
COMMAND_EXECUTION_ERROR_RETURN_CODE = 1

# Numeric OIDs are mapped to stable internal names. Using numeric output avoids
# depending on locally installed MIB files or their symbolic naming behavior.
OIDS = {
    # Battery state and replacement metadata.
    ".1.3.6.1.4.1.3808.1.1.1.2.1.1.0": "battery_status",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.2.0": "time_on_battery",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.3.0": "last_replace_date",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.4.0": "recommended_age_months",
    # Live battery telemetry.
    ".1.3.6.1.4.1.3808.1.1.1.2.2.1.0": "charge_percent",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.2.0": "voltage_tenths",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.3.0": "temperature_celsius",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.4.0": "runtime",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.5.0": "replace_indicator",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.8.0": "nominal_voltage",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.9.0": "battery_life_raw",
    # Battery self-test. Both OIDs were confirmed empirically on 2026-07-27 by
    # running a manual test and diffing an SNMP walk: the result moved 4 -> 1
    # and the date changed from NULL to "07/27/2026".
    ".1.3.6.1.4.1.3808.1.1.1.7.2.3.0": "self_test_result",
    ".1.3.6.1.4.1.3808.1.1.1.7.2.4.0": "self_test_date",
}


def run_snmpget() -> tuple[int, dict[str, str], str, float]:
    """Retrieve all configured OIDs in one ``snmpget`` invocation.

    Process-level failures are returned as normal scrape failures instead of
    escaping as exceptions. This keeps the HTTP endpoint available so
    Prometheus can observe and alert on the exporter failure.

    Returns:
        A tuple containing the process return code, values keyed by their
        internal names, stripped error text, and elapsed time in seconds.
    """

    cmd = [
        "snmpget",
        "-v2c",
        "-c",
        CONFIG.community,
        "-t",
        "2",
        "-r",
        "1",
        # Force numeric OIDs so output can be matched against OIDS regardless
        # of which MIB files are installed on the host.
        "-On",
        CONFIG.ups_ip,
    ] + list(OIDS.keys())

    start = time.time()

    try:
        process = subprocess.run(
            cmd,
            text=True,
            capture_output=True,
            timeout=SNMPGET_PROCESS_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        duration = time.time() - start
        return (
            COMMAND_NOT_FOUND_RETURN_CODE,
            {},
            "snmpget command not found",
            duration,
        )
    except subprocess.TimeoutExpired:
        duration = time.time() - start
        return (
            COMMAND_TIMEOUT_RETURN_CODE,
            {},
            f"snmpget timed out after {SNMPGET_PROCESS_TIMEOUT_SECONDS} seconds",
            duration,
        )
    except OSError as error:
        duration = time.time() - start
        return (
            COMMAND_EXECUTION_ERROR_RETURN_CODE,
            {},
            f"Unable to execute snmpget: {error}",
            duration,
        )

    duration = time.time() - start
    values: dict[str, str] = {}

    for line in process.stdout.splitlines():
        line = line.strip()

        # Keep the typed value intact for parsing.py. Only the numeric OID is
        # interpreted at this transport boundary.
        match = re.match(
            r"^(\.\d+(?:\.\d+)*)\s+=\s+(.+)$",
            line,
        )

        if not match:
            # Ignore diagnostics or unexpected lines rather than treating them
            # as metric values.
            continue

        oid, raw = match.groups()
        key = OIDS.get(oid)

        if key:
            values[key] = raw

    error_text = process.stderr.strip()

    if process.returncode != 0 and not error_text:
        error_text = f"snmpget exited with status {process.returncode}"
    elif not values and not error_text:
        error_text = "snmpget returned no recognized values"

    return process.returncode, values, error_text, duration
