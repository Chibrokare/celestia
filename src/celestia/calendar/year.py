"""Displayed civil time and progress of the year (CONTEXT.md §5.2; D-019).

The displayed time is UTC plus a fixed offset (D-019): no time-zone rules,
no daylight saving time. A leap second keeps its label: 23:59:60 UTC is
shown as hh:mm:60 local.

The progress of the year is the elapsed fraction of the local civil year,
measured in elapsed SI time (TAI): a year containing a leap second is one
second longer.
"""

from typing import Final, NamedTuple

from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.timescales import UtcTime, utc_from_posix_ns, utc_to_tai_ns
from celestia.calendar.gregorian import (
    civil_from_days,
    day_of_week,
    day_of_year,
    days_from_civil,
    is_leap_year,
)

MIN_OFFSET_MINUTES: Final = -12 * 60
MAX_OFFSET_MINUTES: Final = 14 * 60
OFFSET_STEP_MINUTES: Final = 15
_NS_PER_MINUTE: Final = 60 * NS_PER_S
_S_PER_HOUR: Final = 3_600
_S_PER_MINUTE: Final = 60


class LocalTime(NamedTuple):
    """Displayed civil time: UTC + fixed offset.

    ``second`` is 60 during an inserted leap second; ``weekday`` is 0 for
    Sunday to 6 for Saturday.
    """

    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int
    nanosecond: int
    weekday: int
    day_of_year: int
    days_in_year: int
    is_leap_year: bool
    offset_minutes: int


def validate_offset(offset_minutes: int) -> int:
    """Return ``offset_minutes`` if it is a valid fixed offset (D-019).

    Raises:
        ValueError: If outside -12:00..+14:00 or not a multiple of 15 minutes.
    """
    if (
        not MIN_OFFSET_MINUTES <= offset_minutes <= MAX_OFFSET_MINUTES
        or offset_minutes % OFFSET_STEP_MINUTES != 0
    ):
        raise ValueError(f"invalid UTC offset: {offset_minutes} min")
    return offset_minutes


def format_offset(offset_minutes: int) -> str:
    """Return the label of an offset, e.g. ``UTC+03:00`` or ``UTC-09:30``."""
    sign = "-" if offset_minutes < 0 else "+"
    hours, minutes = divmod(abs(validate_offset(offset_minutes)), 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def local_time(utc: UtcTime, offset_minutes: int) -> LocalTime:
    """Return the displayed civil time of ``utc`` for a fixed offset.

    Raises:
        ValueError: If the offset is invalid.
    """
    offset_ns = validate_offset(offset_minutes) * _NS_PER_MINUTE
    in_leap_second = utc.tod_ns >= NS_PER_DAY
    # During 23:59:60 UTC, label the instant as 23:59:59 + offset, then second 60.
    tod_ns = NS_PER_DAY - NS_PER_S if in_leap_second else utc.tod_ns
    days, local_tod_ns = divmod(utc.days * NS_PER_DAY + tod_ns + offset_ns, NS_PER_DAY)
    seconds, nanosecond = divmod(local_tod_ns, NS_PER_S)
    hour, remainder = divmod(seconds, _S_PER_HOUR)
    minute, second = divmod(remainder, _S_PER_MINUTE)
    if in_leap_second:
        second, nanosecond = 60, utc.tod_ns - NS_PER_DAY
    date = civil_from_days(days)
    leap = is_leap_year(date.year)
    return LocalTime(
        date.year,
        date.month,
        date.day,
        hour,
        minute,
        second,
        nanosecond,
        day_of_week(days),
        day_of_year(date.year, date.month, date.day),
        366 if leap else 365,
        leap,
        offset_minutes,
    )


def _local_midnight_utc(year: int, offset_minutes: int) -> UtcTime:
    label_ns = days_from_civil(year, 1, 1) * NS_PER_DAY - offset_minutes * _NS_PER_MINUTE
    return utc_from_posix_ns(label_ns)


def year_progress(utc: UtcTime, offset_minutes: int) -> float:
    """Return the elapsed fraction of the local civil year, in [0, 1).

    Elapsed SI time since local 1 January 00:00 divided by the SI length of
    the local year (leap seconds included).

    Raises:
        ValueError: If the offset is invalid.
        TimescaleRangeError: If the year starts before 1972-01-01 UTC.
    """
    year = local_time(utc, offset_minutes).year
    start = utc_to_tai_ns(_local_midnight_utc(year, offset_minutes))
    end = utc_to_tai_ns(_local_midnight_utc(year + 1, offset_minutes))
    return (utc_to_tai_ns(utc) - start) / (end - start)
