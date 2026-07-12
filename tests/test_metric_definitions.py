"""Tests for the metric-definition source of truth."""

from cyberpower_prometheus_exporter.metric_definitions import (
    METRIC_DEFINITIONS,
    METRICS_BY_NAME,
    get_metric_definition,
)


def test_metric_names_are_unique() -> None:
    names = [definition.name for definition in METRIC_DEFINITIONS]

    assert len(names) == len(set(names))


def test_metric_lookup_contains_every_definition() -> None:
    assert len(METRICS_BY_NAME) == len(METRIC_DEFINITIONS)


def test_metric_names_use_cyberpower_prefix() -> None:
    for definition in METRIC_DEFINITIONS:
        assert definition.name.startswith("cyberpower_")


def test_metric_definitions_have_help_text() -> None:
    for definition in METRIC_DEFINITIONS:
        assert definition.help.strip()


def test_get_metric_definition_returns_definition() -> None:
    definition = get_metric_definition("cyberpower_battery_charge_percent")

    assert definition.unit == "percent"


def test_get_metric_definition_rejects_unknown_metric() -> None:
    try:
        get_metric_definition("cyberpower_does_not_exist")
    except ValueError as error:
        assert "Undefined Prometheus metric" in str(error)
    else:
        raise AssertionError("Expected ValueError")
