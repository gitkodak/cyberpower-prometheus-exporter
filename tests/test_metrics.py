"""Tests for Prometheus metric construction without real SNMP calls."""

from cyberpower_prometheus_exporter import metrics
from cyberpower_prometheus_exporter.config import ExporterConfig


def test_build_metric_labels_uses_configured_values(
    monkeypatch,
) -> None:
    config = ExporterConfig(
        ups_ip="ups.example.test",
        community="monitoring",
        port=9120,
        ups_name="server-room-ups",
        source_label="rmcard305_snmp",
    )
    monkeypatch.setattr(metrics, "CONFIG", config)

    assert metrics.build_metric_labels() == ('ups="server-room-ups",source="rmcard305_snmp"')


def test_build_metric_labels_escapes_prometheus_values(
    monkeypatch,
) -> None:
    config = ExporterConfig(
        ups_ip="ups.example.test",
        community="monitoring",
        port=9120,
        ups_name='rack "A"\nUPS',
        source_label=r"card\primary",
    )
    monkeypatch.setattr(metrics, "CONFIG", config)

    assert metrics.build_metric_labels() == (r'ups="rack \"A\"\nUPS",source="card\\primary"')


def test_add_metric_appends_metadata_and_value() -> None:
    lines: list[str] = []

    metrics.add_metric(
        lines,
        "cyberpower_battery_charge_percent",
        87,
    )

    assert lines == [
        ("# HELP cyberpower_battery_charge_percent Battery charge percentage."),
        "# TYPE cyberpower_battery_charge_percent gauge",
        ('cyberpower_battery_charge_percent{ups="PR3000RT2U",source="rmcard205_snmp"} 87'),
    ]


def test_add_metric_skips_none_value() -> None:
    lines: list[str] = []

    metrics.add_metric(
        lines,
        "cyberpower_battery_charge_percent",
        None,
    )

    assert lines == []


def test_add_metric_supports_custom_labels() -> None:
    lines: list[str] = []

    metrics.add_metric(
        lines,
        "cyberpower_battery_charge_percent",
        92,
        labels='ups="test-ups"',
    )

    assert lines[-1] == ('cyberpower_battery_charge_percent{ups="test-ups"} 92')


def test_build_metrics_reports_failed_scrape(
    monkeypatch,
) -> None:
    def fake_run_snmpget() -> tuple[int, dict[str, str], str, float]:
        return (
            1,
            {},
            'Timeout: "no response"\nsecond line',
            2.3456,
        )

    monkeypatch.setattr(
        metrics,
        "run_snmpget",
        fake_run_snmpget,
    )

    output = metrics.build_metrics()

    assert ('cyberpower_scrape_success{ups="PR3000RT2U",source="rmcard205_snmp"} 0') in output

    assert ('cyberpower_scrape_complete{ups="PR3000RT2U",source="rmcard205_snmp"} 0') in output

    assert (
        "cyberpower_scrape_values_expected"
        f'{{ups="PR3000RT2U",source="rmcard205_snmp"}} {len(metrics.OIDS)}'
    ) in output

    assert (
        'cyberpower_scrape_values_returned{ups="PR3000RT2U",source="rmcard205_snmp"} 0'
    ) in output

    assert (
        'cyberpower_scrape_duration_seconds{ups="PR3000RT2U",source="rmcard205_snmp"} 2.346'
    ) in output

    assert (
        "cyberpower_scrape_error_info"
        '{ups="PR3000RT2U",source="rmcard205_snmp",'
        'error="Timeout: \\"no response\\"\\nsecond line"} 1'
    ) in output

    assert output.endswith("\n")


def test_build_metrics_uses_configured_labels(
    monkeypatch,
) -> None:
    config = ExporterConfig(
        ups_ip="ups.example.test",
        community="monitoring",
        port=9120,
        ups_name="server-room-ups",
        source_label="rmcard305_snmp",
    )

    def fake_run_snmpget() -> tuple[int, dict[str, str], str, float]:
        return (
            0,
            {
                "battery_status": "INTEGER: 2",
                "last_replace_date": "NULL",
            },
            "",
            0.125,
        )

    monkeypatch.setattr(metrics, "CONFIG", config)
    monkeypatch.setattr(metrics, "run_snmpget", fake_run_snmpget)

    output = metrics.build_metrics()

    assert ('cyberpower_battery_status{ups="server-room-ups",source="rmcard305_snmp"} 2') in output


def test_build_metrics_reports_partial_scrape(
    monkeypatch,
) -> None:
    returned_values = {
        "battery_status": "INTEGER: 2",
        "charge_percent": "INTEGER: 97",
        "voltage_tenths": "INTEGER: 542",
        "runtime": "Timeticks: (59700) 0:09:57.00",
        "last_replace_date": "NULL",
    }

    def fake_run_snmpget() -> tuple[int, dict[str, str], str, float]:
        return (0, returned_values, "", 0.125)

    monkeypatch.setattr(metrics, "run_snmpget", fake_run_snmpget)

    output = metrics.build_metrics()

    assert ('cyberpower_scrape_success{ups="PR3000RT2U",source="rmcard205_snmp"} 1') in output

    assert ('cyberpower_scrape_complete{ups="PR3000RT2U",source="rmcard205_snmp"} 0') in output

    assert (
        "cyberpower_scrape_values_expected"
        f'{{ups="PR3000RT2U",source="rmcard205_snmp"}} {len(metrics.OIDS)}'
    ) in output

    assert (
        "cyberpower_scrape_values_returned"
        f'{{ups="PR3000RT2U",source="rmcard205_snmp"}} {len(returned_values)}'
    ) in output

    assert ('cyberpower_battery_status{ups="PR3000RT2U",source="rmcard205_snmp"} 2') in output

    assert (
        'cyberpower_battery_charge_percent{ups="PR3000RT2U",source="rmcard205_snmp"} 97'
    ) in output

    assert (
        'cyberpower_battery_voltage_volts{ups="PR3000RT2U",source="rmcard205_snmp"} 54.2'
    ) in output

    assert (
        'cyberpower_battery_runtime_seconds{ups="PR3000RT2U",source="rmcard205_snmp"} 597.0'
    ) in output

    assert (
        'cyberpower_battery_last_replace_date_present{ups="PR3000RT2U",source="rmcard205_snmp"} 0'
    ) in output

    assert "cyberpower_scrape_error_info" not in output
    assert output.endswith("\n")


