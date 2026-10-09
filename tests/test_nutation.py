"""Tests of celestia.astro.nutation.

References: ERFA eraNut80 (table, docs/references/erfa/nut80.c) and its test
t_nut80 (docs/references/erfa/t_nut80.c); ERFA eraPr00 / eraBi00 constants.
"""

import re

import pytest

from celestia.astro import nutation as nutation_module
from celestia.astro.constants import ARCSEC_PER_RAD, NS_PER_DAY
from celestia.astro.julian import JulianDay, julian_centuries, tt_ns_from_jde
from celestia.astro.nutation import equinox_correction_rad, nutation
from tests.references import REFERENCES

# t_nut80 tolerance.
TOLERANCE_RAD = 1e-13


def test_table_matches_erfa() -> None:
    source = (REFERENCES / "erfa" / "nut80.c").read_text(encoding="ascii")
    number = r"(-?\d+(?:\.\d+)?)"
    rows = re.findall(r"\{\s*" + r",\s*".join([number] * 9) + r"\s*\}", source)
    expected = [tuple(int(v) for v in r[:5]) + tuple(float(v) for v in r[5:]) for r in rows]
    assert len(expected) == 106
    assert list(nutation_module._TERMS) == expected


def test_erfa_reference_value() -> None:
    source = (REFERENCES / "erfa" / "t_nut80.c").read_text(encoding="ascii")
    date1, date2 = (float(v) for v in re.search(r"eraNut80\(([\d.]+), ([\d.]+)", source).groups())  # type: ignore[union-attr]
    dpsi, deps = (float(v) for v in re.findall(r"vvd\(d\w+,\s+([-\d.e]+)", source))
    assert (date1, date2) == (2400000.5, 53736.0)
    tt_ns = tt_ns_from_jde(JulianDay(2_453_736, NS_PER_DAY // 2))  # JD 2453736.5
    result = nutation(julian_centuries(tt_ns))
    assert result.longitude_rad == pytest.approx(dpsi, abs=TOLERANCE_RAD)
    assert result.obliquity_rad == pytest.approx(deps, abs=TOLERANCE_RAD)


def test_equinox_correction_matches_erfa_constants() -> None:
    sources = {
        name: (REFERENCES / "erfa" / name).read_text(encoding="ascii")
        for name in ("pr00.c", "bi00.c")
    }
    precor = float(re.search(r"PRECOR = ([-\d.]+)", sources["pr00.c"]).group(1))  # type: ignore[union-attr]
    dpbias = float(re.search(r"DPBIAS = ([-\d.]+)", sources["bi00.c"]).group(1))  # type: ignore[union-attr]
    assert equinox_correction_rad(0.0) * ARCSEC_PER_RAD == pytest.approx(dpbias, abs=1e-12)
    assert equinox_correction_rad(1.0) * ARCSEC_PER_RAD == pytest.approx(dpbias + precor, abs=1e-12)
