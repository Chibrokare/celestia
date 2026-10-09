"""Exact conversions between UTC, TAI and TT (D-013).

Representations (integers only, no floating point):

* UTC: :class:`UtcTime` — UTC day number (days since 1970-01-01) and
  nanoseconds elapsed since 00:00:00 UTC of that day. A UTC day lasts 86 400 s,
  or 86 400 s plus the leap seconds inserted at its end, so 23:59:60 is
  representable and every UTC instant has exactly one value.
* TAI: ``tai_ns`` — TAI reading expressed in nanoseconds since
  1970-01-01T00:00:00 TAI.
* TT: ``tt_ns`` — TT reading expressed in nanoseconds since J2000.0
  (2000-01-01T12:00:00 TT, JDE 2 451 545.0).

Relations: ``TAI = UTC + (TAI - UTC)``, ``TT = TAI + 32.184 s``.

The conversions are bijections on their domain (UTC from 1972-01-01): both
directions are computed in closed form, without iteration, and every round
trip is exact to the nanosecond, leap seconds included. After the expiry of
the embedded leap-second table, the last TAI - UTC value is kept;
:func:`is_leap_table_valid` lets callers flag that state (R-07).
"""

from bisect import bisect_right
from dataclasses import dataclass
from typing import Final, NamedTuple

from celestia.astro.constants import (
    J2000_TT_DATE,
    J2000_TT_TIME_OF_DAY_NS,
    LEAP_TABLE_EXPIRY_UTC_DATE,
    NS_PER_DAY,
    NS_PER_S,
    TAI_MINUS_UTC_TABLE,
    TT_MINUS_TAI_NS,
)
from celestia.calendar.gregorian import civil_from_days, days_from_civil

_STEP_UTC_DAYS: Final = tuple(days_from_civil(*date) for date, _ in TAI_MINUS_UTC_TABLE)
_STEP_OFFSETS_S: Final = tuple(offset_s for _, offset_s in TAI_MINUS_UTC_TABLE)
_STEP_TAI_NS: Final = tuple(
    days * NS_PER_DAY + offset_s * NS_PER_S
    for days, offset_s in zip(_STEP_UTC_DAYS, _STEP_OFFSETS_S, strict=True)
)
_J2000_TT_LABEL_NS: Final = days_from_civil(*J2000_TT_DATE) * NS_PER_DAY + J2000_TT_TIME_OF_DAY_NS
_S_PER_MINUTE: Final = 60
_S_PER_HOUR: Final = 3_600
_LAST_MINUTE_START_S: Final = 86_340

UTC_START_DAYS: Final = _STEP_UTC_DAYS[0]
"""First UTC day handled (1972-01-01)."""

LEAP_TABLE_EXPIRY_UTC_DAYS: Final = days_from_civil(*LEAP_TABLE_EXPIRY_UTC_DATE)
"""First UTC day not covered by the embedded leap-second table."""


class TimescaleRangeError(ValueError):
    """Raised for an instant before 1972-01-01 UTC, outside the modelled domain."""


class UtcCalendar(NamedTuple):
    """Broken-down UTC time; ``second`` is 60 during an inserted leap second."""

    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int
    nanosecond: int


@dataclass(frozen=True, slots=True, order=True)
class UtcTime:
    """A UTC instant: day number and nanoseconds since 00:00:00 UTC of that day.

    Attributes:
        days: UTC day number (days since 1970-01-01).
        tod_ns: Nanoseconds since the start of the UTC day, in
            ``[0, utc_day_length_ns(days))``.

    Raises:
        TimescaleRangeError: If ``days`` precedes 1972-01-01.
        ValueError: If ``tod_ns`` is outside the length of that UTC day.
    """

    days: int
    tod_ns: int

    def __post_init__(self) -> None:
        """Validate the instant against the leap-second table."""
        day_length_ns = utc_day_length_ns(self.days)
        if not 0 <= self.tod_ns < day_length_ns:
            raise ValueError(
                f"tod_ns {self.tod_ns} outside UTC day {self.days} of length {day_length_ns} ns"
            )

    def calendar(self) -> UtcCalendar:
        """Return the broken-down UTC time (second 60 during a leap second)."""
        date = civil_from_days(self.days)
        seconds, nanosecond = divmod(self.tod_ns, NS_PER_S)
        if seconds >= _LAST_MINUTE_START_S:
            hour, minute, second = 23, 59, seconds - _LAST_MINUTE_START_S
        else:
            hour, remainder = divmod(seconds, _S_PER_HOUR)
            minute, second = divmod(remainder, _S_PER_MINUTE)
        return UtcCalendar(date.year, date.month, date.day, hour, minute, second, nanosecond)


def _check_utc_days(utc_days: int) -> None:
    if utc_days < UTC_START_DAYS:
        raise TimescaleRangeError(f"UTC day {utc_days} precedes 1972-01-01")


