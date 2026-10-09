"""Tests of celestia.astro.seasons.

References:
- JPL Horizons (DE441): apparent solar longitude at the 203 event instants
  computed for 1976-2026 (docs/references/horizons_sun_events.txt). The time
  error of each instant is the longitude residual divided by the solar
  motion. Measured on 2026-10-09: max 0.81 s.
- USNO "Earth's Seasons" API, 2000-2030, times in UT to the minute
  (docs/references/usno_seasons_2000_2030.json). Measured on 2026-10-09:
  deviations from -29.5 s to +41.4 s, beyond the 30 s rounding alone; USNO
  is therefore only a minute-level consistency check.
- Season labels: CONTEXT.md §5.1.
"""

import json
import math

import pytest

from celestia.astro import angle_events
from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.julian import tt_ns_from_jde, tt_ns_from_tt_calendar
from celestia.astro.seasons import (
    CONVERGENCE_TOLERANCE_NS,
    ConvergenceError,
    Hemisphere,
    Season,
    SolarEvent,
    current_season,
    hemisphere_from_latitude,
    next_solar_event,
    previous_solar_event,
    season_starting_at,
    solar_event_tt_ns,
)
from celestia.astro.sun import sun_apparent
from celestia.astro.timescales import utc_from_calendar, utc_to_tt_ns
from tests.references import REFERENCES, HorizonsLongitude, horizons_sun_events

HORIZONS_TOLERANCE_S = 1.0
USNO_TOLERANCE_S = 60.0
HOUR_NS = 3_600 * NS_PER_S
MIN_INTERVAL_DAYS = 88
MAX_INTERVAL_DAYS = 95


def _rate_arcsec_per_s(tt_ns: int) -> float:
    before = sun_apparent(tt_ns - HOUR_NS).longitude_rad
    after = sun_apparent(tt_ns + HOUR_NS).longitude_rad
    return math.degrees((after - before) % (2 * math.pi)) * 3600 / 7200


@pytest.mark.parametrize("row", horizons_sun_events(), ids=lambda r: f"JD{r.jd.day}")
def test_instants_against_horizons(row: HorizonsLongitude) -> None:
    epoch_ns = tt_ns_from_jde(row.jd)
    event = SolarEvent(round(row.longitude_deg / 90) % 4)
    residual_arcsec = ((row.longitude_deg - event.value * 90 + 180) % 360 - 180) * 3600
    true_ns = epoch_ns - residual_arcsec / _rate_arcsec_per_s(epoch_ns) * NS_PER_S
    computed_ns = solar_event_tt_ns(event, epoch_ns - 5 * NS_PER_DAY)
    assert abs(computed_ns - true_ns) / NS_PER_S < HORIZONS_TOLERANCE_S


def test_horizons_coverage() -> None:
    rows = horizons_sun_events()
    assert len(rows) == 203
    assert {round(r.longitude_deg / 90) % 4 for r in rows} == {0, 1, 2, 3}


def _usno_events() -> list[tuple[str, int]]:
    data = json.loads((REFERENCES / "usno_seasons_2000_2030.json").read_text(encoding="ascii"))
    events = []
    for year in data["years"]:
        for item in year["data"]:
            if item["phenom"] in ("Equinox", "Solstice"):
                hour, minute = (int(v) for v in item["time"].split(":"))
                utc = utc_from_calendar(item["year"], item["month"], item["day"], hour, minute, 0)
                label = f"{item['year']}-{item['month']:02d}-{item['day']:02d}"
                events.append((label, utc_to_tt_ns(utc)))
    return events


@pytest.mark.parametrize(("label", "usno_tt_ns"), _usno_events())
def test_instants_against_usno(label: str, usno_tt_ns: int) -> None:
    computed = next_solar_event(usno_tt_ns - 3 * NS_PER_DAY)
    assert abs(computed.tt_ns - usno_tt_ns) / NS_PER_S <= USNO_TOLERANCE_S, label


def test_usno_coverage() -> None:
    assert len(_usno_events()) == 124


def test_event_sequence() -> None:
    tt_ns = tt_ns_from_tt_calendar(2024, 1, 1)
    previous = next_solar_event(tt_ns)
    assert previous.event is SolarEvent.MARCH_EQUINOX
    for _ in range(12):
        current = next_solar_event(previous.tt_ns + NS_PER_S)
        assert current.event == (previous.event + 1) % 4
        interval_days = (current.tt_ns - previous.tt_ns) / NS_PER_DAY
        assert MIN_INTERVAL_DAYS < interval_days < MAX_INTERVAL_DAYS
        for instant, expected in (
            (previous_solar_event(current.tt_ns + NS_PER_S), current),
            (previous_solar_event(current.tt_ns - NS_PER_S), previous),
        ):
            assert instant.event is expected.event
            assert abs(instant.tt_ns - expected.tt_ns) < CONVERGENCE_TOLERANCE_NS
        previous = current


@pytest.mark.parametrize(
    ("event", "north", "south"),
    [
        (SolarEvent.MARCH_EQUINOX, Season.SPRING, Season.AUTUMN),
        (SolarEvent.JUNE_SOLSTICE, Season.SUMMER, Season.WINTER),
        (SolarEvent.SEPTEMBER_EQUINOX, Season.AUTUMN, Season.SPRING),
        (SolarEvent.DECEMBER_SOLSTICE, Season.WINTER, Season.SUMMER),
    ],
)
def test_season_labels(event: SolarEvent, north: Season, south: Season) -> None:
    assert season_starting_at(event, Hemisphere.NORTH) is north
    assert season_starting_at(event, Hemisphere.SOUTH) is south


def test_current_season() -> None:
    utc = utc_from_calendar(2026, 10, 9, 12, 0, 0)  # between Sept. equinox and Dec. solstice
    tt_ns = utc_to_tt_ns(utc)
    assert current_season(tt_ns, Hemisphere.NORTH) is Season.AUTUMN
    assert current_season(tt_ns, Hemisphere.SOUTH) is Season.SPRING


@pytest.mark.parametrize(
    ("latitude_deg", "expected"),
    [(90.0, Hemisphere.NORTH), (0.0, Hemisphere.NORTH), (-0.0, Hemisphere.NORTH),
     (-1e-9, Hemisphere.SOUTH), (-90.0, Hemisphere.SOUTH)],
)  # fmt: skip
def test_hemisphere(latitude_deg: float, expected: Hemisphere) -> None:
    assert hemisphere_from_latitude(latitude_deg) is expected


@pytest.mark.parametrize("latitude_deg", [90.000001, -90.5, math.nan, math.inf])
def test_hemisphere_rejects(latitude_deg: float) -> None:
    with pytest.raises(ValueError, match="latitude out of range"):
        hemisphere_from_latitude(latitude_deg)


def test_estimate_too_far() -> None:
    # From the September equinox, the nearest March equinox is about 6 months away.
    september = next_solar_event(tt_ns_from_tt_calendar(2026, 7, 1))
    assert september.event is SolarEvent.SEPTEMBER_EQUINOX
    with pytest.raises(ConvergenceError, match="too far"):
        solar_event_tt_ns(SolarEvent.MARCH_EQUINOX, september.tt_ns)


def test_iteration_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(angle_events, "MAX_ITERATIONS", 1)
    with pytest.raises(ConvergenceError, match="not converged"):
        solar_event_tt_ns(SolarEvent.MARCH_EQUINOX, tt_ns_from_tt_calendar(2026, 2, 15))
