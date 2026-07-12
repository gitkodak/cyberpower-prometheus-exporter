#!/usr/bin/env python3

import calendar
import os
import re
import subprocess
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


UPS_IP = os.environ.get("UPS_IP", "192.168.0.111")
COMMUNITY = os.environ.get("COMMUNITY", "public")
PORT = int(os.environ.get("PORT", "9120"))

LABELS = 'ups="PR3000RT2U",source="rmcard205_snmp"'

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


def run_snmpget():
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

    p = subprocess.run(
        cmd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=10,
    )

    duration = time.time() - start

    values = {}

    for line in p.stdout.splitlines():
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

    return p.returncode, values, p.stderr.strip(), duration


def int_value(raw):
    if raw is None or raw == "NULL":
        return None

    match = re.search(r":\s*(-?\d+)", raw)

    if match:
        return int(match.group(1))

    match = re.search(r"(-?\d+)", raw)

    if match:
        return int(match.group(1))

    return None


def timeticks_seconds(raw):
    if raw is None or raw == "NULL":
        return None

    match = re.search(r"\((\d+)\)", raw)

    if not match:
        return None

    centiseconds = int(match.group(1))
    return centiseconds / 100.0


def string_value(raw):
    if raw is None or raw == "NULL":
        return None

    if raw.startswith("STRING:"):
        raw = raw.split(":", 1)[1].strip()

    return raw.strip().strip('"')


def parse_replacement_date(date_text):
    if not date_text:
        return None

    candidates = [
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
    ]

    for fmt in candidates:
        try:
            return datetime.strptime(
                date_text,
                fmt,
            ).replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    return None


def add_calendar_months(dt, months):
    """
    Shift a datetime forward by an exact number of calendar months.

    If the source day does not exist in the destination month, clamp it
    to the final valid day of that month.
    """
    if months is None:
        return None

    total_months = dt.year * 12 + (dt.month - 1) + months
    target_year, zero_based_month = divmod(total_months, 12)
    target_month = zero_based_month + 1

    final_day = calendar.monthrange(
        target_year,
        target_month,
    )[1]

    target_day = min(dt.day, final_day)

    return dt.replace(
        year=target_year,
        month=target_month,
        day=target_day,
    )


def escape_label_value(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace('"', '\\"')
    )


def add_metric(
    lines,
    name,
    help_text,
    value,
    metric_type="gauge",
    labels=LABELS,
):
    if value is None:
        return

    lines.append(f"# HELP {name} {help_text}")
    lines.append(f"# TYPE {name} {metric_type}")
    lines.append(f"{name}{{{labels}}} {value}")


