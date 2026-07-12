"""Helpers for parsing Net-SNMP output and Prometheus label values."""

import re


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


def escape_label_value(value: object) -> str:
    """Escape a value for use in a Prometheus label."""

    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
