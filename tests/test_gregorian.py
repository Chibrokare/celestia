"""Tests of celestia.calendar.gregorian.

Reference: Python's ``datetime.date.toordinal`` (proleptic Gregorian, pure
arithmetic, no clock read); 1970-01-01 has ordinal 719 163.
"""

from datetime import date

import pytest

from celestia.calendar.gregorian import (
    CivilDate,
    civil_from_days,
    days_from_civil,
    days_in_month,
    is_leap_year,
)

ORDINAL_1970_01_01 = 719_163


@pytest.mark.parametrize(
    ("year", "expected"),
    [(1900, False), (1972, True), (2000, True), (2023, False), (2024, True), (2100, False)],
)
def test_is_leap_year(year: int, expected: bool) -> None:
    assert is_leap_year(year) is expected


def test_epoch() -> None:
    assert days_from_civil(1970, 1, 1) == 0
    assert civil_from_days(0) == CivilDate(1970, 1, 1)


def test_against_datetime_every_day_1600_2400() -> None:
    start = date(1600, 1, 1).toordinal()
    end = date(2400, 12, 31).toordinal()
    for ordinal in range(start, end + 1):
        d = date.fromordinal(ordinal)
        days = ordinal - ORDINAL_1970_01_01
        assert days_from_civil(d.year, d.month, d.day) == days
        assert civil_from_days(days) == CivilDate(d.year, d.month, d.day)


@pytest.mark.parametrize(("year", "month", "day"), [(2023, 2, 29), (2024, 4, 31), (2024, 1, 0)])
def test_invalid_date(year: int, month: int, day: int) -> None:
    with pytest.raises(ValueError, match="day out of range"):
        days_from_civil(year, month, day)


@pytest.mark.parametrize("month", [0, 13])
def test_invalid_month(month: int) -> None:
    with pytest.raises(ValueError, match="month out of range"):
        days_in_month(2024, month)