def build_metrics():
    rc, values, stderr, duration = run_snmpget()
    lines = []

    success = 1 if values else 0

    add_metric(
        lines,
        "cyberpower_scrape_success",
        "Whether the CyberPower SNMP scrape returned values.",
        success,
    )

    add_metric(
        lines,
        "cyberpower_scrape_duration_seconds",
        "CyberPower SNMP scrape duration in seconds.",
        f"{duration:.3f}",
    )

    if not values:
        escaped = escape_label_value(stderr)

        lines.append(
            "# HELP cyberpower_scrape_error_info "
            "CyberPower SNMP scrape error."
        )
        lines.append(
            "# TYPE cyberpower_scrape_error_info gauge"
        )
        lines.append(
            f'cyberpower_scrape_error_info'
            f'{{{LABELS},error="{escaped}"}} 1'
        )

        return "\n".join(lines) + "\n"

    battery_status = int_value(values.get("battery_status"))
    replace_indicator = int_value(values.get("replace_indicator"))
    recommended_age = int_value(values.get("recommended_age_months"))
    charge = int_value(values.get("charge_percent"))
    voltage_tenths = int_value(values.get("voltage_tenths"))
    temp_c = int_value(values.get("temperature_celsius"))
    runtime_seconds = timeticks_seconds(values.get("runtime"))
    time_on_battery_seconds = timeticks_seconds(
        values.get("time_on_battery")
    )
    nominal_voltage = int_value(values.get("nominal_voltage"))
    battery_life_raw = int_value(values.get("battery_life_raw"))
    last_replace_date = string_value(values.get("last_replace_date"))

    add_metric(
        lines,
        "cyberpower_battery_status",
        "CyberPower battery status: "
        "1 unknown, 2 normal, 3 low, 4 not present.",
        battery_status,
    )

    add_metric(
        lines,
        "cyberpower_time_on_battery_seconds",
        "Time the UPS has been on battery, in seconds.",
        time_on_battery_seconds,
    )

    add_metric(
        lines,
        "cyberpower_battery_recommended_age_months",
        "CyberPower recommended battery replacement age in months.",
        recommended_age,
    )

    add_metric(
        lines,
        "cyberpower_battery_charge_percent",
        "Battery charge percentage.",
        charge,
    )

    add_metric(
        lines,
        "cyberpower_battery_voltage_volts",
        "Battery voltage in volts.",
        None if voltage_tenths is None else voltage_tenths / 10.0,
    )

    add_metric(
        lines,
        "cyberpower_battery_temperature_celsius",
        "Battery temperature in Celsius.",
        temp_c,
    )

    add_metric(
        lines,
        "cyberpower_battery_runtime_seconds",
        "Estimated battery runtime remaining in seconds.",
        runtime_seconds,
    )

    add_metric(
        lines,
        "cyberpower_battery_replace_indicator",
        "CyberPower replace-battery indicator: "
        "1 OK, 2 replace battery.",
        replace_indicator,
    )

    add_metric(
        lines,
        "cyberpower_battery_needs_replacing",
        "1 when CyberPower reports that the battery needs replacing.",
        1 if replace_indicator == 2 else 0,
    )

    add_metric(
        lines,
        "cyberpower_battery_nominal_voltage_volts",
        "Nominal battery voltage in volts.",
        nominal_voltage,
    )

    if battery_life_raw is not None:
        add_metric(
            lines,
            "cyberpower_battery_life_percent",
            "Battery life percentage if reported by the UPS card.",
            battery_life_raw / 100.0,
        )

    add_metric(
        lines,
        "cyberpower_battery_last_replace_date_present",
        "1 if the UPS card reports a battery replacement date.",
        1 if last_replace_date else 0,
    )

    if last_replace_date:
        safe_date = escape_label_value(last_replace_date)

        lines.append(
            "# HELP cyberpower_battery_last_replace_date_info "
            "Battery replacement date reported by the UPS card."
        )
        lines.append(
            "# TYPE cyberpower_battery_last_replace_date_info gauge"
        )
        lines.append(
            f'cyberpower_battery_last_replace_date_info'
            f'{{{LABELS},date="{safe_date}"}} 1'
        )

        replacement_dt = parse_replacement_date(last_replace_date)

        if replacement_dt:
            now = datetime.now(timezone.utc)

            age_seconds = (now - replacement_dt).total_seconds()
            age_days = age_seconds / 86400.0
            age_months = age_days / 30.4375

            add_metric(
                lines,
                "cyberpower_battery_last_replace_timestamp_seconds",
                "Battery replacement date as a Unix timestamp "
                "in seconds.",
                replacement_dt.timestamp(),
            )

            add_metric(
                lines,
                "cyberpower_battery_age_days",
                "Computed battery age in days from the reported "
                "replacement date.",
                f"{age_days:.1f}",
            )

            add_metric(
                lines,
                "cyberpower_battery_age_months",
                "Computed battery age in average Gregorian months "
                "from the reported replacement date.",
                f"{age_months:.1f}",
            )

            if recommended_age is not None and recommended_age > 0:
                age_ratio = age_months / recommended_age

                add_metric(
                    lines,
                    "cyberpower_battery_age_ratio",
                    "Battery age divided by the recommended replacement "
                    "age; 1.0 means replacement is due.",
                    f"{age_ratio:.3f}",
                )

                replacement_due_dt = add_calendar_months(
                    replacement_dt,
                    recommended_age,
                )

                seconds_until_due = (
                    replacement_due_dt - now
                ).total_seconds()

                days_until_due = seconds_until_due / 86400.0
                days_overdue = max(0.0, -days_until_due)
                months_remaining = days_until_due / 30.4375

                add_metric(
                    lines,
                    "cyberpower_battery_replacement_due_timestamp_seconds",
                    "Recommended battery replacement due date as a "
                    "Unix timestamp in seconds.",
                    replacement_due_dt.timestamp(),
                )

                add_metric(
                    lines,
                    "cyberpower_battery_days_until_replacement_due",
                    "Signed days until recommended battery replacement; "
                    "negative means overdue.",
                    f"{days_until_due:.1f}",
                )

                add_metric(
                    lines,
                    "cyberpower_battery_days_overdue",
                    "Days past the recommended battery replacement date; "
                    "zero when not overdue.",
                    f"{days_overdue:.1f}",
                )

                add_metric(
                    lines,
                    "cyberpower_battery_months_remaining",
                    "Signed approximate months until recommended battery "
                    "replacement; negative means overdue.",
                    f"{months_remaining:.1f}",
                )

    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path

        if path not in ["/", "/metrics"]:
            self.send_response(404)
            self.end_headers()
            return

        data = build_metrics().encode("utf-8")

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("0.0.0.0", PORT),
        Handler,
    )

    print(
        f"Serving CyberPower SNMP metrics on "
        f":{PORT}/metrics for {UPS_IP}",
        flush=True,
    )

    server.serve_forever()
