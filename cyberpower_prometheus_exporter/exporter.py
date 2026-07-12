import calendar
import os
import re
import subprocess
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from cyberpower_prometheus_exporter.metric_definitions import (
    get_metric_definition,
)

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


def int_value(raw: str | None) -> int | None:
    """Parse an integer from Net-SNMP output."""

    if raw is None or raw == "NULL":
        return None

    match = re.search(r":\s*(-?\d+)", raw)

    if match:
        return int(match.group(1))

    match = re.search(r"(-?\d+)", raw)

    if match:
        return int(match.group(1))

    return None


def timeticks_seconds(raw: str | None) -> float | None:
    """Convert SNMP TimeTicks centiseconds to seconds."""

    if raw is None or raw == "NULL":
        return None

    match = re.search(r"\((\d+)\)", raw)

    if not match:
        return None

    centiseconds = int(match.group(1))
    return centiseconds / 100.0


def string_value(raw: str | None) -> str | None:
    """Parse a string from Net-SNMP output."""

    if raw is None or raw == "NULL":
        return None

    if raw.startswith("STRING:"):
        raw = raw.split(":", 1)[1].strip()

    return raw.strip().strip('"')


def parse_replacement_date(date_text: str | None) -> datetime | None:
    """Parse a battery replacement date reported by the UPS."""

    if not date_text:
        return None

    candidates = [
        "%m/%d/%Y",
        "%m-%d-%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
    ]

    for date_format in candidates:
        try:
            return datetime.strptime(
                date_text,
                date_format,
            ).replace(tzinfo=UTC)
        except ValueError:
            pass

    return None


def add_calendar_months(
    value: datetime,
    months: int | None,
) -> datetime | None:
    """
    Shift a datetime forward or backward by an exact number of calendar months.

    If the original day does not exist in the target month, clamp it to the
    final valid day of that month.
    """

    if months is None:
        return None

    total_months = value.year * 12 + (value.month - 1) + months
    target_year, zero_based_month = divmod(total_months, 12)
    target_month = zero_based_month + 1

    final_day = calendar.monthrange(
        target_year,
        target_month,
    )[1]

    target_day = min(value.day, final_day)

    return value.replace(
        year=target_year,
        month=target_month,
        day=target_day,
    )


def escape_label_value(value: object) -> str:
    """Escape a value for use in a Prometheus label."""

    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def append_metric_metadata(
    lines: list[str],
    name: str,
) -> None:
    """Append Prometheus HELP and TYPE lines for a defined metric."""

    definition = get_metric_definition(name)

    lines.append(f"# HELP {name} {definition.help}")
    lines.append(f"# TYPE {name} {definition.metric_type}")


def add_metric(
    lines: list[str],
    name: str,
    value: object | None,
    labels: str = LABELS,
) -> None:
    """Append one Prometheus metric and its metadata."""

    if value is None:
        return

    append_metric_metadata(lines, name)
    lines.append(f"{name}{{{labels}}} {value}")


