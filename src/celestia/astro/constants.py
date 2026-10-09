"""Physical and conventional time constants.

Each constant states its source and, when it can change, its validity date
(``CONVENTIONS.md §4``).
"""

import math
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

# Julian day number of J2000.0 (JDE 2 451 545.0, at 12:00 TT). Julian days start at noon.
J2000_JDE_DAY: Final = 2_451_545
DAYS_PER_JULIAN_CENTURY: Final = 36_525
DAYS_PER_JULIAN_MILLENNIUM: Final = 365_250

ARCSEC_PER_RAD: Final = 648_000 / math.pi

# Constant of aberration for the Sun, arcsec at 1 AU. Meeus, ch. 25, eq. 25.10.
SUN_ABERRATION_ARCSEC: Final = 20.4898

# Conversion of VSOP87 ecliptic positions to the FK5 system. Meeus, ch. 32, eq. 32.3.
FK5_LONGITUDE_OFFSET_ARCSEC: Final = -0.09033
FK5_LATITUDE_COEFFICIENT_ARCSEC: Final = 0.03916
FK5_LAMBDA_PRIME_T_DEG: Final = -1.397
FK5_LAMBDA_PRIME_T2_DEG: Final = -0.00031

# IAU 2000 corrections to the IAU 1976 precession, applied to longitudes referred
# to the equinox of date (D-028). Precession-rate correction in longitude and
# frame bias in longitude: ERFA eraPr00 (PRECOR) and eraBi00 (DPBIAS), from
# IAU SOFA / IERS Conventions; copies in docs/references/erfa/.
PRECESSION_RATE_CORRECTION_ARCSEC_PER_CENTURY: Final = -0.29965
FRAME_BIAS_LONGITUDE_ARCSEC: Final = -0.041775

# General precession in longitude p_A, IAU 2006 (arcsec, coefficients of T**1..T**5).
# ERFA eraP06e; copy in docs/references/erfa/p06e.c. Used for the Moon (D-031).
GENERAL_PRECESSION_ARCSEC: Final = (5028.796195, 1.1054348, 0.00007964, -0.000023857, -0.0000000383)

# Speed of light, km/s, exact (SI definition of the metre).
SPEED_OF_LIGHT_KM_S: Final = 299_792.458

# Astronomical unit, km, exact (IAU 2012 Resolution B2).
ASTRONOMICAL_UNIT_KM: Final = 149_597_870.700
