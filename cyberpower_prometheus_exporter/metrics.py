"""Build Prometheus exposition text from CyberPower SNMP values.

This module is the application core: it polls the SNMP transport, parses device
values, computes derived battery information, and renders samples. It
intentionally has no knowledge of HTTP request handling.
"""

from datetime import UTC, datetime

from cyberpower_prometheus_exporter.config import CONFIG
from cyberpower_prometheus_exporter.dates import (
    add_calendar_months,
    parse_replacement_date,
)
from cyberpower_prometheus_exporter.metric_definitions import (
    get_metric_definition,
)
from cyberpower_prometheus_exporter.parsing import (
    escape_label_value,
    int_value,
    string_value,
    timeticks_seconds,
)
from cyberpower_prometheus_exporter.snmp import OIDS, run_snmpget


def build_metric_labels() -> str:
    """Render the configured instance labels for Prometheus samples.

    Configuration values are escaped here rather than when they are loaded so
    ``ExporterConfig`` remains independent of Prometheus text formatting.
    """

    ups_name = escape_label_value(CONFIG.ups_name)
    source_label = escape_label_value(CONFIG.source_label)

    return f'ups="{ups_name}",source="{source_label}"'


def append_metric_metadata(
    lines: list[str],
    name: str,
) -> None:
    """Append HELP and TYPE lines for a declared metric.

    Looking up every name here ensures the runtime cannot emit a metric that is
    missing from the generated documentation.
    """

    definition = get_metric_definition(name)

    lines.append(f"# HELP {name} {definition.help}")
    lines.append(f"# TYPE {name} {definition.metric_type}")


def add_metric(
    lines: list[str],
    name: str,
    value: object | None,
    labels: str | None = None,
) -> None:
    """Append one metric sample and its HELP/TYPE metadata.

    ``None`` represents an unavailable SNMP value and is omitted rather than
    exposed as a misleading numeric zero.
    """

    if value is None:
        return

    if labels is None:
        labels = build_metric_labels()

    append_metric_metadata(lines, name)
    lines.append(f"{name}{{{labels}}} {value}")


def build_metrics() -> str:
    """Poll the UPS and return a complete Prometheus text response."""

    _return_code, values, stderr, duration = run_snmpget()
    lines: list[str] = []
    labels = build_metric_labels()

    expected_values = len(OIDS)
    returned_values = len(values)

    # Preserve the original success contract: any decoded value makes the
    # scrape useful. Separate completeness metrics expose partial responses
    # without silently changing existing dashboards or alert expressions.
    success = int(bool(values))
    complete = int(returned_values == expected_values)

    add_metric(
        lines,
        "cyberpower_scrape_success",
        success,
    )

    add_metric(
        lines,
        "cyberpower_scrape_complete",
        complete,
    )

    add_metric(
        lines,
        "cyberpower_scrape_values_expected",
        expected_values,
    )

    add_metric(
        lines,
        "cyberpower_scrape_values_returned",
        returned_values,
    )

    add_metric(
        lines,
        "cyberpower_scrape_duration_seconds",
        f"{duration:.3f}",
    )

    if not values:
        # Prometheus label values must be escaped before stderr can be attached
        # to the informational failure metric.
        escaped_error = escape_label_value(stderr)
        metric_name = "cyberpower_scrape_error_info"

        append_metric_metadata(lines, metric_name)
        lines.append(f'{metric_name}{{{labels},error="{escaped_error}"}} 1')

        return "\n".join(lines) + "\n"

    # Convert raw Net-SNMP strings into typed values once, then use these local
    # values for both direct and derived metrics.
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
    self_test_result = int_value(values.get("self_test_result"))
    self_test_date = string_value(values.get("self_test_date"))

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
        # CyberPower reports this OID in tenths of a volt.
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
        "cyberpower_battery_self_test_result",
        self_test_result,
    )

    # 4 means the card has no recent test to report, which is neither a pass
    # nor a failure, so it is omitted rather than counted as a failed test.
    add_metric(
        lines,
        "cyberpower_battery_self_test_passed",
        None if self_test_result is None or self_test_result == 4 else int(self_test_result == 1),
    )

    # The card uses the same date format here as for the replacement date.
    self_test_datetime = parse_replacement_date(self_test_date)

    add_metric(
        lines,
        "cyberpower_battery_self_test_timestamp_seconds",
        None if self_test_datetime is None else self_test_datetime.timestamp(),
    )

    add_metric(
        lines,
        "cyberpower_battery_nominal_voltage_volts",
        nominal_voltage,
    )

    if battery_life_raw is not None:
        # The exporter currently interprets this raw value as hundredths of a
        # percent, unlike charge_percent, which is already a whole percentage.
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

    # Stays None unless a usable replacement date yields a due date, so the
    # combined recommendation below can tell "not overdue" from "unknown".
    replacement_overdue = None

    if last_replace_date:
        safe_date = escape_label_value(last_replace_date)
        metric_name = "cyberpower_battery_last_replace_date_info"

        append_metric_metadata(lines, metric_name)
        lines.append(f'{metric_name}{{{labels},date="{safe_date}"}} 1')

        # Preserve the original text as an info metric even when it cannot be
        # parsed. Derived age metrics require a supported date format.
        replacement_datetime = parse_replacement_date(last_replace_date)

        if replacement_datetime:
            now = datetime.now(UTC)

            age_seconds = (now - replacement_datetime).total_seconds()
            age_days = age_seconds / 86400.0

            # 30.4375 is 365.25 / 12: an average Gregorian month used for
            # human-friendly age and ratio metrics. Exact due dates below still
            # use calendar-month arithmetic.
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

                # Replacement recommendations are expressed in calendar
                # months, so calculate the due date without approximating every
                # month as the same number of seconds.
                replacement_due_datetime = add_calendar_months(
                    replacement_datetime,
                    recommended_age,
                )

                if replacement_due_datetime is not None:
                    seconds_until_due = (replacement_due_datetime - now).total_seconds()

                    days_until_due = seconds_until_due / 86400.0
                    days_overdue = max(0.0, -days_until_due)
                    replacement_overdue = days_until_due <= 0.0

                    # This value is intentionally approximate for display and
                    # alerting; the due timestamp above remains exact.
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

    # Either signal is sufficient on its own. The UPS's own verdict comes from
    # its battery test and ignores age entirely, while the due date is purely
    # calendar arithmetic and ignores measured health, so a battery can fail
    # one check while passing the other.
    needs_replacing = None if replace_indicator is None else replace_indicator == 2

    if needs_replacing is None and replacement_overdue is None:
        replacement_recommended = None
    else:
        replacement_recommended = int(bool(needs_replacing) or bool(replacement_overdue))

    add_metric(
        lines,
        "cyberpower_battery_replacement_recommended",
        replacement_recommended,
    )

    # A final newline follows Prometheus text exposition conventions and makes
    # command-line inspection easier to read.
    return "\n".join(lines) + "\n"
