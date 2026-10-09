"""Tests of celestia.astro.timescales.

References:
- TT - TAI = 32.184 s: IAU 1991 Resolution A4, Recommendation IV.
- TAI - UTC: IERS Bulletin C 72 (docs/references/Leap_Second.dat).
- J2000.0 = 2000-01-01T12:00:00 TT; with TAI - UTC = 32 s on that date,
  J2000.0 = 2000-01-01T11:58:55.816 UTC.
"""

import random
from itertools import pairwise

import pytest

from celestia.astro.constants import NS_PER_DAY, NS_PER_S, TAI_MINUS_UTC_TABLE
from celestia.astro.timescales import (
    LEAP_TABLE_EXPIRY_UTC_DAYS,
    UTC_START_DAYS,
    TimescaleRangeError,
    UtcCalendar,
    UtcTime,
    is_leap_table_valid,
    tai_minus_utc_s,
    tai_ns_to_utc,
    tt_ns_to_utc,
    utc_day_length_ns,
    utc_from_calendar,
    utc_from_posix_ns,
    utc_to_tai_ns,
    utc_to_tt_ns,
)
from celestia.calendar.gregorian import days_from_civil

S = NS_PER_S
RANDOM_SEED = 20261009
RANDOM_SAMPLES = 20_000


def _utc(*fields: int) -> UtcTime:
    return utc_from_calendar(*fields)


def _leap_days() -> list[int]:
    """UTC days ending with an inserted leap second (eve of each table step)."""
    return [days_from_civil(*date) - 1 for date, _ in TAI_MINUS_UTC_TABLE[1:]]


# --- References -------------------------------------------------------------


def test_j2000_is_tt_zero() -> None:
    assert utc_to_tt_ns(_utc(2000, 1, 1, 11, 58, 55, 816_000_000)) == 0
    assert tt_ns_to_utc(0) == _utc(2000, 1, 1, 11, 58, 55, 816_000_000)


def test_tt_minus_utc_today() -> None:
    utc = _utc(2026, 10, 9, 0, 0, 0)
    posix_ns = utc.days * NS_PER_DAY
    j2000_utc = _utc(2000, 1, 1, 11, 58, 55, 816_000_000)
    elapsed_utc_label_ns = posix_ns - (j2000_utc.days * NS_PER_DAY + j2000_utc.tod_ns)
    # TT - UTC grew from 64.184 s (2000) to 69.184 s (2026): 5 leap seconds in between.
    assert utc_to_tt_ns(utc) - elapsed_utc_label_ns == 5 * S
    assert tai_minus_utc_s(utc.days) == 37


@pytest.mark.parametrize(
    ("date", "expected_s"),
    [
        ((1972, 1, 1), 10),
        ((1972, 6, 30), 10),
        ((1972, 7, 1), 11),
        ((1999, 1, 1), 32),
        ((2016, 12, 31), 36),
        ((2017, 1, 1), 37),
        ((2026, 10, 9), 37),
    ],
)
def test_tai_minus_utc(date: tuple[int, int, int], expected_s: int) -> None:
    assert tai_minus_utc_s(days_from_civil(*date)) == expected_s


def test_leap_second_2016() -> None:
    # 2016-12-31T23:59:60.5 UTC = 2017-01-01T00:00:36.5 TAI.
    utc = _utc(2016, 12, 31, 23, 59, 60, 500_000_000)
    expected_tai_ns = days_from_civil(2017, 1, 1) * NS_PER_DAY + 36 * S + 500_000_000
    assert utc_to_tai_ns(utc) == expected_tai_ns
    assert tai_ns_to_utc(expected_tai_ns) == utc
    assert utc.calendar() == UtcCalendar(2016, 12, 31, 23, 59, 60, 500_000_000)


# --- Day lengths ------------------------------------------------------------


def test_day_lengths() -> None:
    leap_days = set(_leap_days())
    assert len(leap_days) == 27
    for days in range(UTC_START_DAYS, LEAP_TABLE_EXPIRY_UTC_DAYS + 400):
        expected = NS_PER_DAY + (S if days in leap_days else 0)
        assert utc_day_length_ns(days) == expected


# --- Continuity and exact round trips ---------------------------------------