def build_metrics() -> str:
    """Poll the UPS and render all Prometheus metrics."""

    _return_code, values, stderr, duration = run_snmpget()
    lines: list[str] = []

    success = 1 if values else 0

    add_metric(
        lines,
        "cyberpower_scrape_success",
        success,
    )

    add_metric(
        lines,
        "cyberpower_scrape_duration_seconds",
        f"{duration:.3f}",
    )

    if not values:
        escaped_error = escape_label_value(stderr)
        metric_name = "cyberpower_scrape_error_info"

        append_metric_metadata(lines, metric_name)
        lines.append(f'{metric_name}{{{LABELS},error="{escaped_error}"}} 1')

        return "\n".join(lines) + "\n"

    battery_status = int_value(values.get("battery_status"))
    replace_indicator = int_value(values.get("replace_indicator"))
    recommended_age = int_value(values.get("recommended_age_months"))
    charge = int_value(values.get("charge_percent"))
    voltage_tenths = int_value(values.get("voltage_tenths"))
    temperature_celsius = int_value(values.get("temperature_celsius"))
    runtime_seconds = timeticks_seconds(values.get("runtime"))
    time_on_battery_seconds = timeticks_seconds(values.get("time_on_battery"))
    nominal_voltage = int_value(values.get("nominal_voltage"))
    battery_life_raw = int_value(values.get("battery_life_raw"))
    last_replace_date = string_value(values.get("last_replace_date"))

    add_metric(
        lines,
        "cyberpower_battery_status",
        battery_status,
    )

    add_metric(
        lines,
        "cyberpower_time_on_battery_seconds",
        time_on_battery_seconds,
    )

    add_metric(
        lines,
        "cyberpower_battery_recommended_age_months",
        recommended_age,
    )

    add_metric(
        lines,
        "cyberpower_battery_charge_percent",
        charge,
    )

    add_metric(
        lines,
        "cyberpower_battery_voltage_volts",
        None if voltage_tenths is None else voltage_tenths / 10.0,
    )

    add_metric(
        lines,
        "cyberpower_battery_temperature_celsius",
        temperature_celsius,
    )

    add_metric(
        lines,
        "cyberpower_battery_runtime_seconds",
        runtime_seconds,
    )

    add_metric(
        lines,
        "cyberpower_battery_replace_indicator",
        replace_indicator,
    )

    add_metric(
        lines,
        "cyberpower_battery_needs_replacing",
        None if replace_indicator is None else int(replace_indicator == 2),
    )

    add_metric(
        lines,
        "cyberpower_battery_nominal_voltage_volts",
        nominal_voltage,
    )

    if battery_life_raw is not None:
        add_metric(
            lines,
            "cyberpower_battery_life_percent",
            battery_life_raw / 100.0,
        )

    add_metric(
        lines,
        "cyberpower_battery_last_replace_date_present",
        int(bool(last_replace_date)),
    )

    if last_replace_date:
        safe_date = escape_label_value(last_replace_date)
        metric_name = "cyberpower_battery_last_replace_date_info"

        append_metric_metadata(lines, metric_name)
        lines.append(f'{metric_name}{{{LABELS},date="{safe_date}"}} 1')

        replacement_datetime = parse_replacement_date(last_replace_date)

        if replacement_datetime:
            now = datetime.now(UTC)

            age_seconds = (now - replacement_datetime).total_seconds()
            age_days = age_seconds / 86400.0
            age_months = age_days / 30.4375

            add_metric(
                lines,
                "cyberpower_battery_last_replace_timestamp_seconds",
                replacement_datetime.timestamp(),
            )

            add_metric(
                lines,
                "cyberpower_battery_age_days",
                f"{age_days:.1f}",
            )

            add_metric(
                lines,
                "cyberpower_battery_age_months",
                f"{age_months:.1f}",
            )

            if recommended_age is not None and recommended_age > 0:
                age_ratio = age_months / recommended_age

                add_metric(
                    lines,
                    "cyberpower_battery_age_ratio",
                    f"{age_ratio:.3f}",
                )

                replacement_due_datetime = add_calendar_months(
                    replacement_datetime,
                    recommended_age,
                )

                if replacement_due_datetime is not None:
                    seconds_until_due = (replacement_due_datetime - now).total_seconds()

                    days_until_due = seconds_until_due / 86400.0
                    days_overdue = max(0.0, -days_until_due)
                    months_remaining = days_until_due / 30.4375

                    add_metric(
                        lines,
                        "cyberpower_battery_replacement_due_timestamp_seconds",
                        replacement_due_datetime.timestamp(),
                    )

                    add_metric(
                        lines,
                        "cyberpower_battery_days_until_replacement_due",
                        f"{days_until_due:.1f}",
                    )

                    add_metric(
                        lines,
                        "cyberpower_battery_days_overdue",
                        f"{days_overdue:.1f}",
                    )

                    add_metric(
                        lines,
                        "cyberpower_battery_months_remaining",
                        f"{months_remaining:.1f}",
                    )

    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    """Serve the Prometheus metrics endpoint."""

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path not in {"/", "/metrics"}:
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

    def log_message(
        self,
        format_string: str,
        *args: object,
    ) -> None:
        return


def main() -> None:
    """Run the CyberPower Prometheus exporter HTTP server."""

    server = ThreadingHTTPServer(
        ("0.0.0.0", PORT),
        Handler,
    )

    print(
        f"Serving CyberPower SNMP metrics on :{PORT}/metrics for {UPS_IP}",
        flush=True,
    )

    server.serve_forever()


if __name__ == "__main__":
    main()
