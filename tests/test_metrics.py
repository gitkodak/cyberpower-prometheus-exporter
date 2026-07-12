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
