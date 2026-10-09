"""Phases, illuminated fraction and age of the Moon (Meeus ch. 48 and 49; D-018).

* Principal phases (Meeus ch. 49): instants at which the excess of the
  apparent geocentric longitude of the Moon over that of the Sun (the
  elongation in longitude) equals 0, 90, 180 or 270 degrees. Solved by
  ``angle_events.solve_angle`` on ``moon_apparent`` and ``sun_apparent``,
  not by the mean-phase series of ch. 49 (D-032).
* Illuminated fraction (Meeus ch. 48, eq. 48.1 to 48.3), from the apparent
  geocentric positions of the Moon and the Sun.
* Age: time elapsed since the previous New Moon.
* Phase name: a principal phase is named within +/-12 h of its instant
  (D-033); otherwise crescent or gibbous, waxing or waning.
"""

import math
from enum import Enum, IntEnum
from typing import Final, NamedTuple

from celestia.astro.angle_events import solve_angle
from celestia.astro.constants import ASTRONOMICAL_UNIT_KM, NS_PER_DAY
from celestia.astro.moon import moon_apparent
from celestia.astro.sun import sun_apparent

_TWO_PI: Final = 2.0 * math.pi
_QUARTER_RAD: Final = math.pi / 2.0
# Mean synodic month, Meeus eq. 49.1; used for the initial estimate only.
_SEED_RATE_RAD_PER_NS: Final = _TWO_PI / (29.530588861 * NS_PER_DAY)
MAX_ESTIMATE_DISTANCE_NS: Final = 3 * NS_PER_DAY
"""Largest accepted distance between the estimate and the phase found."""
PRINCIPAL_PHASE_WINDOW_NS: Final = NS_PER_DAY // 2
"""A principal phase is named within this time of its instant (D-033)."""


class LunarPhase(IntEnum):
    """Principal phases; the value times 90 deg is the elongation in longitude."""

    NEW_MOON = 0
    FIRST_QUARTER = 1
    FULL_MOON = 2
    LAST_QUARTER = 3

    @property
    def elongation_rad(self) -> float:
        """Moon minus Sun apparent longitude at the phase, radians."""
        return self.value * _QUARTER_RAD


class PhaseName(Enum):
    """Displayed phase: the four principal phases and the four intermediate states."""

    NEW_MOON = "new_moon"
    WAXING_CRESCENT = "waxing_crescent"
    FIRST_QUARTER = "first_quarter"
    WAXING_GIBBOUS = "waxing_gibbous"
    FULL_MOON = "full_moon"
    WANING_GIBBOUS = "waning_gibbous"
    LAST_QUARTER = "last_quarter"
    WANING_CRESCENT = "waning_crescent"


class LunarPhaseInstant(NamedTuple):
    """A principal phase and its instant (TT, ns since J2000.0)."""

    phase: LunarPhase
    tt_ns: int


_PRINCIPAL_NAMES: Final = (
    PhaseName.NEW_MOON,
    PhaseName.FIRST_QUARTER,
    PhaseName.FULL_MOON,
    PhaseName.LAST_QUARTER,
)
_INTERMEDIATE_NAMES: Final = (
    PhaseName.WAXING_CRESCENT,
    PhaseName.WAXING_GIBBOUS,
    PhaseName.WANING_GIBBOUS,
    PhaseName.WANING_CRESCENT,
)


def elongation_rad(tt_ns: int) -> float:
    """Return apparent longitude of the Moon minus that of the Sun, in [0, 2 pi)."""
    return (moon_apparent(tt_ns).longitude_rad - sun_apparent(tt_ns).longitude_rad) % _TWO_PI


def illuminated_fraction(tt_ns: int) -> float:
    """Return the illuminated fraction k of the Moon's disk, in [0, 1].

    Meeus eq. 48.2 (cos psi = cos beta cos(lambda - lambda0)), eq. 48.3
    (phase angle i, written with atan2) and eq. 48.1 (k = (1 + cos i) / 2).
    """
    moon = moon_apparent(tt_ns)
    sun = sun_apparent(tt_ns)
    cos_psi = math.cos(moon.latitude_rad) * math.cos(moon.longitude_rad - sun.longitude_rad)
    psi = math.acos(max(-1.0, min(1.0, cos_psi)))
    sun_distance_km = sun.radius_au * ASTRONOMICAL_UNIT_KM
    phase_angle = math.atan2(
        sun_distance_km * math.sin(psi), moon.distance_km - sun_distance_km * math.cos(psi)
    )
    return (1.0 + math.cos(phase_angle)) / 2.0


def lunar_phase_tt_ns(phase: LunarPhase, estimate_tt_ns: int) -> int:
    """Return the instant of ``phase`` near ``estimate_tt_ns``.

    Raises:
        ConvergenceError: If the iteration fails or the estimate is more than
            MAX_ESTIMATE_DISTANCE_NS from the phase.
    """
    return solve_angle(
        elongation_rad, phase.elongation_rad, estimate_tt_ns, MAX_ESTIMATE_DISTANCE_NS, phase.name
    )


def _quadrant(tt_ns: int) -> tuple[int, float]:
    elongation = elongation_rad(tt_ns)
    return int(elongation // _QUARTER_RAD) % 4, elongation


def next_lunar_phase(tt_ns: int, phase: LunarPhase | None = None) -> LunarPhaseInstant:
    """Return the first principal phase after ``tt_ns`` (of kind ``phase`` if given).

    "After" holds to within ``angle_events.CONVERGENCE_TOLERANCE_NS``.
    """
    quadrant, elongation = _quadrant(tt_ns)
    target = LunarPhase((quadrant + 1) % 4) if phase is None else phase
    remaining_rad = (target.elongation_rad - elongation) % _TWO_PI
    estimate = tt_ns + round(remaining_rad / _SEED_RATE_RAD_PER_NS)
    return LunarPhaseInstant(target, lunar_phase_tt_ns(target, estimate))


def previous_lunar_phase(tt_ns: int, phase: LunarPhase | None = None) -> LunarPhaseInstant:
    """Return the last principal phase at or before ``tt_ns`` (of kind ``phase`` if given)."""
    quadrant, elongation = _quadrant(tt_ns)
    target = LunarPhase(quadrant) if phase is None else phase
    elapsed_rad = (elongation - target.elongation_rad) % _TWO_PI
    estimate = tt_ns - round(elapsed_rad / _SEED_RATE_RAD_PER_NS)
    return LunarPhaseInstant(target, lunar_phase_tt_ns(target, estimate))


def moon_age_ns(tt_ns: int) -> int:
    """Return the time elapsed since the previous New Moon, nanoseconds."""
    return tt_ns - previous_lunar_phase(tt_ns, LunarPhase.NEW_MOON).tt_ns


def phase_name(tt_ns: int) -> PhaseName:
    """Return the displayed phase at ``tt_ns`` (D-033)."""
    previous = previous_lunar_phase(tt_ns)
    if tt_ns - previous.tt_ns <= PRINCIPAL_PHASE_WINDOW_NS:
        return _PRINCIPAL_NAMES[previous.phase]
    following = next_lunar_phase(tt_ns)
    if following.tt_ns - tt_ns <= PRINCIPAL_PHASE_WINDOW_NS:
        return _PRINCIPAL_NAMES[following.phase]
    return _INTERMEDIATE_NAMES[previous.phase]