def test_build_metrics_reports_complete_scrape(
    monkeypatch,
) -> None:
    returned_values = {name: "NULL" for name in metrics.OIDS.values()}
    returned_values["battery_status"] = "INTEGER: 2"

    def fake_run_snmpget() -> tuple[int, dict[str, str], str, float]:
        return (0, returned_values, "", 0.125)

    monkeypatch.setattr(metrics, "run_snmpget", fake_run_snmpget)

    output = metrics.build_metrics()

    assert ('cyberpower_scrape_success{ups="PR3000RT2U",source="rmcard205_snmp"} 1') in output

    assert ('cyberpower_scrape_complete{ups="PR3000RT2U",source="rmcard205_snmp"} 1') in output

    assert (
        "cyberpower_scrape_values_expected"
        f'{{ups="PR3000RT2U",source="rmcard205_snmp"}} {len(metrics.OIDS)}'
    ) in output

    assert (
        "cyberpower_scrape_values_returned"
        f'{{ups="PR3000RT2U",source="rmcard205_snmp"}} {len(metrics.OIDS)}'
    ) in output

    assert "cyberpower_scrape_error_info" not in output
    assert output.endswith("\n")


def _scrape_with(monkeypatch, **overrides: str) -> str:
    """Build metrics from a fully-NULL scrape with selected fields set."""
    returned_values = {name: "NULL" for name in metrics.OIDS.values()}
    returned_values.update(overrides)

    def fake_run_snmpget() -> tuple[int, dict[str, str], str, float]:
        return (0, returned_values, "", 0.125)

    monkeypatch.setattr(metrics, "run_snmpget", fake_run_snmpget)
    return metrics.build_metrics()


LABELS = '{ups="PR3000RT2U",source="rmcard205_snmp"}'


def test_replacement_recommended_when_ups_reports_replace(
    monkeypatch,
) -> None:
    # No usable date, so the UPS's own verdict is the only signal.
    output = _scrape_with(monkeypatch, replace_indicator="INTEGER: 2")

    assert f"cyberpower_battery_replacement_recommended{LABELS} 1" in output


def test_replacement_recommended_when_past_due_despite_healthy_indicator(
    monkeypatch,
) -> None:
    # The UPS is satisfied with the battery, but it aged out years ago. The
    # indicator alone would miss this entirely.
    output = _scrape_with(
        monkeypatch,
        replace_indicator="INTEGER: 1",
        last_replace_date='STRING: "01/01/2015"',
        recommended_age_months="INTEGER: 42",
    )

    assert f"cyberpower_battery_replacement_recommended{LABELS} 1" in output
    assert f"cyberpower_battery_needs_replacing{LABELS} 0" in output


def test_replacement_not_recommended_when_healthy_and_within_life(
    monkeypatch,
) -> None:
    output = _scrape_with(
        monkeypatch,
        replace_indicator="INTEGER: 1",
        last_replace_date='STRING: "01/01/2200"',
        recommended_age_months="INTEGER: 42",
    )

    assert f"cyberpower_battery_replacement_recommended{LABELS} 0" in output


def test_replacement_recommendation_omitted_when_nothing_is_known(
    monkeypatch,
) -> None:
    # Neither signal available: emit nothing rather than a misleading 0.
    output = _scrape_with(monkeypatch)

    assert "cyberpower_battery_replacement_recommended" not in output


def test_self_test_metrics_reported_after_a_passed_test(
    monkeypatch,
) -> None:
    output = _scrape_with(
        monkeypatch,
        self_test_result="INTEGER: 1",
        self_test_date='STRING: "07/27/2026"',
    )

    assert f"cyberpower_battery_self_test_result{LABELS} 1" in output
    assert f"cyberpower_battery_self_test_passed{LABELS} 1" in output
    # 2026-07-27T12:00:00Z - dates are anchored at noon UTC, see dates.py
    assert f"cyberpower_battery_self_test_timestamp_seconds{LABELS} 1785153600" in output


def test_self_test_passed_omitted_when_no_recent_test(
    monkeypatch,
) -> None:
    # 4 means the card has no recent test to report. That is not a failure, so
    # the pass/fail metric must be absent rather than 0.
    output = _scrape_with(monkeypatch, self_test_result="INTEGER: 4")

    assert f"cyberpower_battery_self_test_result{LABELS} 4" in output
    assert "cyberpower_battery_self_test_passed" not in output
    assert "cyberpower_battery_self_test_timestamp_seconds" not in output


def test_self_test_passed_is_zero_for_an_observed_failure(
    monkeypatch,
) -> None:
    output = _scrape_with(monkeypatch, self_test_result="INTEGER: 2")

    assert f"cyberpower_battery_self_test_passed{LABELS} 0" in output
