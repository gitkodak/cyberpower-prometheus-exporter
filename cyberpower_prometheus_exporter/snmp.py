"""Call Net-SNMP and map CyberPower OIDs to exporter field names.

The exporter deliberately uses the system ``snmpget`` command instead of a
Python SNMP library. This module contains that external-process boundary so the
rest of the package only works with named raw values.
"""

import os
import re
import subprocess
import time

# Connection settings are read once at process startup. The community string is
# passed directly to snmpget and is never exposed as a Prometheus label.
UPS_IP = os.environ.get("UPS_IP", "192.168.0.111")
COMMUNITY = os.environ.get("COMMUNITY", "public")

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
}


def run_snmpget() -> tuple[int, dict[str, str], str, float]:
    """Retrieve all configured OIDs in one ``snmpget`` invocation.

    Returns:
        A tuple containing the process return code, values keyed by their
        internal names, stripped stderr text, and elapsed time in seconds.
    """

    cmd = [
        "snmpget",
        "-v2c",
        "-c",
        COMMUNITY,
        "-t",
        "2",
        "-r",
        "1",
        # Force numeric OIDs so output can be matched against OIDS regardless
        # of which MIB files are installed on the host.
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

    return process.returncode, values, process.stderr.strip(), duration
