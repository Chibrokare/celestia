"""Tests of celestia.astro.horizon (Sun seen from a place, shadow, solar estimate; D-056).

References: Meeus examples 12.a, 12.b (sidereal time) and 13.b (horizontal
coordinates); JPL Horizons refracted azimuth and elevation of the Sun at
Sainte-Marie and Paris, 2026, every 61 h (docs/references/horizons_sun_azel_*.txt).
"""

import math
import re

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.horizon import (
    apparent_sidereal_deg,
    estimate_from_shadow,
    horizontal,
    mean_sidereal_deg,
    refraction_deg,
    sun_position,
)
from celestia.astro.timescales import tt_ns_to_utc, utc_from_calendar, utc_to_tt_ns
from celestia.calendar.gregorian import days_from_civil
from tests.references import REFERENCES

_MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MONTHS = {name: index + 1 for index, name in enumerate(_MONTH_NAMES)}
SITES = {"stemarie": (-16.83333, 49.91666), "paris": (48.8363, 2.3375)}
ROW = re.compile(r"^ (\d{4})-(\w{3})-(\d{2}) (\d{2}):(\d{2}) .{3}\s+([\d.]+)\s+(-?[\d.]+)$")


def _rows(site: str) -> list[tuple[int, int, int, int, int, float, float]]:
    text = (REFERENCES / f"horizons_sun_azel_{site}.txt").read_text(encoding="ascii")
    body = text.split("$$SOE")[1].split("$$EOE")[0]
    rows = []
    for line in body.splitlines():
        match = ROW.match(line)
        if match:
            y, mon, d, h, mi, az, el = match.groups()
            rows.append((int(y), MONTHS[mon], int(d), int(h), int(mi), float(az), float(el)))
    return rows


def test_mean_sidereal_time_meeus_12() -> None:
    expected_a = (13 + 10 / 60 + 46.3668 / 3600) * 15
    assert mean_sidereal_deg(utc_from_calendar(1987, 4, 10, 0, 0, 0, 0)) == pytest.approx(
        expected_a, abs=1e-6
    )
    assert mean_sidereal_deg(utc_from_calendar(1987, 4, 10, 19, 21, 0, 0)) == pytest.approx(
        128.7378734, abs=1e-6
    )


def test_apparent_sidereal_time_meeus_12a() -> None:
    utc = utc_from_calendar(1987, 4, 10, 0, 0, 0, 0)
    expected = (13 + 10 / 60 + 46.1351 / 3600) * 15  # 13h10m46.1351s
    assert apparent_sidereal_deg(utc, utc_to_tt_ns(utc)) == pytest.approx(expected, abs=2e-5)


def test_horizontal_meeus_13b() -> None:
    azimuth, altitude = horizontal(
        math.radians(347.3193375),
        math.radians(-6.719892),
        38 + 55 / 60 + 17 / 3600,
        -(77 + 3 / 60 + 56 / 3600),
        (8 + 34 / 60 + 56.853 / 3600) * 15,
    )
    assert (azimuth - 180) % 360 == pytest.approx(68.0337, abs=2e-4)  # Meeus counts from south
    assert altitude == pytest.approx(15.1249, abs=1e-4)


def test_refraction() -> None:
    assert refraction_deg(-2.0) == 0.0
    assert refraction_deg(90.0) == pytest.approx(0.0, abs=1e-4)
    # Saemundsson at a true altitude of 0: 1.02' / tan(10.3 / 5.11 deg) = 28.98'.
    assert refraction_deg(0.0) * 60 == pytest.approx(28.98, abs=0.01)


@pytest.mark.parametrize("site", sorted(SITES))
def test_against_horizons(site: str) -> None:
    latitude, longitude = SITES[site]
    rows = _rows(site)
    assert len(rows) == 144
    checked = 0
    for y, mon, d, h, mi, azimuth, elevation in rows:
        position = sun_position(utc_from_calendar(y, mon, d, h, mi, 0, 0), latitude, longitude)
        if elevation < 5.0:
            continue
        checked += 1
        assert position.altitude_deg == pytest.approx(elevation, abs=0.01)
        if elevation < 85.0:  # azimuth is ill-defined near the zenith
            assert position.azimuth_deg == pytest.approx(azimuth, abs=0.01)
    assert checked > 40


def test_shadow() -> None:
    position = sun_position(utc_from_calendar(2026, 10, 10, 6, 0, 0, 0), -16.83333, 49.91666)
    assert position.shadow_azimuth_deg == pytest.approx((position.azimuth_deg + 180) % 360)
    assert position.shadow_ratio == pytest.approx(1 / math.tan(math.radians(position.altitude_deg)))
    night = sun_position(utc_from_calendar(2026, 10, 10, 18, 0, 0, 0), -16.83333, 49.91666)
    assert night.shadow_ratio is None


@pytest.mark.parametrize(("hour", "morning"), [(5, True), (9, False), (12, False)])
def test_estimate_round_trip(hour: int, morning: bool) -> None:
    latitude, longitude = SITES["stemarie"]
    utc = utc_from_calendar(2026, 10, 10, hour, 0, 0, 0)
    ratio = sun_position(utc, latitude, longitude).shadow_ratio
    assert ratio is not None
    local_day = days_from_civil(2026, 10, 10)
    estimate = estimate_from_shadow(local_day, 180, latitude, longitude, ratio, 0.01, morning)
    assert estimate is not None
    assert abs(estimate.tt_ns - utc_to_tt_ns(utc)) < 2 * NS_PER_S
    assert 30 * NS_PER_S < estimate.uncertainty_ns < 15 * 60 * NS_PER_S
    assert (estimate.tt_ns < estimate.solar_noon_tt_ns) is morning


def test_estimate_edge_cases() -> None:
    latitude, longitude = SITES["stemarie"]
    day = days_from_civil(2026, 10, 10)
    assert estimate_from_shadow(day, 180, latitude, longitude, 0.01, 0.0, True) is None  # too short
    # Measurement so imprecise that the ratio may be zero: bounded by solar noon.
    wide = estimate_from_shadow(day, 180, latitude, longitude, 0.3, 0.5, True)
    assert wide is not None
    long_shadow = estimate_from_shadow(day, 180, latitude, longitude, 40.0, 100.0, False)
    assert long_shadow is not None
    assert tt_ns_to_utc(long_shadow.tt_ns).days == day
    with pytest.raises(ValueError, match="positive"):
        estimate_from_shadow(day, 180, latitude, longitude, -1.0, 0.0, True)
