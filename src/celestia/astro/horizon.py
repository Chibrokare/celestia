"""Local position of the Sun, shadow of a vertical stick, and solar time estimate (D-056).

* Apparent right ascension and declination of the Sun from its apparent
  ecliptic position (``astro.sun``), true obliquity: Meeus eq. 13.3, 13.4,
  22.2 (mean obliquity) plus nutation in obliquity.
* Apparent sidereal time at Greenwich: Meeus eq. 12.4 (mean) plus the
  equation of the equinoxes (Meeus ch. 12). UT is taken equal to UTC
  (|UT1 - UTC| < 0.9 s: below 0.004 deg of hour angle).
* Horizontal coordinates: Meeus eq. 13.5, 13.6; azimuth counted here from
  north, clockwise (Meeus counts from south).
* Atmospheric refraction: Saemundsson, Meeus eq. 16.4 (standard conditions).
* Shadow of a vertical stick: opposite azimuth, length / height = 1 / tan(h).

The estimate of the time from a measured shadow (inverse problem) is an
ESTIMATE, never a time reference: it is not stored, not used by the clock,
and shown with its uncertainty (D-006, D-056).
"""

import math
from typing import Final, NamedTuple

from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.julian import julian_centuries
from celestia.astro.nutation import nutation
from celestia.astro.sun import sun_apparent
from celestia.astro.timescales import UtcTime, utc_to_tt_ns

_UNIX_EPOCH_JD: Final = 2_440_587.5
"""Julian Day of 1970-01-01 0h (day 0 of UtcTime)."""
_J2000_JD: Final = 2_451_545.0
_DEG: Final = math.pi / 180.0
_NOON_SEARCH_STEP_NS: Final = 20 * 60 * NS_PER_S
_SOLVE_TOLERANCE_NS: Final = NS_PER_S


class SunPosition(NamedTuple):
    """Sun seen from a place, degrees.

    Attributes:
        azimuth_deg: From north, clockwise (0 = N, 90 = E).
        altitude_deg: Apparent altitude (refraction included).
        shadow_azimuth_deg: Direction of the shadow of a vertical stick.
        shadow_ratio: Shadow length / stick height; None when the Sun is down.
    """

    azimuth_deg: float
    altitude_deg: float
    shadow_azimuth_deg: float
    shadow_ratio: float | None


class SolarEstimate(NamedTuple):
    """Instant estimated from a measured shadow, with its uncertainty.

    Attributes:
        tt_ns: Estimated instant (TT).
        uncertainty_ns: Half-width propagated from the length uncertainty.
        solar_noon_tt_ns: Highest Sun of that local day (TT), shortest shadow.
    """

    tt_ns: int
    uncertainty_ns: int
    solar_noon_tt_ns: int


def mean_obliquity_rad(t: float) -> float:
    """Return the mean obliquity of the ecliptic (Meeus eq. 22.2), t in Julian centuries TT."""
    arcsec = 21.448 - t * (46.8150 + t * (0.00059 - t * 0.001813))
    return (23.0 + (26.0 + arcsec / 60.0) / 60.0) * _DEG


def sun_equatorial(tt_ns: int) -> tuple[float, float]:
    """Return the apparent right ascension and declination of the Sun, radians."""
    t = julian_centuries(tt_ns)
    position = sun_apparent(tt_ns)
    epsilon = mean_obliquity_rad(t) + nutation(t).obliquity_rad
    lam, beta = position.longitude_rad, position.latitude_rad
    ra = math.atan2(
        math.sin(lam) * math.cos(epsilon) - math.tan(beta) * math.sin(epsilon), math.cos(lam)
    )
    dec = math.asin(
        math.sin(beta) * math.cos(epsilon) + math.cos(beta) * math.sin(epsilon) * math.sin(lam)
    )
    return ra % (2 * math.pi), dec


def mean_sidereal_deg(utc: UtcTime) -> float:
    """Return the mean sidereal time at Greenwich (Meeus eq. 12.4), degrees in [0, 360)."""
    jd = _UNIX_EPOCH_JD + utc.days + utc.tod_ns / NS_PER_DAY
    d = jd - _J2000_JD
    t = d / 36_525.0
    theta = 280.46061837 + 360.98564736629 * d + t * t * (0.000387933 - t / 38_710_000.0)
    return theta % 360.0


def apparent_sidereal_deg(utc: UtcTime, tt_ns: int) -> float:
    """Return the apparent sidereal time at Greenwich (Meeus ch. 12), degrees."""
    t = julian_centuries(tt_ns)
    nut = nutation(t)
    epsilon = mean_obliquity_rad(t) + nut.obliquity_rad
    return (mean_sidereal_deg(utc) + math.degrees(nut.longitude_rad) * math.cos(epsilon)) % 360.0


def horizontal(
    ra_rad: float, dec_rad: float, latitude_deg: float, longitude_deg: float, sidereal_deg: float
) -> tuple[float, float]:
    """Return (azimuth from north clockwise, true altitude), degrees (Meeus eq. 13.5, 13.6).

    ``longitude_deg`` is positive east (Meeus uses positive west).
    """
    hour_angle = (sidereal_deg + longitude_deg) * _DEG - ra_rad
    phi = latitude_deg * _DEG
    azimuth_south = math.atan2(
        math.sin(hour_angle),
        math.cos(hour_angle) * math.sin(phi) - math.tan(dec_rad) * math.cos(phi),
    )
    altitude = math.asin(
        math.sin(phi) * math.sin(dec_rad) + math.cos(phi) * math.cos(dec_rad) * math.cos(hour_angle)
    )
    return (math.degrees(azimuth_south) + 180.0) % 360.0, math.degrees(altitude)