def tai_minus_utc_s(utc_days: int) -> int:
    """Return TAI - UTC (s) in force at 00:00:00 UTC of day ``utc_days``.

    Raises:
        TimescaleRangeError: If ``utc_days`` precedes 1972-01-01.
    """
    _check_utc_days(utc_days)
    return _STEP_OFFSETS_S[bisect_right(_STEP_UTC_DAYS, utc_days) - 1]


def utc_day_length_ns(utc_days: int) -> int:
    """Return the length of UTC day ``utc_days``, leap seconds included.

    Raises:
        TimescaleRangeError: If ``utc_days`` precedes 1972-01-01.
    """
    leap_s = tai_minus_utc_s(utc_days + 1) - tai_minus_utc_s(utc_days)
    return NS_PER_DAY + leap_s * NS_PER_S


def is_leap_table_valid(utc_days: int) -> bool:
    """Return True if UTC day ``utc_days`` is covered by the leap-second table."""
    return utc_days < LEAP_TABLE_EXPIRY_UTC_DAYS


def utc_from_calendar(  # noqa: PLR0913, PLR0917 - one argument per calendar field
    year: int,
    month: int,
    day: int,
    hour: int,
    minute: int,
    second: int,
    nanosecond: int = 0,
) -> UtcTime:
    """Build a :class:`UtcTime` from calendar fields.

    ``second`` may be 60 only at 23:59 on a day ending with a leap second.

    Raises:
        TimescaleRangeError: If the date precedes 1972-01-01.
        ValueError: If a field is out of range or the instant does not exist.
    """
    if not 0 <= hour <= 23 or not 0 <= minute <= 59 or not 0 <= nanosecond < NS_PER_S:
        raise ValueError(f"invalid time {hour:02d}:{minute:02d}, ns={nanosecond}")
    max_second = 60 if (hour, minute) == (23, 59) else 59
    if not 0 <= second <= max_second:
        raise ValueError(f"invalid second {second} at {hour:02d}:{minute:02d}")
    tod_s = hour * _S_PER_HOUR + minute * _S_PER_MINUTE + second
    return UtcTime(days_from_civil(year, month, day), tod_s * NS_PER_S + nanosecond)


def utc_from_posix_ns(posix_ns: int) -> UtcTime:
    """Convert a POSIX timestamp (ns, 86 400 s per day) to :class:`UtcTime`.

    POSIX time cannot express 23:59:60; the result is never inside a leap second.

    Raises:
        TimescaleRangeError: If the instant precedes 1972-01-01.
    """
    days, tod_ns = divmod(posix_ns, NS_PER_DAY)
    _check_utc_days(days)
    return UtcTime(days, tod_ns)


def utc_to_tai_ns(utc: UtcTime) -> int:
    """Convert UTC to TAI (ns since 1970-01-01T00:00:00 TAI)."""
    return utc.days * NS_PER_DAY + utc.tod_ns + tai_minus_utc_s(utc.days) * NS_PER_S


def tai_ns_to_utc(tai_ns: int) -> UtcTime:
    """Convert TAI (ns since 1970-01-01T00:00:00 TAI) to UTC.

    Raises:
        TimescaleRangeError: If the instant precedes 1972-01-01 UTC.
    """
    if tai_ns < _STEP_TAI_NS[0]:
        raise TimescaleRangeError(f"TAI {tai_ns} ns precedes 1972-01-01 UTC")
    step = bisect_right(_STEP_TAI_NS, tai_ns) - 1
    label_ns = tai_ns - _STEP_OFFSETS_S[step] * NS_PER_S
    days, tod_ns = divmod(label_ns, NS_PER_DAY)
    if step + 1 < len(_STEP_UTC_DAYS):
        last_day = _STEP_UTC_DAYS[step + 1] - 1
        if days > last_day:
            # Inside the leap second(s) inserted at the end of last_day (23:59:60).
            days, tod_ns = last_day, label_ns - last_day * NS_PER_DAY
    return UtcTime(days, tod_ns)


def tai_ns_to_tt_ns(tai_ns: int) -> int:
    """Convert TAI (ns since 1970-01-01T00:00:00 TAI) to TT (ns since J2000.0)."""
    return tai_ns + TT_MINUS_TAI_NS - _J2000_TT_LABEL_NS


def tt_ns_to_tai_ns(tt_ns: int) -> int:
    """Convert TT (ns since J2000.0) to TAI (ns since 1970-01-01T00:00:00 TAI)."""
    return tt_ns - TT_MINUS_TAI_NS + _J2000_TT_LABEL_NS


def utc_to_tt_ns(utc: UtcTime) -> int:
    """Convert UTC to TT (ns since J2000.0 TT)."""
    return tai_ns_to_tt_ns(utc_to_tai_ns(utc))


def tt_ns_to_utc(tt_ns: int) -> UtcTime:
    """Convert TT (ns since J2000.0 TT) to UTC.

    Raises:
        TimescaleRangeError: If the instant precedes 1972-01-01 UTC.
    """
    return tai_ns_to_utc(tt_ns_to_tai_ns(tt_ns))
