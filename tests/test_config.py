"""Tests for centralized environment configuration."""

import pytest

from cyberpower_prometheus_exporter.config import (
    DEFAULT_COMMUNITY,
    DEFAULT_PORT,
    DEFAULT_SOURCE_LABEL,
    DEFAULT_UPS_IP,
    DEFAULT_UPS_NAME,
    ExporterConfig,
)


def test_config_uses_documented_defaults() -> None:
    config = ExporterConfig.from_environment({})

    assert config == ExporterConfig(
        ups_ip=DEFAULT_UPS_IP,
        community=DEFAULT_COMMUNITY,
        port=DEFAULT_PORT,
        ups_name=DEFAULT_UPS_NAME,
        source_label=DEFAULT_SOURCE_LABEL,
    )


def test_config_reads_environment_overrides() -> None:
    config = ExporterConfig.from_environment(
        {
            "UPS_IP": "ups.example.test",
            "COMMUNITY": "monitoring",
            "PORT": "19120",
            "UPS_NAME": "server-room-ups",
            "SOURCE_LABEL": "rmcard305_snmp",
        }
    )

    assert config == ExporterConfig(
        ups_ip="ups.example.test",
        community="monitoring",
        port=19120,
        ups_name="server-room-ups",
        source_label="rmcard305_snmp",
    )


@pytest.mark.parametrize(
    ("environ", "message"),
    [
        ({"UPS_IP": ""}, "UPS_IP must not be empty"),
        ({"COMMUNITY": "  "}, "COMMUNITY must not be empty"),
        ({"UPS_NAME": ""}, "UPS_NAME must not be empty"),
        ({"SOURCE_LABEL": "\t"}, "SOURCE_LABEL must not be empty"),
        ({"PORT": "not-a-number"}, "PORT must be an integer"),
        ({"PORT": "0"}, "PORT must be between 1 and 65535"),
        ({"PORT": "65536"}, "PORT must be between 1 and 65535"),
    ],
)
def test_config_rejects_invalid_values(
    environ: dict[str, str],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        ExporterConfig.from_environment(environ)
