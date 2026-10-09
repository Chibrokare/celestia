"""Tests of celestia.astro.moon and of the generated ELP2000-82B data.

References:
- Official IMCCE routine ELP82B_1 (docs/references/elp82b/elp82b_1.f),
  compiled with gfortran 13.3 (-std=legacy -fno-automatic) and run by
  driver.f on driver_input.txt; output in driver_output.txt (X, Y, Z km,
  J2000 ecliptic).
- JPL Horizons (DE441): apparent ecliptic longitude and latitude of date
  (quantity 31) and geometric distance (vectors table), 120 epochs 1975-2100.

Measured on 2026-10-09 (D-031):
- port vs ELP82B_1: 7e-7 km;
- longitude: <= 0.35" (1975-2026), <= 1.45" (2026-2100);
- latitude: <= 0.12"; distance: <= 0.044 km (1975-2026), <= 0.19 km (2100).
Beyond 2026-10-08 Horizons uses predicted Earth orientation parameters:
the wider tolerance after that date covers both ELP drift and predictions.
"""

import math

import pytest

from celestia.astro import elp82b_data
from celestia.astro.constants import ARCSEC_PER_RAD, NS_PER_S
from celestia.astro.julian import JulianDay, julian_centuries, tt_ns_from_jde
from celestia.astro.moon import (
    general_precession_rad,
    moon_apparent,
    moon_elp,
    moon_geometric,
    moon_j2000_rectangular,
)
from celestia.astro.nutation import nutation
from tests.references import (
    REFERENCES,
    HorizonsMoonRow,
    horizons_moon,
    horizons_moon_distances,
)

PORT_TOLERANCE_KM = 1e-5
EOP_DATA_END_JD = 2_461_321  # Horizons EOP coverage ends 2026-10-08
LONGITUDE_TOLERANCE_ARCSEC = {True: 0.4, False: 1.6}  # observed EOP / predicted
LATITUDE_TOLERANCE_ARCSEC = 0.2
DISTANCE_TOLERANCE_KM = {True: 0.05, False: 0.25}


def _driver_rows() -> list[tuple[float, tuple[float, float, float]]]:
    rows = []
    for line in (REFERENCES / "elp82b" / "driver_output.txt").read_text().splitlines():
        fields = line.split()
        rows.append((float(fields[0]), (float(fields[1]), float(fields[2]), float(fields[3]))))
    return rows


def test_term_count_matches_source_files() -> None:
    expected = sum(
        1
        for index in range(1, 37)
        for line in (REFERENCES / "elp82b" / f"ELP{index}").read_text().splitlines()[1:]
        if line.strip()
    )
    assert elp82b_data.TERM_COUNT == expected == 37_872


@pytest.mark.parametrize(("jd", "expected"), _driver_rows(), ids=lambda v: f"{v}")
def test_port_against_official_routine(jd: float, expected: tuple[float, float, float]) -> None:
    computed = moon_j2000_rectangular((jd - 2_451_545.0) / 36_525.0)
    for value, reference in zip(computed, expected, strict=True):
        assert value == pytest.approx(reference, abs=PORT_TOLERANCE_KM)


def _arcsec(delta_deg: float) -> float:
    return ((delta_deg + 180.0) % 360.0 - 180.0) * 3600.0


@pytest.mark.parametrize("row", horizons_moon(), ids=lambda r: f"JD{r.jd.day}")
def test_apparent_against_horizons(row: HorizonsMoonRow) -> None:
    observed = row.jd.day < EOP_DATA_END_JD
    moon = moon_apparent(tt_ns_from_jde(row.jd))
    assert (
        abs(_arcsec(math.degrees(moon.longitude_rad) - row.longitude_deg))
        < (LONGITUDE_TOLERANCE_ARCSEC[observed])
    )
    assert abs(_arcsec(math.degrees(moon.latitude_rad) - row.latitude_deg)) < (
        LATITUDE_TOLERANCE_ARCSEC
    )


@pytest.mark.parametrize(("jd", "distance_km"), horizons_moon_distances())
def test_distance_against_horizons(jd: JulianDay, distance_km: float) -> None:
    observed = jd.day < EOP_DATA_END_JD
    computed = moon_geometric(tt_ns_from_jde(jd)).distance_km
    assert computed == pytest.approx(distance_km, abs=DISTANCE_TOLERANCE_KM[observed])


def test_reference_coverage() -> None:
    rows = horizons_moon()
    assert len(rows) == 120
    assert {int(r.longitude_deg // 45) for r in rows} == set(range(8))
    assert max(r.jd.day for r in rows) >= 2_488_069  # 2100


def test_apparent_chain() -> None:
    tt_ns = tt_ns_from_jde(horizons_moon()[0].jd)
    t = julian_centuries(tt_ns)
    distance = moon_geometric(tt_ns).distance_km
    retarded_ns = tt_ns - round(distance / 299_792.458 * NS_PER_S)
    expected = (
        moon_elp(julian_centuries(retarded_ns)).longitude_rad
        + general_precession_rad(julian_centuries(retarded_ns))
        + nutation(t).longitude_rad
    ) % (2 * math.pi)
    apparent = moon_apparent(tt_ns)
    assert apparent.longitude_rad == pytest.approx(expected, abs=1e-12)
    assert apparent.distance_km == distance
    assert 0.0 <= apparent.longitude_rad < 2 * math.pi


def test_general_precession_erfa_value() -> None:
    # docs/references/erfa/t_p06e.c: eraP06e(2400000.5, 52541.0) -> pa.
    source = (REFERENCES / "erfa" / "t_p06e.c").read_text(encoding="ascii")
    assert "eraP06e(2400000.5, 52541.0" in source
    assert "vvd(pa, 0.6651637681381016288e-3, 1e-14" in source
    t = (2_452_541.5 - 2_451_545.0) / 36_525.0
    assert general_precession_rad(t) == pytest.approx(0.6651637681381016288e-3, abs=1e-14)
    assert general_precession_rad(1.0) * ARCSEC_PER_RAD == pytest.approx(5029.9, abs=0.1)