@pytest.mark.parametrize("leap_day", _leap_days())
def test_continuity_across_leap_second(leap_day: int) -> None:
    labels = [
        UtcTime(leap_day, NS_PER_DAY - S - 1),  # 23:59:58.999999999
        UtcTime(leap_day, NS_PER_DAY - S),  # 23:59:59
        UtcTime(leap_day, NS_PER_DAY - 1),  # 23:59:59.999999999
        UtcTime(leap_day, NS_PER_DAY),  # 23:59:60
        UtcTime(leap_day, NS_PER_DAY + S - 1),  # 23:59:60.999999999
        UtcTime(leap_day + 1, 0),  # 00:00:00
    ]
    tt = [utc_to_tt_ns(u) for u in labels]
    assert [b - a for a, b in pairwise(tt)] == [1, S - 1, 1, S - 1, 1]
    for utc, tt_ns in zip(labels, tt, strict=True):
        assert tt_ns_to_utc(tt_ns) == utc


def test_tt_round_trip_every_ns_around_leap_second() -> None:
    edge = utc_to_tt_ns(UtcTime(_leap_days()[-1], NS_PER_DAY))
    for tt_ns in range(edge - 2_000, edge + 2_000):
        assert utc_to_tt_ns(tt_ns_to_utc(tt_ns)) == tt_ns


def test_random_round_trips() -> None:
    rng = random.Random(RANDOM_SEED)
    tt_min = utc_to_tt_ns(UtcTime(UTC_START_DAYS, 0))
    tt_max = utc_to_tt_ns(UtcTime(LEAP_TABLE_EXPIRY_UTC_DAYS + 3_650, 0))
    previous: tuple[int, UtcTime] | None = None
    for tt_ns in sorted(rng.randrange(tt_min, tt_max) for _ in range(RANDOM_SAMPLES)):
        utc = tt_ns_to_utc(tt_ns)
        assert utc_to_tt_ns(utc) == tt_ns
        assert tt_ns_to_utc(utc_to_tt_ns(utc)) == utc
        if previous is not None:
            assert (previous[1] <= utc) == (previous[0] <= tt_ns)
        previous = (tt_ns, utc)


# --- Table validity (R-07) --------------------------------------------------


def test_table_validity() -> None:
    assert is_leap_table_valid(LEAP_TABLE_EXPIRY_UTC_DAYS - 1)
    assert not is_leap_table_valid(LEAP_TABLE_EXPIRY_UTC_DAYS)
    assert tai_minus_utc_s(LEAP_TABLE_EXPIRY_UTC_DAYS + 10_000) == 37


# --- Calendar and POSIX helpers ---------------------------------------------


def test_calendar_round_trip() -> None:
    fields = (2026, 10, 9, 13, 45, 7, 123_456_789)
    assert _utc(*fields).calendar() == UtcCalendar(*fields)


def test_posix() -> None:
    assert utc_from_posix_ns(1_483_228_800 * S) == _utc(2017, 1, 1, 0, 0, 0)
    assert utc_from_posix_ns(1_483_228_800 * S - 1) == _utc(2016, 12, 31, 23, 59, 59, 999_999_999)


# --- Rejections ---------------------------------------------------------------


@pytest.mark.parametrize(
    "fields",
    [
        (2017, 12, 31, 23, 59, 60),  # no leap second at end of 2017
        (2016, 12, 31, 12, 30, 60),  # second 60 outside 23:59
        (2016, 12, 31, 24, 0, 0),
        (2016, 12, 31, 23, 60, 0),
        (2016, 12, 31, 23, 59, -1),
        (2016, 2, 30, 0, 0, 0),
    ],
)
def test_invalid_calendar(fields: tuple[int, ...]) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - several distinct messages
        _utc(*fields)


def test_invalid_nanosecond() -> None:
    with pytest.raises(ValueError, match="invalid time"):
        utc_from_calendar(2020, 1, 1, 0, 0, 0, S)


@pytest.mark.parametrize("tod_ns", [-1, NS_PER_DAY])
def test_invalid_tod(tod_ns: int) -> None:
    with pytest.raises(ValueError, match="outside UTC day"):
        UtcTime(days_from_civil(2020, 1, 1), tod_ns)


def test_before_1972_rejected() -> None:
    with pytest.raises(TimescaleRangeError):
        UtcTime(UTC_START_DAYS - 1, 0)
    with pytest.raises(TimescaleRangeError):
        utc_from_posix_ns(0)
    tt_start = utc_to_tt_ns(UtcTime(UTC_START_DAYS, 0))
    assert tt_ns_to_utc(tt_start) == UtcTime(UTC_START_DAYS, 0)
    with pytest.raises(TimescaleRangeError):
        tt_ns_to_utc(tt_start - 1)
