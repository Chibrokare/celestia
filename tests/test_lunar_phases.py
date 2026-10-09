"""Tests of celestia.astro.lunar_phases.

References:
- JPL Horizons (DE441): apparent longitudes of the Moon and the Sun at the 616
  phase instants computed on 2026-10-09 (every 10th lunation, four phases,
  1976-2100). The time error of an instant is the elongation residual divided
  by the elongation rate. Measured: <= 0.72 s (1976-2026), <= 3.43 s
  (2026-2100, predicted Earth orientation in Horizons).
- JPL Horizons illuminated fraction (quantity 10), 120 epochs 1975-2100.
  Measured: <= 0.003 percentage point.
- USNO "Moon phases" API 2000-2030, UT to the minute: consistency check.
"""

import json
import math

import pytest

from celestia.astro import angle_events
from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.julian import JulianDay, tt_ns_from_jde, tt_ns_from_tt_calendar
from celestia.astro.lunar_phases import (
    PRINCIPAL_PHASE_WINDOW_NS,
    LunarPhase,
    PhaseName,
    elongation_rad,
    illuminated_fraction,
    lunar_phase_tt_ns,
    moon_age_ns,
    next_lunar_phase,
    phase_name,
    previous_lunar_phase,
)
from celestia.astro.timescales import utc_from_calendar, utc_to_tt_ns
from tests.references import REFERENCES, HorizonsMoonRow, horizons_moon, horizons_phases

EOP_DATA_END_JD = 2_461_321
HORIZONS_TOLERANCE_S = {True: 1.0, False: 4.0}  # observed EOP / predicted
ILLUMINATION_TOLERANCE_PERCENT = 0.005
USNO_TOLERANCE_S = 60.0
USNO_YEARS = (2000, 2013, 2026, 2030)
RESOLVE_EVERY = 8
RESOLVE_TOLERANCE_NS = 2 * angle_events.CONVERGENCE_TOLERANCE_NS
HOUR_NS = 3_600 * NS_PER_S
PHASES = horizons_phases()


def _rate_rad_per_ns(tt_ns: int) -> float:
    return ((elongation_rad(tt_ns + HOUR_NS) - elongation_rad(tt_ns - HOUR_NS)) % (2 * math.pi)) / (
        2 * HOUR_NS
    )


def _phase_of(moon_deg: float, sun_deg: float) -> LunarPhase:
    return LunarPhase(round(((moon_deg - sun_deg) % 360) / 90) % 4)


@pytest.mark.parametrize(("jd", "moon_deg", "sun_deg"), PHASES)
def test_instants_against_horizons(jd: JulianDay, moon_deg: float, sun_deg: float) -> None:
    epoch_ns = tt_ns_from_jde(jd)
    phase = _phase_of(moon_deg, sun_deg)
    residual_rad = math.radians((moon_deg - sun_deg - 90 * phase + 180) % 360 - 180)
    error_s = residual_rad / _rate_rad_per_ns(epoch_ns) / NS_PER_S
    assert abs(error_s) < HORIZONS_TOLERANCE_S[jd.day < EOP_DATA_END_JD]


@pytest.mark.parametrize(("jd", "moon_deg", "sun_deg"), PHASES[::RESOLVE_EVERY])
def test_solver_reproduces_reference_epochs(jd: JulianDay, moon_deg: float, sun_deg: float) -> None:
    epoch_ns = tt_ns_from_jde(jd)
    phase = _phase_of(moon_deg, sun_deg)
    found = lunar_phase_tt_ns(phase, epoch_ns - 2 * NS_PER_DAY)
    assert abs(found - epoch_ns) <= RESOLVE_TOLERANCE_NS


def test_phase_reference_coverage() -> None:
    assert len(PHASES) == 616
    assert {_phase_of(m, s) for _, m, s in PHASES} == set(LunarPhase)
    assert max(jd.day for jd, _, _ in PHASES) >= 2_487_000  # close to 2100


@pytest.mark.parametrize("row", horizons_moon(), ids=lambda r: f"JD{r.jd.day}")
def test_illuminated_fraction_against_horizons(row: HorizonsMoonRow) -> None:
    fraction = illuminated_fraction(tt_ns_from_jde(row.jd))
    assert fraction * 100 == pytest.approx(
        row.illuminated_percent, abs=ILLUMINATION_TOLERANCE_PERCENT
    )


