"""Apparent Sun against JPL Horizons (DE441).

Reference: docs/references/horizons_sun_apparent.txt (query in
horizons_sun_apparent.query.txt): geocentric apparent ecliptic longitude and
latitude of date (quantity 31) and distance (quantity 20), at TT epochs.

Horizons applies observed IERS pole offsets up to its EOP coverage
(2026-10-08) and frozen predictions beyond; only epochs inside that coverage
are a measure of truth. Measured on 2026-10-09: max deviation 0.034" in
longitude (about 0.8 s on an equinox instant), 0.020" in latitude.
"""

import math

import pytest

from celestia.astro.constants import ARCSEC_PER_RAD
from celestia.astro.julian import julian_centuries, tt_ns_from_jde
from celestia.astro.nutation import nutation
from celestia.astro.sun import sun_apparent, sun_geometric
from tests.references import HorizonsRow, horizons_sun

LONGITUDE_TOLERANCE_ARCSEC = 0.04
LATITUDE_TOLERANCE_ARCSEC = 0.025
DISTANCE_TOLERANCE_AU = 1e-7
EOP_DATA_END_JD = 2_461_321  # Horizons EOP coverage ends 2026-10-08
OBSERVED = [row for row in horizons_sun() if row.jd.day < EOP_DATA_END_JD]


def _arcsec(delta_deg: float) -> float:
    return ((delta_deg + 180.0) % 360.0 - 180.0) * 3600.0


def test_reference_coverage() -> None:
    assert len(OBSERVED) >= 30
    sectors = {int(row.longitude_deg // 45) for row in OBSERVED}
    assert sectors == set(range(8))


@pytest.mark.parametrize("row", OBSERVED, ids=lambda r: f"JD{r.jd.day}")
def test_against_horizons(row: HorizonsRow) -> None:
    sun = sun_apparent(tt_ns_from_jde(row.jd))
    assert abs(_arcsec(math.degrees(sun.longitude_rad) - row.longitude_deg)) < (
        LONGITUDE_TOLERANCE_ARCSEC
    )
    assert abs(_arcsec(math.degrees(sun.latitude_rad) - row.latitude_deg)) < (
        LATITUDE_TOLERANCE_ARCSEC
    )
    assert sun.radius_au == pytest.approx(row.distance_au, abs=DISTANCE_TOLERANCE_AU)


def test_apparent_minus_geometric() -> None:
    tt_ns = tt_ns_from_jde(OBSERVED[0].jd)
    geometric, apparent = sun_geometric(tt_ns), sun_apparent(tt_ns)
    expected = nutation(julian_centuries(tt_ns)).longitude_rad - 20.4898 / (
        geometric.radius_au * ARCSEC_PER_RAD
    )
    assert apparent.longitude_rad - geometric.longitude_rad == pytest.approx(expected, abs=1e-15)
    assert apparent.latitude_rad == geometric.latitude_rad
    assert 0.0 <= apparent.longitude_rad < 2 * math.pi