def refraction_deg(true_altitude_deg: float) -> float:
    """Return the refraction to add to a true altitude (Saemundsson, Meeus eq. 16.4).

    Standard conditions (1010 hPa, 10 degC). Zero below -1 deg, where the formula
    does not apply.
    """
    if true_altitude_deg < -1.0:
        return 0.0
    h = true_altitude_deg
    return 1.02 / math.tan((h + 10.3 / (h + 5.11)) * _DEG) / 60.0


def sun_position(utc: UtcTime, latitude_deg: float, longitude_deg: float) -> SunPosition:
    """Return the Sun and the shadow of a vertical stick at ``utc``."""
    tt_ns = utc_to_tt_ns(utc)
    return _position(tt_ns, utc, latitude_deg, longitude_deg)


def _position(tt_ns: int, utc: UtcTime, latitude_deg: float, longitude_deg: float) -> SunPosition:
    ra, dec = sun_equatorial(tt_ns)
    azimuth, true_altitude = horizontal(
        ra, dec, latitude_deg, longitude_deg, apparent_sidereal_deg(utc, tt_ns)
    )
    altitude = true_altitude + refraction_deg(true_altitude)
    ratio = 1.0 / math.tan(altitude * _DEG) if altitude > 0 else None
    return SunPosition(azimuth, altitude, (azimuth + 180.0) % 360.0, ratio)


def _altitude_at(utc_days: int, tod_ns: int, latitude_deg: float, longitude_deg: float) -> float:
    days, tod = divmod(utc_days * NS_PER_DAY + tod_ns, NS_PER_DAY)
    utc = UtcTime(days, tod)
    return sun_position(utc, latitude_deg, longitude_deg).altitude_deg


def _solar_noon_ns(
    start_days: int, start_ns: int, latitude_deg: float, longitude_deg: float
) -> int:
    """Return the offset (ns from the start) of the highest Sun within the next 24 h."""

    def altitude(offset_ns: int) -> float:
        return _altitude_at(start_days, start_ns + offset_ns, latitude_deg, longitude_deg)

    best = max(range(0, NS_PER_DAY, _NOON_SEARCH_STEP_NS), key=altitude)
    low, high = max(0, best - _NOON_SEARCH_STEP_NS), min(NS_PER_DAY, best + _NOON_SEARCH_STEP_NS)
    while high - low > _SOLVE_TOLERANCE_NS:  # golden-section search on a unimodal interval
        third = (high - low) // 3
        if altitude(low + third) < altitude(high - third):
            low += third
        else:
            high -= third
    return (low + high) // 2


def _solve(  # noqa: PLR0913, PLR0917 - branch bounds and target
    start_days: int,
    start_ns: int,
    low: int,
    high: int,
    target_deg: float,
    place: tuple[float, float],
) -> int | None:
    """Bisection for the altitude ``target_deg`` on a monotonic branch [low, high] (ns offsets)."""
    f_low = _altitude_at(start_days, start_ns + low, *place) - target_deg
    f_high = _altitude_at(start_days, start_ns + high, *place) - target_deg
    if f_low * f_high > 0:
        return None
    while high - low > _SOLVE_TOLERANCE_NS:
        middle = (low + high) // 2
        f_middle = _altitude_at(start_days, start_ns + middle, *place) - target_deg
        if (f_middle > 0) == (f_high > 0):
            high, f_high = middle, f_middle
        else:
            low, f_low = middle, f_middle
    return (low + high) // 2


def estimate_from_shadow(  # noqa: PLR0913, PLR0917 - one argument per measured quantity
    local_days: int,
    offset_minutes: int,
    latitude_deg: float,
    longitude_deg: float,
    shadow_ratio: float,
    ratio_uncertainty: float,
    morning: bool,
) -> SolarEstimate | None:
    """Estimate the instant at which a vertical stick casts a shadow of ``shadow_ratio``.

    Args:
        local_days: Local civil date (days since 1970-01-01) in the display offset.
        offset_minutes: Display offset (D-019).
        latitude_deg: Latitude, degrees north.
        longitude_deg: Longitude, degrees east.
        shadow_ratio: Measured shadow length / stick height (> 0).
        ratio_uncertainty: Uncertainty of the ratio (measurement), >= 0.
        morning: True before solar noon (the shadow points west).

    Returns:
        The estimate, or None if no such shadow occurs on that day and branch.
    """
    if shadow_ratio <= 0 or ratio_uncertainty < 0:
        raise ValueError("shadow ratio must be positive and its uncertainty non-negative")
    start_ns = -offset_minutes * 60 * NS_PER_S  # local midnight, in UTC from local_days 0 h
    place = (latitude_deg, longitude_deg)
    noon = _solar_noon_ns(local_days, start_ns, *place)
    low, high = (
        (max(0, noon - NS_PER_DAY // 2), noon) if morning else (noon, noon + NS_PER_DAY // 2)
    )

    def instant(ratio: float) -> int | None:
        return _solve(local_days, start_ns, low, high, math.degrees(math.atan(1.0 / ratio)), place)

    central = instant(shadow_ratio)
    if central is None:
        return None
    spread = 0
    for ratio in (shadow_ratio - ratio_uncertainty, shadow_ratio + ratio_uncertainty):
        bound = instant(ratio) if ratio > 0 else None
        if bound is None:  # shorter than the noon shadow, or beyond the branch
            bound = noon if ratio <= shadow_ratio else (low if morning else high)
        spread = max(spread, abs(bound - central))

    def tt(offset_ns: int) -> int:
        days, tod = divmod(local_days * NS_PER_DAY + start_ns + offset_ns, NS_PER_DAY)
        return utc_to_tt_ns(UtcTime(days, tod))

    return SolarEstimate(tt(central), spread, tt(noon))
