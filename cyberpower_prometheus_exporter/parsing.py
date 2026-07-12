"""Parse Net-SNMP values and escape Prometheus label text.

``snmpget`` returns typed text such as ``INTEGER: 42`` and
``Timeticks: (12345) ...``. These helpers convert that command-line format into
values the metric builder can use.
"""

import re


def int_value(raw: str | None) -> int | None:
    """Extract the first signed integer from a Net-SNMP value."""

    if raw is None or raw == "NULL":
        return None

    # Prefer a number following Net-SNMP's type separator. This avoids choosing
    # an unrelated number that might appear earlier in a more complex value.
    match = re.search(r":\s*(-?\d+)", raw)

    if match:
        return int(match.group(1))

    # Also accept untyped values so the parser remains useful with simplified
    # command output and test fixtures.
    match = re.search(r"(-?\d+)", raw)

    if match:
        return int(match.group(1))

    return None


def timeticks_seconds(raw: str | None) -> float | None:
    """Convert Net-SNMP TimeTicks from centiseconds to seconds."""

    if raw is None or raw == "NULL":
        return None

    # The authoritative raw tick count appears in parentheses. Parsing it is
    # more reliable than interpreting Net-SNMP's human-readable duration text.
    match = re.search(r"\((\d+)\)", raw)

    if not match:
        return None

    centiseconds = int(match.group(1))
    return centiseconds / 100.0


def string_value(raw: str | None) -> str | None:
    """Remove Net-SNMP's optional ``STRING:`` prefix and outer quotes."""

    if raw is None or raw == "NULL":
        return None

    if raw.startswith("STRING:"):
        raw = raw.split(":", 1)[1].strip()

    return raw.strip().strip('"')


def escape_label_value(value: object) -> str:
    """Escape a value for use inside a Prometheus label string."""

    # Escape backslashes first so the backslashes introduced for quotes and
    # newlines are not escaped a second time.
    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
