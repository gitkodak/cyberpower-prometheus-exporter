"""Tests for Net-SNMP parsing and Prometheus label escaping."""

from cyberpower_prometheus_exporter.parsing import (
    escape_label_value,
    int_value,
    string_value,
    timeticks_seconds,
)


def test_int_value_parses_typed_integer() -> None:
    assert int_value("INTEGER: 42") == 42


def test_int_value_parses_negative_integer() -> None:
    assert int_value("INTEGER: -7") == -7


def test_int_value_parses_bare_integer() -> None:
    assert int_value("42") == 42


def test_int_value_returns_none_for_none() -> None:
    assert int_value(None) is None


def test_int_value_returns_none_for_null() -> None:
    assert int_value("NULL") is None


def test_int_value_returns_none_when_no_integer_exists() -> None:
    assert int_value("STRING: nothing useful") is None


def test_timeticks_seconds_converts_centiseconds() -> None:
    assert timeticks_seconds("Timeticks: (59700) 0:09:57.00") == 597.0


def test_timeticks_seconds_preserves_fractional_seconds() -> None:
    assert timeticks_seconds("Timeticks: (12345) 0:02:03.45") == 123.45


def test_timeticks_seconds_returns_none_without_parenthesized_value() -> None:
    assert timeticks_seconds("Timeticks: unavailable") is None


def test_timeticks_seconds_returns_none_for_none() -> None:
    assert timeticks_seconds(None) is None


def test_timeticks_seconds_returns_none_for_null() -> None:
    assert timeticks_seconds("NULL") is None


def test_string_value_removes_snmp_prefix_and_quotes() -> None:
    assert string_value('STRING: "05/26/2022"') == "05/26/2022"


def test_string_value_handles_unquoted_string() -> None:
    assert string_value("STRING: PR3000RT2U") == "PR3000RT2U"


def test_string_value_handles_plain_value() -> None:
    assert string_value('"plain value"') == "plain value"


def test_string_value_returns_none_for_none() -> None:
    assert string_value(None) is None


def test_string_value_returns_none_for_null() -> None:
    assert string_value("NULL") is None


def test_escape_label_value_escapes_backslash() -> None:
    assert escape_label_value(r"one\two") == r"one\\two"


def test_escape_label_value_escapes_double_quote() -> None:
    assert escape_label_value('UPS says "replace battery"') == (
        r"UPS says \"replace battery\""
    )


def test_escape_label_value_escapes_newline() -> None:
    assert escape_label_value("first\nsecond") == r"first\nsecond"


def test_escape_label_value_converts_non_string_values() -> None:
    assert escape_label_value(42) == "42"
