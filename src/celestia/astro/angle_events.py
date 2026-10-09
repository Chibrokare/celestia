"""Instant at which a geocentric angle reaches a target value (D-018).

Shared by ``astro.seasons`` (apparent solar longitude) and
``astro.lunar_phases`` (elongation of the Moon). Secant iteration started
from the estimate and the estimate + 1 h, stopped when the correction is
below :data:`CONVERGENCE_TOLERANCE_NS`. The secant needs one position
evaluation per iteration instead of three for Newton with a central
numerical derivative.
"""

import math
from collections.abc import Callable
from typing import Final

from celestia.astro.constants import NS_PER_S

CONVERGENCE_TOLERANCE_NS: Final = NS_PER_S // 10
"""Stop when the correction is below 0.1 s."""

MAX_ITERATIONS = 10
"""Iteration limit (module attribute so that tests can lower it)."""

_START_STEP_NS: Final = 3_600 * NS_PER_S
# A converged root has a residual of a few microradians at most; a spurious
# root at the +/-pi wrap of the offset has a residual near pi.
_ROOT_RESIDUAL_LIMIT_RAD: Final = 1e-6
_TWO_PI: Final = 2.0 * math.pi

AngleFunction = Callable[[int], float]


class ConvergenceError(RuntimeError):
    """Raised when the iteration does not converge, or converges too far away."""


def wrapped_offset_rad(angle_rad: float, target_rad: float) -> float:
    """Return ``angle - target`` wrapped to [-pi, pi)."""
    return (angle_rad - target_rad + math.pi) % _TWO_PI - math.pi


def solve_angle(
    angle: AngleFunction,
    target_rad: float,
    estimate_tt_ns: int,
    max_distance_ns: int,
    label: str,
) -> int:
    """Return the instant (TT ns since J2000.0) at which ``angle`` equals ``target_rad``.

    Args:
        angle: Angle in radians as a function of TT (ns since J2000.0).
        target_rad: Target value of the angle.
        estimate_tt_ns: Initial estimate.
        max_distance_ns: Largest accepted distance between estimate and result.
        label: Event name used in error messages.

    The result is defined to within CONVERGENCE_TOLERANCE_NS.

    Raises:
        ConvergenceError: If the correction stays above the tolerance after
            MAX_ITERATIONS iterations, or if the root found is not valid or is
            farther than ``max_distance_ns`` from the estimate.
    """

    def offset(tt_ns: int) -> float:
        return wrapped_offset_rad(angle(tt_ns), target_rad)

    previous_ns, previous_offset = estimate_tt_ns, offset(estimate_tt_ns)
    tt_ns = estimate_tt_ns + _START_STEP_NS
    current_offset = offset(tt_ns)
    for _ in range(MAX_ITERATIONS):
        if current_offset == previous_offset:
            raise ConvergenceError(f"{label}: zero rate at {tt_ns} ns")
        rate = (current_offset - previous_offset) / (tt_ns - previous_ns)
        correction_ns = round(current_offset / rate)
        previous_ns, previous_offset = tt_ns, current_offset
        tt_ns -= correction_ns
        current_offset = offset(tt_ns)
        if abs(correction_ns) < CONVERGENCE_TOLERANCE_NS:
            if (
                abs(current_offset) > _ROOT_RESIDUAL_LIMIT_RAD
                or abs(tt_ns - estimate_tt_ns) > max_distance_ns
            ):
                raise ConvergenceError(f"{label}: estimate too far from the event")
            return tt_ns
    raise ConvergenceError(f"{label} not converged from {estimate_tt_ns} ns")
