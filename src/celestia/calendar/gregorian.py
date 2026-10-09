"""Proleptic Gregorian calendar arithmetic on integer day numbers.

Day numbers count days since 1970-01-01 (day 0); negative values precede it.
The conversions are exact over the whole proleptic Gregorian calendar and use
H. Hinnant, "chrono-Compatible Low-Level Date Algorithms" (``days_from_civil``
and ``civil_from_days``).
"""

from typing import Final, NamedTuple

_DAYS_PER_400_YEARS: Final = 146_097
# Day number of 0000-03-01, the origin of Hinnant's March-based era.
_EPOCH_SHIFT_DAYS: Final = 719_468
_MONTH_LENGTHS: Final = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


class CivilDate(NamedTuple):
    """Gregorian calendar date."""

    year: int
    month: int
    day: int


def is_leap_year(year: int) -> bool:
    """Return True if ``year`` is a Gregorian leap year."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year: int, month: int) -> int:
    """Return the number of days of ``month`` in ``year``.

    Raises:
        ValueError: If ``month`` is not in 1..12.
    """
    if not 1 <= month <= 12:
        raise ValueError(f"month out of range: {month}")
    if month == 2 and is_leap_year(year):
        return 29
    return _MONTH_LENGTHS[month - 1]


def days_from_civil(year: int, month: int, day: int) -> int:
    """Convert a Gregorian date to a day number (days since 1970-01-01).

    Raises:
        ValueError: If the date does not exist.
    """
    if not 1 <= day <= days_in_month(year, month):
        raise ValueError(f"day out of range: {year:04d}-{month:02d}-{day:02d}")
    shifted_year = year - 1 if month <= 2 else year
    era = shifted_year // 400
    year_of_era = shifted_year - era * 400
    day_of_year = (153 * ((month + 9) % 12) + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * _DAYS_PER_400_YEARS + day_of_era - _EPOCH_SHIFT_DAYS


def civil_from_days(days: int) -> CivilDate:
    """Convert a day number (days since 1970-01-01) to a Gregorian date."""
    shifted = days + _EPOCH_SHIFT_DAYS
    era = shifted // _DAYS_PER_400_YEARS
    day_of_era = shifted - era * _DAYS_PER_400_YEARS
    year_of_era = (
        day_of_era - day_of_era // 1460 + day_of_era // 36_524 - day_of_era // 146_096
    ) // 365
    march_day = day_of_era - (365 * year_of_era + year_of_era // 4 - year_of_era // 100)
    month_index = (5 * march_day + 2) // 153
    day = march_day - (153 * month_index + 2) // 5 + 1
    month = month_index + 3 if month_index < 10 else month_index - 9
    year = year_of_era + era * 400 + (1 if month <= 2 else 0)
    return CivilDate(year, month, day)


def day_of_year(year: int, month: int, day: int) -> int:
    """Return the day of the year, 1 for January 1 (Meeus, ch. 7, "Day of the Year").

    Raises:
        ValueError: If the date does not exist.
    """
    return days_from_civil(year, month, day) - days_from_civil(year, 1, 1) + 1


def day_of_week(days: int) -> int:
    """Return the day of the week of a day number: 0 = Sunday ... 6 = Saturday.

    Meeus, ch. 7, "Day of the Week": (JD + 1.5) mod 7, with JD at 00:00 of the
    day equal to 2 440 587.5 + ``days``.
    """
    return (days + 4) % 7
