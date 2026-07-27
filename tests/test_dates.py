"""Tests for replacement-date parsing and calendar-month arithmetic."""

from datetime import UTC, datetime

import pytest

from cyberpower_prometheus_exporter.dates import (
    add_calendar_months,
    parse_replacement_date,
)


@pytest.mark.parametrize(
    ("date_text", "expected"),
    [
        ("05/26/2022", datetime(2022, 5, 26, 12, tzinfo=UTC)),
        ("05-26-2022", datetime(2022, 5, 26, 12, tzinfo=UTC)),
        ("2022-05-26", datetime(2022, 5, 26, 12, tzinfo=UTC)),
        ("2022/05/26", datetime(2022, 5, 26, 12, tzinfo=UTC)),
    ],
)
def test_parse_replacement_date_accepts_supported_formats(
    date_text: str,
    expected: datetime,
) -> None:
    assert parse_replacement_date(date_text) == expected


def test_parse_replacement_date_returns_none_for_empty_value() -> None:
    assert parse_replacement_date("") is None


def test_parse_replacement_date_returns_none_for_none() -> None:
    assert parse_replacement_date(None) is None


def test_parse_replacement_date_returns_none_for_invalid_date() -> None:
    assert parse_replacement_date("not-a-date") is None


def test_parse_replacement_date_rejects_impossible_date() -> None:
    assert parse_replacement_date("02/30/2022") is None


def test_add_calendar_months_adds_months_without_changing_day() -> None:
    original = datetime(2022, 5, 26, tzinfo=UTC)

    assert add_calendar_months(original, 42) == datetime(
        2025,
        11,
        26,
        tzinfo=UTC,
    )


def test_add_calendar_months_crosses_year_boundary() -> None:
    original = datetime(2025, 11, 15, tzinfo=UTC)

    assert add_calendar_months(original, 3) == datetime(
        2026,
        2,
        15,
        tzinfo=UTC,
    )


def test_add_calendar_months_clamps_to_last_day_of_non_leap_february() -> None:
    original = datetime(2023, 1, 31, tzinfo=UTC)

    assert add_calendar_months(original, 1) == datetime(
        2023,
        2,
        28,
        tzinfo=UTC,
    )


def test_add_calendar_months_clamps_to_last_day_of_leap_february() -> None:
    original = datetime(2024, 1, 31, tzinfo=UTC)

    assert add_calendar_months(original, 1) == datetime(
        2024,
        2,
        29,
        tzinfo=UTC,
    )


def test_add_calendar_months_preserves_time_and_timezone() -> None:
    original = datetime(
        2024,
        1,
        31,
        14,
        25,
        30,
        tzinfo=UTC,
    )

    assert add_calendar_months(original, 1) == datetime(
        2024,
        2,
        29,
        14,
        25,
        30,
        tzinfo=UTC,
    )


def test_add_calendar_months_supports_zero_months() -> None:
    original = datetime(2024, 6, 15, tzinfo=UTC)

    assert add_calendar_months(original, 0) == original


def test_add_calendar_months_supports_negative_months() -> None:
    original = datetime(2024, 3, 31, tzinfo=UTC)

    assert add_calendar_months(original, -1) == datetime(
        2024,
        2,
        29,
        tzinfo=UTC,
    )


def test_add_calendar_months_returns_none_when_months_is_none() -> None:
    original = datetime(2024, 6, 15, tzinfo=UTC)

    assert add_calendar_months(original, None) is None


def test_parse_replacement_date_anchors_at_noon_utc() -> None:
    """Guard the timezone fix.

    The card reports a date with no time. Anchoring at midnight UTC made
    consumers west of UTC render the previous calendar day, so the anchor is
    deliberately noon. Changing it back would silently shift every displayed
    date by a day for US viewers.
    """

    parsed = parse_replacement_date("07/27/2026")

    assert parsed == datetime(2026, 7, 27, 12, tzinfo=UTC)
    assert parsed.hour == 12
