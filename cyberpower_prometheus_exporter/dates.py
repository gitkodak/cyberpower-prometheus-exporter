"""Helpers for parsing and calculating battery replacement dates."""

import calendar
from datetime import UTC, datetime


def parse_replacement_date(date_text: str | None) -> datetime | None:
    """Parse a battery replacement date reported by the UPS."""

    if not date_text:
        return None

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
            ).replace(tzinfo=UTC)
        except ValueError:
            pass

    return None


def add_calendar_months(
    value: datetime,
    months: int | None,
) -> datetime | None:
    """
    Shift a datetime forward or backward by an exact number of calendar months.

    If the original day does not exist in the target month, clamp it to the
    final valid day of that month.
    """

    if months is None:
        return None

    total_months = value.year * 12 + (value.month - 1) + months
    target_year, zero_based_month = divmod(total_months, 12)
    target_month = zero_based_month + 1

    final_day = calendar.monthrange(
        target_year,
        target_month,
    )[1]

    target_day = min(value.day, final_day)

    return value.replace(
        year=target_year,
        month=target_month,
        day=target_day,
    )