_USNO_PHASES = {
    "New Moon": LunarPhase.NEW_MOON,
    "First Quarter": LunarPhase.FIRST_QUARTER,
    "Full Moon": LunarPhase.FULL_MOON,
    "Last Quarter": LunarPhase.LAST_QUARTER,
}


def _usno_phases() -> list[tuple[str, LunarPhase, int]]:
    data = json.loads((REFERENCES / "usno_moon_phases_2000_2030.json").read_text(encoding="ascii"))
    events = []
    for year in data["years"]:
        if year["phasedata"][0]["year"] not in USNO_YEARS:
            continue
        for item in year["phasedata"]:
            hour, minute = (int(v) for v in item["time"].split(":"))
            utc = utc_from_calendar(item["year"], item["month"], item["day"], hour, minute, 0)
            label = f"{item['year']}-{item['month']:02d}-{item['day']:02d} {item['phase']}"
            events.append((label, _USNO_PHASES[item["phase"]], utc_to_tt_ns(utc)))
    return events


@pytest.mark.parametrize(("label", "phase", "usno_tt_ns"), _usno_phases())
def test_instants_against_usno(label: str, phase: LunarPhase, usno_tt_ns: int) -> None:
    found = lunar_phase_tt_ns(phase, usno_tt_ns)
    assert abs(found - usno_tt_ns) / NS_PER_S <= USNO_TOLERANCE_S, label


def test_sequence_and_age() -> None:
    tt_ns = tt_ns_from_tt_calendar(2026, 10, 9, 12 * HOUR_NS)
    new_moon = previous_lunar_phase(tt_ns, LunarPhase.NEW_MOON)
    assert moon_age_ns(tt_ns) == tt_ns - new_moon.tt_ns
    current = new_moon
    for expected in (1, 2, 3, 0):
        following = next_lunar_phase(current.tt_ns + NS_PER_S)
        assert following.phase == expected
        assert 5.5 * NS_PER_DAY < following.tt_ns - current.tt_ns < 9.0 * NS_PER_DAY
        current = following
    assert 29.2 * NS_PER_DAY < current.tt_ns - new_moon.tt_ns < 29.9 * NS_PER_DAY
    full = next_lunar_phase(tt_ns, LunarPhase.FULL_MOON)
    assert full.tt_ns > tt_ns
    assert previous_lunar_phase(full.tt_ns + NS_PER_S, LunarPhase.FULL_MOON).tt_ns == pytest.approx(
        full.tt_ns, abs=RESOLVE_TOLERANCE_NS
    )


def test_phase_names_around_events() -> None:
    full = next_lunar_phase(tt_ns_from_tt_calendar(2026, 10, 9), LunarPhase.FULL_MOON)
    window = PRINCIPAL_PHASE_WINDOW_NS
    assert phase_name(full.tt_ns) is PhaseName.FULL_MOON
    assert phase_name(full.tt_ns - window + HOUR_NS) is PhaseName.FULL_MOON
    assert phase_name(full.tt_ns + window - HOUR_NS) is PhaseName.FULL_MOON
    assert phase_name(full.tt_ns - window - HOUR_NS) is PhaseName.WAXING_GIBBOUS
    assert phase_name(full.tt_ns + window + HOUR_NS) is PhaseName.WANING_GIBBOUS
    new = next_lunar_phase(full.tt_ns, LunarPhase.NEW_MOON)
    assert phase_name(new.tt_ns - 3 * NS_PER_DAY) is PhaseName.WANING_CRESCENT
    assert phase_name(new.tt_ns + 3 * NS_PER_DAY) is PhaseName.WAXING_CRESCENT


def test_illuminated_fraction_bounds() -> None:
    full = next_lunar_phase(tt_ns_from_tt_calendar(2026, 1, 1), LunarPhase.FULL_MOON)
    new = next_lunar_phase(full.tt_ns, LunarPhase.NEW_MOON)
    assert 0.99 < illuminated_fraction(full.tt_ns) <= 1.0
    assert 0.0 <= illuminated_fraction(new.tt_ns) < 0.01
