"""Tests of celestia.astro.julian.

References:
- MJD = JD - 2 400 000.5 (IAU 1973); MJD of 1972-01-01 = 41 317 (IERS
  Leap_Second.dat).
- JD / calendar pairs of IMCCE vsop87.chk (Gregorian dates only).
"""

import pytest

from celestia.astro.constants import NS_PER_DAY
from celestia.astro.julian import (
    JulianDay,
    jde_from_tt_ns,
    julian_centuries,
    julian_millennia,
    tt_ns_from_jde,
    tt_ns_from_tt_calendar,
)
from tests.references import ChkEntry, vsop87_chk_earth

HALF_DAY_NS = NS_PER_DAY // 2
FIRST_GREGORIAN_YEAR = 1583


def test_j2000() -> None:
    assert jde_from_tt_ns(0) == JulianDay(2_451_545, 0)
    assert tt_ns_from_tt_calendar(2000, 1, 1, HALF_DAY_NS) == 0


def test_mjd_relation() -> None:
    tt_ns = tt_ns_from_tt_calendar(1972, 1, 1)
    # MJD 41317.0 = JD 2441317.5: Julian day 2441317, half a day after its noon.
    assert jde_from_tt_ns(tt_ns) == JulianDay(2_441_317, HALF_DAY_NS)


@pytest.mark.parametrize(
    "entry",
    [e for e in vsop87_chk_earth() if e.date[0] >= FIRST_GREGORIAN_YEAR],
    ids=lambda e: f"{e.date}",
)
def test_imcce_calendar_pairs(entry: ChkEntry) -> None:
    year, month, day = entry.date
    tt_ns = tt_ns_from_tt_calendar(year, month, day, HALF_DAY_NS)  # 12h TDB
    assert jde_from_tt_ns(tt_ns) == entry.jd


@pytest.mark.parametrize("tt_ns", [0, 1, -1, 123_456_789_012_345_678, -987_654_321_098_765])
def test_round_trip(tt_ns: int) -> None:
    jde = jde_from_tt_ns(tt_ns)
    assert 0 <= jde.fraction_ns < NS_PER_DAY
    assert tt_ns_from_jde(jde) == tt_ns


def test_time_arguments() -> None:
    one_century_ns = 36_525 * NS_PER_DAY
    assert julian_centuries(one_century_ns) == 1.0
    assert julian_millennia(one_century_ns) == 0.1
    assert julian_centuries(-one_century_ns // 2) == -0.5


def test_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="fraction_ns"):
        tt_ns_from_jde(JulianDay(2_451_545, NS_PER_DAY))
    with pytest.raises(ValueError, match="tod_ns"):
        tt_ns_from_tt_calendar(2000, 1, 1, -1)
