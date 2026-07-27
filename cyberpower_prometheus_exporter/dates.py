"""Parse and calculate battery replacement dates.

CyberPower cards can report replacement dates in several formats. This module
keeps that device-specific date handling separate from metric rendering.
"""

import calendar
from datetime import UTC, datetime


def parse_replacement_date(date_text: str | None) -> datetime | None:
    """Return a UTC datetime for a supported card-reported date string.

    The UPS reports a date without a time or timezone, so a successful parse is
    anchored at **noon** UTC rather than midnight. Midnight would render as the
    previous calendar day for any consumer west of UTC - a dashboard in US
    Central showed 07/27 as 07/26 - whereas noon keeps the calendar date intact
    for every offset from UTC-11 to UTC+12, and is unaffected by DST.

    The anchor is arbitrary either way, since the card supplies no time. ``None``
    is returned for missing, malformed, or impossible dates.
    """

    if not date_text:
        return None

    # CyberPower firmware and operator-entered values may use either month-first
    # or ISO-style ordering, with slashes or hyphens as separators.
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
            ).replace(hour=12, tzinfo=UTC)
        except ValueError:
            # Try the next supported format. ValueError also covers dates such
            # as February 30 that match a format but cannot exist.
            pass

    return None


def add_calendar_months(
    value: datetime,
    months: int | None,
) -> datetime | None:
    """Shift a datetime by an exact number of calendar months.

    Calendar-month arithmetic is used for replacement due dates because a
    recommendation such as "42 months" is not equivalent to a fixed number of
    seconds. If the original day does not exist in the target month, the result
    is clamped to that month's final valid day.
    """

    if months is None:
        return None

    # Convert the year and month into one zero-based month index, apply the
    # offset, and then convert the result back into a year and month.
    total_months = value.year * 12 + (value.month - 1) + months
    target_year, zero_based_month = divmod(total_months, 12)
    target_month = zero_based_month + 1

    final_day = calendar.monthrange(
        target_year,
        target_month,
    )[1]

    target_day = min(value.day, final_day)

    # datetime.replace() preserves the original time and timezone information.
    return value.replace(
        year=target_year,
        month=target_month,
        day=target_day,
    )
