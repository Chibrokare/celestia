"""Julian Ephemeris Day (JDE) in exact integer form (Meeus, ch. 7; CONTEXT.md §4.5).

A Julian day starts at 12:00. A JDE is held as :class:`JulianDay`: the integer
Julian day number and the nanoseconds elapsed since its noon, so that no
absolute instant is ever stored as a float. Floats appear only for the time
arguments of series (``T``, ``tau``), which are relative quantities.

The time argument of the theories used (VSOP87, nutation) is TDB; TT is used
instead. |TT - TDB| < 2 ms, i.e. less than 0.0001" of solar longitude.
"""

from typing import Final, NamedTuple

from celestia.astro.constants import (
    DAYS_PER_JULIAN_CENTURY,
    DAYS_PER_JULIAN_MILLENNIUM,
    J2000_JDE_DAY,
    J2000_TT_DATE,
    J2000_TT_TIME_OF_DAY_NS,
    NS_PER_DAY,
)
from celestia.calendar.gregorian import days_from_civil

_J2000_TT_LABEL_NS: Final = days_from_civil(*J2000_TT_DATE) * NS_PER_DAY + J2000_TT_TIME_OF_DAY_NS
_NS_PER_JULIAN_CENTURY: Final = DAYS_PER_JULIAN_CENTURY * NS_PER_DAY
_NS_PER_JULIAN_MILLENNIUM: Final = DAYS_PER_JULIAN_MILLENNIUM * NS_PER_DAY


class JulianDay(NamedTuple):
    """Julian day: ``day + fraction_ns / NS_PER_DAY``, the day starting at noon.

    Attributes:
        day: Integer Julian day number.
        fraction_ns: Nanoseconds since 12:00 of that day, in ``[0, NS_PER_DAY)``.
    """

    day: int
    fraction_ns: int


def jde_from_tt_ns(tt_ns: int) -> JulianDay:
    """Convert TT (ns since J2000.0) to a Julian Ephemeris Day."""
    days, fraction_ns = divmod(tt_ns, NS_PER_DAY)
    return JulianDay(J2000_JDE_DAY + days, fraction_ns)


def tt_ns_from_jde(jde: JulianDay) -> int:
    """Convert a Julian Ephemeris Day to TT (ns since J2000.0).

    Raises:
        ValueError: If ``fraction_ns`` is outside ``[0, NS_PER_DAY)``.
    """
    if not 0 <= jde.fraction_ns < NS_PER_DAY:
        raise ValueError(f"fraction_ns out of range: {jde.fraction_ns}")
    return (jde.day - J2000_JDE_DAY) * NS_PER_DAY + jde.fraction_ns


def tt_ns_from_tt_calendar(year: int, month: int, day: int, tod_ns: int = 0) -> int:
    """Convert a Gregorian TT calendar date and time of day to TT (ns since J2000.0).

    Raises:
        ValueError: If the date does not exist or ``tod_ns`` is outside one day.
    """
    if not 0 <= tod_ns < NS_PER_DAY:
        raise ValueError(f"tod_ns out of range: {tod_ns}")
    return days_from_civil(year, month, day) * NS_PER_DAY + tod_ns - _J2000_TT_LABEL_NS


def julian_centuries(tt_ns: int) -> float:
    """Return T, Julian centuries from J2000.0 (Meeus, eq. 22.1 and 25.1)."""
    return tt_ns / _NS_PER_JULIAN_CENTURY


def julian_millennia(tt_ns: int) -> float:
    """Return tau, Julian millennia from J2000.0 (Meeus, eq. 32.1)."""
    return tt_ns / _NS_PER_JULIAN_MILLENNIUM
