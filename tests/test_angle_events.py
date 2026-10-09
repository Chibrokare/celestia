"""Tests of celestia.astro.angle_events (error paths; nominal paths via seasons and phases)."""

import math

import pytest

from celestia.astro.angle_events import ConvergenceError, solve_angle, wrapped_offset_rad
from celestia.astro.constants import NS_PER_DAY


def test_linear_angle() -> None:
    rate = 2 * math.pi / (365 * NS_PER_DAY)
    found = solve_angle(lambda t: (t * rate) % (2 * math.pi), 1.0, 0, 400 * NS_PER_DAY, "linear")
    assert found == pytest.approx(1.0 / rate, abs=100_000_000)


def test_zero_rate() -> None:
    with pytest.raises(ConvergenceError, match="zero rate"):
        solve_angle(lambda _: 0.5, 1.0, 0, NS_PER_DAY, "constant")


@pytest.mark.parametrize(
    ("angle", "target", "expected"),
    [(0.1, 0.0, 0.1), (6.2, 0.0, 6.2 - 2 * math.pi), (math.pi, 0.0, -math.pi)],
)
def test_wrapped_offset(angle: float, target: float, expected: float) -> None:
    assert wrapped_offset_rad(angle, target) == pytest.approx(expected)
