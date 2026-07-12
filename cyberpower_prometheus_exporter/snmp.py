"""SNMP transport and CyberPower OID definitions."""

import os
import re
import subprocess
import time

UPS_IP = os.environ.get("UPS_IP", "192.168.0.111")
COMMUNITY = os.environ.get("COMMUNITY", "public")

OIDS = {
    ".1.3.6.1.4.1.3808.1.1.1.2.1.1.0": "battery_status",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.2.0": "time_on_battery",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.3.0": "last_replace_date",
    ".1.3.6.1.4.1.3808.1.1.1.2.1.4.0": "recommended_age_months",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.1.0": "charge_percent",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.2.0": "voltage_tenths",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.3.0": "temperature_celsius",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.4.0": "runtime",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.5.0": "replace_indicator",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.8.0": "nominal_voltage",
    ".1.3.6.1.4.1.3808.1.1.1.2.2.9.0": "battery_life_raw",
}


def run_snmpget() -> tuple[int, dict[str, str], str, float]:
    """Retrieve all configured OIDs from the CyberPower UPS."""

    cmd = [
        "snmpget",
        "-v2c",
        "-c",
        COMMUNITY,
        "-t",
        "2",
        "-r",
        "1",
        "-On",
        UPS_IP,
    ] + list(OIDS.keys())

    start = time.time()

    process = subprocess.run(
        cmd,
        text=True,
        capture_output=True,
        timeout=10,
    )

    duration = time.time() - start

    values: dict[str, str] = {}

    for line in process.stdout.splitlines():
        line = line.strip()

        match = re.match(
            r"^(\.\d+(?:\.\d+)*)\s+=\s+(.+)$",
            line,
        )

        if not match:
            continue

        oid, raw = match.groups()
        key = OIDS.get(oid)

        if key:
            values[key] = raw

    return process.returncode, values, process.stderr.strip(), duration
