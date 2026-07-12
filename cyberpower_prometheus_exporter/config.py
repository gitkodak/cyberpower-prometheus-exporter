"""Load and validate exporter configuration from environment variables.

Keeping environment access in one module gives the rest of the package a
stable, typed configuration object. It also provides one place to add future
settings and validation without spreading ``os.environ`` calls across runtime
modules.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_UPS_IP = "192.168.0.111"
DEFAULT_COMMUNITY = "public"
DEFAULT_PORT = 9120
DEFAULT_UPS_NAME = "PR3000RT2U"
DEFAULT_SOURCE_LABEL = "rmcard205_snmp"


@dataclass(frozen=True)
class ExporterConfig:
    """Runtime settings required by the HTTP, SNMP, and metric boundaries."""

    ups_ip: str
    community: str
    port: int
    ups_name: str = DEFAULT_UPS_NAME
    source_label: str = DEFAULT_SOURCE_LABEL

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "ExporterConfig":
        """Create configuration from an environment-style mapping.

        Args:
            environ: Mapping to read instead of the process environment. This
                is primarily useful for deterministic tests.

        Returns:
            A validated exporter configuration.

        Raises:
            ValueError: If a configured value is empty, not an integer where
                required, or outside its supported range.
        """

        values = os.environ if environ is None else environ

        ups_ip = values.get("UPS_IP", DEFAULT_UPS_IP)
        community = values.get("COMMUNITY", DEFAULT_COMMUNITY)
        port_text = values.get("PORT", str(DEFAULT_PORT))
        ups_name = values.get("UPS_NAME", DEFAULT_UPS_NAME)
        source_label = values.get("SOURCE_LABEL", DEFAULT_SOURCE_LABEL)

        if not ups_ip.strip():
            raise ValueError("UPS_IP must not be empty")

        if not community.strip():
            raise ValueError("COMMUNITY must not be empty")

        if not ups_name.strip():
            raise ValueError("UPS_NAME must not be empty")

        if not source_label.strip():
            raise ValueError("SOURCE_LABEL must not be empty")

        try:
            port = int(port_text)
        except ValueError as error:
            raise ValueError("PORT must be an integer") from error

        if not 1 <= port <= 65535:
            raise ValueError("PORT must be between 1 and 65535")

        return cls(
            ups_ip=ups_ip,
            community=community,
            port=port,
            ups_name=ups_name,
            source_label=source_label,
        )


# Configuration remains fixed for the lifetime of the process, matching the
# previous behavior where each runtime module read its environment at import.
CONFIG = ExporterConfig.from_environment()
