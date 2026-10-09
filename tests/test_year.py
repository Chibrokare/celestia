"""Tests of celestia.calendar.year.

References: proleptic Gregorian arithmetic of Python ``datetime`` (no clock
read); IERS leap second of 2016-12-31; CONTEXT.md §5.2 (offset bounds).
"""

from datetime import UTC, datetime, timedelta

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_calendar, utc_from_posix_ns
from celestia.calendar.year import (
    LocalTime,
    format_offset,
    local_time,
    validate_offset,
    year_progress,
)

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
SECONDS_2016 = 366 * 86_400 + 1  # leap year + leap second of 2016-12-31


@pytest.mark.parametrize("offset", [-720, -570, 0, 180, 345, 840])
@pytest.mark.parametrize(
    "instant",
    [
        (1999, 12, 31, 23, 30, 0),
        (2024, 2, 29, 12, 0, 0),
        (2026, 10, 9, 21, 15, 7),
        (2100, 3, 1, 0, 0, 0),
    ],
)
def test_against_datetime(offset: int, instant: tuple[int, int, int, int, int, int]) -> None:
    year, month, day, hour, minute, second = instant
    utc = utc_from_calendar(year, month, day, hour, minute, second, 123_456_789)
    reference = datetime(year, month, day, hour, minute, second, tzinfo=UTC) + timedelta(
        minutes=offset
    )
    local = local_time(utc, offset)
    assert (local.year, local.month, local.day) == (reference.year, reference.month, reference.day)
    assert (local.hour, local.minute, local.second) == (
        reference.hour,
        reference.minute,
        reference.second,
    )
    assert local.nanosecond == 123_456_789
    assert local.weekday == (reference.weekday() + 1) % 7
    assert local.day_of_year == reference.timetuple().tm_yday


def test_leap_second_labels() -> None:
    utc = utc_from_calendar(2016, 12, 31, 23, 59, 60, 250_000_000)
    assert local_time(utc, 0)[:7] == (2016, 12, 31, 23, 59, 60, 250_000_000)
    assert local_time(utc, 180)[:7] == (2017, 1, 1, 2, 59, 60, 250_000_000)
    assert local_time(utc, -570)[:7] == (2016, 12, 31, 14, 29, 60, 250_000_000)


def test_year_fields() -> None:
    local = local_time(utc_from_calendar(2024, 12, 31, 12, 0, 0), 0)
    assert local == LocalTime(2024, 12, 31, 12, 0, 0, 0, 2, 366, 366, True, 0)


def test_year_progress_exact() -> None:
    assert year_progress(utc_from_calendar(2026, 1, 1, 0, 0, 0), 0) == 0.0
    half = utc_from_calendar(2026, 7, 2, 12, 0, 0)  # 182.5 days of 365
    assert year_progress(half, 0) == pytest.approx(182.5 / 365, abs=1e-15)
    # 2016 has a leap second: the year lasts SECONDS_2016 SI seconds.
    last = utc_from_calendar(2016, 12, 31, 23, 59, 60)
    assert year_progress(last, 0) == pytest.approx((SECONDS_2016 - 1) / SECONDS_2016, abs=1e-15)


def test_year_progress_follows_local_year() -> None:
    utc = utc_from_calendar(2026, 12, 31, 22, 0, 0)
    assert local_time(utc, 180).year == 2027
    assert year_progress(utc, 180) == pytest.approx(3_600 / (365 * 86_400), abs=1e-15)
    assert year_progress(utc, 0) == pytest.approx(1 - 7_200 / (365 * 86_400), abs=1e-15)


def test_monotonic_progress() -> None:
    start = int((datetime(2027, 1, 1, tzinfo=UTC) - EPOCH).total_seconds()) * NS_PER_S
    values = [
        year_progress(utc_from_posix_ns(start + k * 86_400 * NS_PER_S), 0) for k in range(365)
    ]
    assert values == sorted(values)
    assert values[0] >= 0.0
    assert values[-1] < 1.0


@pytest.mark.parametrize("offset", [-735, 855, 10, 61])
def test_invalid_offset(offset: int) -> None:
    with pytest.raises(ValueError, match="invalid UTC offset"):
        validate_offset(offset)


@pytest.mark.parametrize(
    ("offset", "label"),
    [(0, "UTC+00:00"), (180, "UTC+03:00"), (-570, "UTC-09:30"), (345, "UTC+05:45")],
)
def test_format_offset(offset: int, label: str) -> None:
    assert format_offset(offset) == label
