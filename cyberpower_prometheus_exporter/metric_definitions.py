"""Define the Prometheus metrics exposed by the exporter.

This module is the single source of truth for metric names, HELP text, types,
units, and documentation categories. Runtime exposition and the generated
metric reference both consume these definitions.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricDefinition:
    """Describe one metric for exposition and generated documentation."""

    name: str
    help: str
    metric_type: str = "gauge"
    unit: str | None = None
    category: str = "General"


# A tuple preserves the declared order and prevents accidental mutation.
METRIC_DEFINITIONS = (
    MetricDefinition(
        name="cyberpower_scrape_success",
        help="Whether the CyberPower SNMP scrape returned values.",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_scrape_complete",
        help="Whether the CyberPower SNMP scrape returned all expected OID values.",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_scrape_values_expected",
        help="Number of CyberPower OID values expected from each SNMP scrape.",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_scrape_values_returned",
        help="Number of CyberPower OID values returned by the SNMP scrape.",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_scrape_duration_seconds",
        help="CyberPower SNMP scrape duration in seconds.",
        unit="seconds",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_scrape_error_info",
        help="CyberPower SNMP scrape error information.",
        category="Exporter",
    ),
    MetricDefinition(
        name="cyberpower_battery_status",
        help=("CyberPower battery status: 1 unknown, 2 normal, 3 low, 4 not present."),
        category="Battery status",
    ),
    MetricDefinition(
        name="cyberpower_time_on_battery_seconds",
        help="Time the UPS has been on battery, in seconds.",
        unit="seconds",
        category="Battery status",
    ),
    MetricDefinition(
        name="cyberpower_battery_recommended_age_months",
        help="CyberPower recommended battery replacement age in months.",
        unit="months",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_charge_percent",
        help="Battery charge percentage.",
        unit="percent",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_voltage_volts",
        help="Battery voltage in volts.",
        unit="volts",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_temperature_celsius",
        help="Battery temperature in Celsius.",
        unit="degrees Celsius",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_runtime_seconds",
        help="Estimated battery runtime remaining in seconds.",
        unit="seconds",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_replace_indicator",
        help=("Raw CyberPower replace-battery indicator: 1 OK, 2 replace battery."),
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_needs_replacing",
        help="Whether CyberPower reports that the battery needs replacing.",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_replacement_recommended",
        help=(
            "Whether the battery should be replaced for any reason: the UPS "
            "reports it needs replacing, or it is past its recommended "
            "replacement date. Covers both failure modes in a single value."
        ),
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_self_test_result",
        help=(
            "Raw CyberPower battery self-test result. 1 is a passed test and 4 "
            "is no recent test; both were observed directly. Other values exist "
            "in the firmware but have not been seen, so they are not mapped."
        ),
        category="Battery self-test",
    ),
    MetricDefinition(
        name="cyberpower_battery_self_test_passed",
        help=(
            "Whether the last battery self-test passed. Absent when the card "
            "reports no recent test rather than a pass or a failure."
        ),
        category="Battery self-test",
    ),
    MetricDefinition(
        name="cyberpower_battery_self_test_timestamp_seconds",
        help="Date of the last battery self-test as a Unix timestamp in seconds.",
        unit="Unix seconds",
        category="Battery self-test",
    ),
    MetricDefinition(
        name="cyberpower_battery_nominal_voltage_volts",
        help="Nominal battery voltage in volts.",
        unit="volts",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_life_percent",
        help="Battery life percentage if reported by the UPS card.",
        unit="percent",
        category="Battery telemetry",
    ),
    MetricDefinition(
        name="cyberpower_battery_last_replace_date_present",
        help="Whether the UPS card reports a battery replacement date.",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_last_replace_date_info",
        help="Battery replacement date reported by the UPS card.",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_last_replace_timestamp_seconds",
        help="Battery replacement date as a Unix timestamp in seconds.",
        unit="Unix seconds",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_age_days",
        help="Computed battery age in days from the reported replacement date.",
        unit="days",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_age_months",
        help=(
            "Computed battery age in average Gregorian months from the reported replacement date."
        ),
        unit="months",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_age_ratio",
        help=(
            "Battery age divided by the recommended replacement age; 1.0 means replacement is due."
        ),
        unit="ratio",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_replacement_due_timestamp_seconds",
        help=("Recommended battery replacement due date as a Unix timestamp in seconds."),
        unit="Unix seconds",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_days_until_replacement_due",
        help=("Signed days until recommended battery replacement; negative means overdue."),
        unit="days",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_days_overdue",
        help=("Days past the recommended battery replacement date; zero when not overdue."),
        unit="days",
        category="Battery replacement",
    ),
    MetricDefinition(
        name="cyberpower_battery_months_remaining",
        help=(
            "Signed approximate months until recommended battery replacement; "
            "negative means overdue."
        ),
        unit="months",
        category="Battery replacement",
    ),
)


# Build the lookup once so metric rendering can validate names efficiently.
METRICS_BY_NAME = {definition.name: definition for definition in METRIC_DEFINITIONS}


def get_metric_definition(name: str) -> MetricDefinition:
    """Return a metric definition or reject an undeclared metric name.

    Requiring every emitted metric to be declared keeps HELP/TYPE output and
    generated documentation from silently drifting out of sync.
    """

    try:
        return METRICS_BY_NAME[name]
    except KeyError as error:
        raise ValueError(f"Undefined Prometheus metric: {name}") from error
