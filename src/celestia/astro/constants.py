"""Physical and conventional time constants.

Each constant states its source and, when it can change, its validity date
(``CONVENTIONS.md §4``).
"""

from typing import Final

NS_PER_S: Final = 1_000_000_000
S_PER_DAY: Final = 86_400
NS_PER_DAY: Final = S_PER_DAY * NS_PER_S

# TT - TAI, exact by definition. IAU 1991 Resolution A4, Recommendation IV.
TT_MINUS_TAI_NS: Final = 32_184_000_000

# Standard epoch J2000.0 = 2000-01-01T12:00:00 TT (JDE 2 451 545.0). IAU 1976.
J2000_TT_DATE: Final = (2000, 1, 1)
J2000_TT_TIME_OF_DAY_NS: Final = 12 * 3_600 * NS_PER_S

# TAI - UTC (s), in force from 00:00:00 UTC of the given date onwards.
# Source: IERS, Leap_Second.dat, "Updated through IERS Bulletin 72 issued in July 2026"
# (copy: docs/references/Leap_Second.dat). Cross-checked against the IANA tz
# leap-seconds.list of the same update. Starts with the leap-second UTC system
# (1972-01-01); earlier UTC is not modelled.
LEAP_SECOND_SOURCE: Final = "IERS Bulletin C 72 (July 2026)"
TAI_MINUS_UTC_TABLE: Final[tuple[tuple[tuple[int, int, int], int], ...]] = (
    ((1972, 1, 1), 10),
    ((1972, 7, 1), 11),
    ((1973, 1, 1), 12),
    ((1974, 1, 1), 13),
    ((1975, 1, 1), 14),
    ((1976, 1, 1), 15),
    ((1977, 1, 1), 16),
    ((1978, 1, 1), 17),
    ((1979, 1, 1), 18),
    ((1980, 1, 1), 19),
    ((1981, 7, 1), 20),
    ((1982, 7, 1), 21),
    ((1983, 7, 1), 22),
    ((1985, 7, 1), 23),
    ((1988, 1, 1), 24),
    ((1990, 1, 1), 25),
    ((1991, 1, 1), 26),
    ((1992, 7, 1), 27),
    ((1993, 7, 1), 28),
    ((1994, 7, 1), 29),
    ((1996, 1, 1), 30),
    ((1997, 7, 1), 31),
    ((1999, 1, 1), 32),
    ((2006, 1, 1), 33),
    ((2009, 1, 1), 34),
    ((2012, 7, 1), 35),
    ((2015, 7, 1), 36),
    ((2017, 1, 1), 37),
)
# Table validity: the IERS file expires on 2027-06-28. Beyond, the last value
# is kept and the expiry must be shown to the user (R-07).
LEAP_TABLE_EXPIRY_UTC_DATE: Final = (2027, 6, 28)
