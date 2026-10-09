"""Equinoxes, solstices and seasons (Meeus, ch. 27; D-018, CONTEXT.md §5.1 and §6).

An equinox or solstice is the instant at which the apparent geocentric
longitude of the Sun (``celestia.astro.sun.sun_apparent``) equals 0, 90, 180
or 270 degrees. It is found by Newton iteration on that longitude, with a
numerical derivative, until the correction is below
:data:`CONVERGENCE_TOLERANCE_NS`.

The initial estimate uses the mean motion of the Sun from the current
longitude, not Meeus' tables 27.A to 27.C (D-029): the iteration converges to
the same root, and the result is then only bound to ``sun_apparent``.

Event instants are planetary: they do not depend on the observer. Only the
season label depends on the hemisphere.
"""

import math
from enum import Enum, IntEnum
from typing import Final, NamedTuple

from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.sun import sun_apparent

CONVERGENCE_TOLERANCE_NS: Final = NS_PER_S // 10
"""Stop when the Newton correction is below 0.1 s."""

MAX_ITERATIONS: Final = 10
_DERIVATIVE_STEP_NS: Final = 3_600 * NS_PER_S
# A converged root must have a residual of a few microradians at most; a
# spurious root at the +/-pi wrap of the offset has a residual near pi.
_ROOT_RESIDUAL_LIMIT_RAD: Final = 1e-6
MAX_ESTIMATE_DISTANCE_NS: Final = 60 * NS_PER_DAY
"""Largest accepted distance between the estimate and the event found."""
_QUARTER_RAD: Final = math.pi / 2.0
_TWO_PI: Final = 2.0 * math.pi
# Mean motion used for the initial estimate only (360 deg per ~365.2422 days).
_SEED_RATE_RAD_PER_NS: Final = _TWO_PI / (365.2422 * NS_PER_DAY)
_MIN_LATITUDE_DEG: Final = -90.0
_MAX_LATITUDE_DEG: Final = 90.0


class ConvergenceError(RuntimeError):
    """Raised when the iteration does not converge within MAX_ITERATIONS."""


class SolarEvent(IntEnum):
    """Equinoxes and solstices; the value times 90 deg is the target longitude."""

    MARCH_EQUINOX = 0
    JUNE_SOLSTICE = 1
    SEPTEMBER_EQUINOX = 2
    DECEMBER_SOLSTICE = 3

    @property
    def longitude_rad(self) -> float:
        """Apparent solar longitude of the event, radians."""
        return self.value * _QUARTER_RAD


class Hemisphere(Enum):
    """Hemisphere of the observer."""

    NORTH = "north"
    SOUTH = "south"


class Season(Enum):
    """Astronomical season."""

    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"
    WINTER = "winter"


class SolarEventInstant(NamedTuple):
    """An equinox or solstice and its instant (TT, ns since J2000.0)."""

    event: SolarEvent
    tt_ns: int


_NORTH_SEASONS: Final = (Season.SPRING, Season.SUMMER, Season.AUTUMN, Season.WINTER)


def hemisphere_from_latitude(latitude_deg: float) -> Hemisphere:
    """Return the hemisphere of a WGS 84 latitude; 0 is North by convention.

    Raises:
        ValueError: If the latitude is outside [-90, 90] or not finite.
    """
    if not _MIN_LATITUDE_DEG <= latitude_deg <= _MAX_LATITUDE_DEG:
        raise ValueError(f"latitude out of range: {latitude_deg}")
    return Hemisphere.NORTH if latitude_deg >= 0.0 else Hemisphere.SOUTH


def season_starting_at(event: SolarEvent, hemisphere: Hemisphere) -> Season:
    """Return the season that begins at ``event`` in ``hemisphere`` (CONTEXT.md §5.1)."""
    shift = 0 if hemisphere is Hemisphere.NORTH else 2
    return _NORTH_SEASONS[(event.value + shift) % 4]


def _longitude_rad(tt_ns: int) -> float:
    return sun_apparent(tt_ns).longitude_rad


def _offset_rad(tt_ns: int, target_rad: float) -> float:
    """Apparent longitude minus target, wrapped to [-pi, pi)."""
    return (_longitude_rad(tt_ns) - target_rad + math.pi) % _TWO_PI - math.pi


def solar_event_tt_ns(event: SolarEvent, estimate_tt_ns: int) -> int:
    """Return the instant of ``event`` near ``estimate_tt_ns``.

    The event must lie within MAX_ESTIMATE_DISTANCE_NS of the estimate. The
    result is defined to within CONVERGENCE_TOLERANCE_NS: two estimates of
    the same event may give instants that differ by less than that.

    Raises:
        ConvergenceError: If the correction stays above the tolerance after
            MAX_ITERATIONS iterations, or if the estimate is too far from
            the event.
    """
    tt_ns = estimate_tt_ns
    for _ in range(MAX_ITERATIONS):
        rate = (
            _offset_rad(tt_ns + _DERIVATIVE_STEP_NS, event.longitude_rad)
            - _offset_rad(tt_ns - _DERIVATIVE_STEP_NS, event.longitude_rad)
        ) / (2 * _DERIVATIVE_STEP_NS)
        correction_ns = round(_offset_rad(tt_ns, event.longitude_rad) / rate)
        tt_ns -= correction_ns
        if abs(correction_ns) < CONVERGENCE_TOLERANCE_NS:
            residual_rad = abs(_offset_rad(tt_ns, event.longitude_rad))
            distance_ns = abs(tt_ns - estimate_tt_ns)
            if residual_rad > _ROOT_RESIDUAL_LIMIT_RAD or distance_ns > MAX_ESTIMATE_DISTANCE_NS:
                raise ConvergenceError(f"{event.name}: estimate too far from the event")
            return tt_ns
    raise ConvergenceError(f"{event.name} not converged from {estimate_tt_ns} ns")


def _quadrant(tt_ns: int) -> tuple[int, float]:
    longitude = _longitude_rad(tt_ns)
    return int(longitude // _QUARTER_RAD) % 4, longitude


def previous_solar_event(tt_ns: int) -> SolarEventInstant:
    """Return the last equinox or solstice at or before ``tt_ns``.

    "At or before" holds to within CONVERGENCE_TOLERANCE_NS.
    """
    quadrant, longitude = _quadrant(tt_ns)
    event = SolarEvent(quadrant)
    elapsed_rad = longitude - event.longitude_rad
    estimate = tt_ns - round(elapsed_rad / _SEED_RATE_RAD_PER_NS)
    return SolarEventInstant(event, solar_event_tt_ns(event, estimate))


def next_solar_event(tt_ns: int) -> SolarEventInstant:
    """Return the first equinox or solstice after ``tt_ns``.

    "After" holds to within CONVERGENCE_TOLERANCE_NS.
    """
    quadrant, longitude = _quadrant(tt_ns)
    event = SolarEvent((quadrant + 1) % 4)
    remaining_rad = (event.longitude_rad - longitude) % _TWO_PI
    estimate = tt_ns + round(remaining_rad / _SEED_RATE_RAD_PER_NS)
    return SolarEventInstant(event, solar_event_tt_ns(event, estimate))


def current_season(tt_ns: int, hemisphere: Hemisphere) -> Season:
    """Return the astronomical season at ``tt_ns`` in ``hemisphere``."""
    quadrant, _ = _quadrant(tt_ns)
    return season_starting_at(SolarEvent(quadrant), hemisphere)
