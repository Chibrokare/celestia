"""Geocentric apparent position of the Moon from ELP2000-82B (Meeus ch. 47; D-030, D-031).

Meeus ch. 47 uses a truncated ELP2000-82 (about 10" in longitude). This
module evaluates the complete ELP2000-82B series (``elp82b_data``, 37 872
terms), ported from the IMCCE routine ELP82B_1 and checked against it to
better than a millimetre in tests/test_moon.py.

Chain, for a TT instant (used as TDB, see ``astro.julian``):

1. ELP series: longitude V + mean longitude W1 on the mean ecliptic of date,
   counted from the inertial J2000 origin, latitude U, distance R.
2. General precession in longitude p_A, IAU 2006 (ERFA ``eraP06e``): moves
   the origin to the mean equinox of date (D-031).
3. Light time: the position is taken at t - R/c (geocentric).
4. Nutation in longitude, IAU 1980 (Meeus ch. 22), at t.

Agreement with JPL Horizons (DE441) is measured in tests/test_moon.py.
"""

import math
from typing import Final, NamedTuple

from celestia.astro import elp82b_data as elp
from celestia.astro.constants import (
    ARCSEC_PER_RAD,
    GENERAL_PRECESSION_ARCSEC,
    NS_PER_S,
    SPEED_OF_LIGHT_KM_S,
)
from celestia.astro.julian import julian_centuries
from celestia.astro.nutation import nutation

_TWO_PI: Final = 2.0 * math.pi
# Mean longitude of the Moon W1 (ELP82B_1), radians and radians per century**k.
_W1: Final = (
    (218 + 18 / 60 + 59.95571 / 3600) * math.pi / 180,
    1732559343.73604 / ARCSEC_PER_RAD,
    -5.8883 / ARCSEC_PER_RAD,
    0.6604e-2 / ARCSEC_PER_RAD,
    -0.3169e-4 / ARCSEC_PER_RAD,
)
# Semi-major axis scaling of the distance series (ELP82B_1: a0 / ath).
_DISTANCE_SCALE: Final = 384747.9806448954 / 384747.9806743165
# Laskar precession from the ecliptic of date to the J2000 ecliptic (ELP82B_1).
_P: Final = (0.10180391e-4, 0.47020439e-6, -0.5417367e-9, -0.2507948e-11, 0.463486e-14)
_Q: Final = (-0.113469002e-3, 0.12372674e-6, 0.1265417e-8, -0.1371808e-11, -0.320334e-14)

_Series = tuple[tuple[elp.MainTerm, ...], tuple[elp.Term, ...]]


class MoonPosition(NamedTuple):
    """Geocentric ecliptic coordinates of the Moon; longitude in [0, 2 pi)."""

    longitude_rad: float
    latitude_rad: float
    distance_km: float


def _coordinate(series: tuple[_Series, _Series, _Series], t: float) -> float:
    t2 = t * t
    t3 = t2 * t
    t4 = t3 * t
    total = 0.0
    for power, (main, other) in zip((1.0, t, t2), series, strict=True):
        total += power * (
            sum(
                a * math.sin(c0 + c1 * t + c2 * t2 + c3 * t3 + c4 * t4)
                for a, c0, c1, c2, c3, c4 in main
            )
            + sum(a * math.sin(c0 + c1 * t) for a, c0, c1 in other)
        )
    return total


def moon_elp(t: float) -> MoonPosition:
    """Return the ELP2000-82B Moon on the mean ecliptic of date (ELP82B_1, before rotation).

    The longitude is counted from the inertial J2000 origin, not from the
    equinox of date.

    Args:
        t: Julian centuries of TDB from J2000.0.
    """
    v_arcsec = _coordinate(
        ((elp.V0_MAIN, elp.V0_OTHER), (elp.V1_MAIN, elp.V1_OTHER), (elp.V2_MAIN, elp.V2_OTHER)), t
    )
    u_arcsec = _coordinate(
        ((elp.U0_MAIN, elp.U0_OTHER), (elp.U1_MAIN, elp.U1_OTHER), (elp.U2_MAIN, elp.U2_OTHER)), t
    )
    r_km = _coordinate(
        ((elp.R0_MAIN, elp.R0_OTHER), (elp.R1_MAIN, elp.R1_OTHER), (elp.R2_MAIN, elp.R2_OTHER)), t
    )
    mean_longitude = _W1[0] + t * (_W1[1] + t * (_W1[2] + t * (_W1[3] + t * _W1[4])))
    return MoonPosition(
        (v_arcsec / ARCSEC_PER_RAD + mean_longitude) % _TWO_PI,
        u_arcsec / ARCSEC_PER_RAD,
        r_km * _DISTANCE_SCALE,
    )


def moon_j2000_rectangular(t: float) -> tuple[float, float, float]:
    """Return X, Y, Z (km), mean dynamical ecliptic and inertial equinox J2000.

    Same output as the official routine ELP82B_1; used to check the port.
    """
    position = moon_elp(t)
    x1 = position.distance_km * math.cos(position.latitude_rad)
    x2 = x1 * math.sin(position.longitude_rad)
    x1 *= math.cos(position.longitude_rad)
    x3 = position.distance_km * math.sin(position.latitude_rad)
    pw = (_P[0] + t * (_P[1] + t * (_P[2] + t * (_P[3] + t * _P[4])))) * t
    qw = (_Q[0] + t * (_Q[1] + t * (_Q[2] + t * (_Q[3] + t * _Q[4])))) * t
    ra = 2.0 * math.sqrt(1 - pw * pw - qw * qw)
    pwqw = 2.0 * pw * qw
    pw2 = 1 - 2.0 * pw * pw
    qw2 = 1 - 2.0 * qw * qw
    pw *= ra
    qw *= ra
    return (
        pw2 * x1 + pwqw * x2 + pw * x3,
        pwqw * x1 + qw2 * x2 - qw * x3,
        -pw * x1 + qw * x2 + (pw2 + qw2 - 1) * x3,
    )


def general_precession_rad(t: float) -> float:
    """Return p_A, IAU 2006 general precession in longitude (ERFA ``eraP06e``)."""
    c1, c2, c3, c4, c5 = GENERAL_PRECESSION_ARCSEC
    return (c1 + (c2 + (c3 + (c4 + c5 * t) * t) * t) * t) * t / ARCSEC_PER_RAD


def moon_geometric(tt_ns: int) -> MoonPosition:
    """Return the geometric Moon, mean ecliptic and mean equinox of date."""
    t = julian_centuries(tt_ns)
    position = moon_elp(t)
    return MoonPosition(
        (position.longitude_rad + general_precession_rad(t)) % _TWO_PI,
        position.latitude_rad,
        position.distance_km,
    )


def moon_apparent(tt_ns: int) -> MoonPosition:
    """Return the apparent geocentric Moon, true ecliptic and equinox of date.

    Geometric position at t - R/c (light time), plus nutation in longitude at t.
    The distance returned is the geometric distance at t.
    """
    distance_km = moon_geometric(tt_ns).distance_km
    retarded = moon_geometric(tt_ns - round(distance_km / SPEED_OF_LIGHT_KM_S * NS_PER_S))
    return MoonPosition(
        (retarded.longitude_rad + nutation(julian_centuries(tt_ns)).longitude_rad) % _TWO_PI,
        retarded.latitude_rad,
        distance_km,
    )
