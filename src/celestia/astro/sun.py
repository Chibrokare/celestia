"""Geocentric apparent position of the Sun (Meeus, ch. 25 "higher accuracy", ch. 32).

Chain, for a TT instant:

1. Heliocentric Earth L, B, R from the complete VSOP87D series (Meeus ch. 32,
   eq. 32.2; ``celestia.astro.vsop87_earth``), ecliptic and equinox of date.
2. Geometric Sun: longitude L + 180 deg, latitude -B (Meeus ch. 25).
3. Conversion to FK5 (Meeus eq. 32.3).
4. IAU 2000 equinox correction: frame bias and precession rate (D-028).
5. Nutation in longitude, IAU 1980 (Meeus ch. 22; ``celestia.astro.nutation``).
6. Aberration: -20.4898" / R (Meeus eq. 25.10).

The result is referred to the true ecliptic and equinox of date. Its
agreement with JPL Horizons (DE441) is measured in tests/test_sun.py.
"""

import math
from typing import Final, NamedTuple

from celestia.astro import vsop87_earth
from celestia.astro.constants import (
    ARCSEC_PER_RAD,
    FK5_LAMBDA_PRIME_T2_DEG,
    FK5_LAMBDA_PRIME_T_DEG,
    FK5_LATITUDE_COEFFICIENT_ARCSEC,
    FK5_LONGITUDE_OFFSET_ARCSEC,
    SUN_ABERRATION_ARCSEC,
)
from celestia.astro.julian import julian_centuries, julian_millennia
from celestia.astro.nutation import equinox_correction_rad, nutation

_TWO_PI: Final = 2.0 * math.pi


class EclipticPosition(NamedTuple):
    """Spherical ecliptic coordinates; longitude normalised to [0, 2 pi)."""

    longitude_rad: float
    latitude_rad: float
    radius_au: float


def _evaluate(series: vsop87_earth.Series, tau: float) -> float:
    """Evaluate one VSOP87 variable: sum over k of tau**k * sum(A cos(B + C tau))."""
    total = 0.0
    for terms in reversed(series):
        total = total * tau + sum(a * math.cos(b + c * tau) for a, b, c in terms)
    return total


def earth_heliocentric(tt_ns: int) -> EclipticPosition:
    """Return the heliocentric VSOP87D position of the Earth (Meeus eq. 32.2).

    Args:
        tt_ns: TT, nanoseconds since J2000.0 (used as TDB, see ``astro.julian``).
    """
    tau = julian_millennia(tt_ns)
    return EclipticPosition(
        _evaluate(vsop87_earth.L, tau) % _TWO_PI,
        _evaluate(vsop87_earth.B, tau),
        _evaluate(vsop87_earth.R, tau),
    )


def sun_geometric(tt_ns: int) -> EclipticPosition:
    """Return the geometric geocentric Sun in the FK5 system, mean equinox of date.

    Meeus ch. 25: Theta = L + 180 deg, beta = -B; then eq. 32.3 (FK5) and the
    IAU 2000 equinox correction (D-028).
    """
    earth = earth_heliocentric(tt_ns)
    longitude = earth.longitude_rad + math.pi
    latitude = -earth.latitude_rad
    t = julian_centuries(tt_ns)
    lambda_prime = longitude + math.radians(
        (FK5_LAMBDA_PRIME_T_DEG + FK5_LAMBDA_PRIME_T2_DEG * t) * t
    )
    cos_lp, sin_lp = math.cos(lambda_prime), math.sin(lambda_prime)
    delta_longitude_arcsec = FK5_LONGITUDE_OFFSET_ARCSEC + FK5_LATITUDE_COEFFICIENT_ARCSEC * (
        cos_lp + sin_lp
    ) * math.tan(latitude)
    delta_latitude_arcsec = FK5_LATITUDE_COEFFICIENT_ARCSEC * (cos_lp - sin_lp)
    return EclipticPosition(
        (longitude + delta_longitude_arcsec / ARCSEC_PER_RAD + equinox_correction_rad(t)) % _TWO_PI,
        latitude + delta_latitude_arcsec / ARCSEC_PER_RAD,
        earth.radius_au,
    )


def sun_apparent(tt_ns: int) -> EclipticPosition:
    """Return the apparent geocentric Sun, true ecliptic and equinox of date.

    Geometric FK5 position + nutation in longitude (Meeus ch. 22) + aberration
    -20.4898" / R (Meeus eq. 25.10). The latitude is not affected.
    """
    geometric = sun_geometric(tt_ns)
    correction_rad = (
        nutation(julian_centuries(tt_ns)).longitude_rad
        - SUN_ABERRATION_ARCSEC / geometric.radius_au / ARCSEC_PER_RAD
    )
    return EclipticPosition(
        (geometric.longitude_rad + correction_rad) % _TWO_PI,
        geometric.latitude_rad,
        geometric.radius_au,
    )
