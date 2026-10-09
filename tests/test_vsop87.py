"""VSOP87D Earth: data fidelity and implementation.

References: VSOP87D.ear and vsop87.chk (IMCCE, Bretagnon & Francou 1988).
"""

import pytest

from celestia.astro import vsop87_earth
from celestia.astro.julian import tt_ns_from_jde
from celestia.astro.sun import earth_heliocentric
from tests.references import REFERENCES, ChkEntry, vsop87_chk_earth

# vsop87.chk gives 10 decimals; the complete series must reproduce them.
TOLERANCE_RAD = 1e-10
TOLERANCE_AU = 1e-10


def test_data_matches_source_file() -> None:
    expected: dict[str, list[list[tuple[float, float, float]]]] = {"L": [], "B": [], "R": []}
    current: list[tuple[float, float, float]] = []
    for line in (REFERENCES / "VSOP87D.ear").read_text(encoding="ascii").splitlines():
        if line.startswith(" VSOP87"):
            variable = "LBR"[int(line.split("VARIABLE")[1].split()[0]) - 1]
            current = []
            expected[variable].append(current)
        elif line.strip():
            a, b, c = (float(x) for x in line.split()[-3:])
            current.append((a, b, c))
    for name, series in (("L", vsop87_earth.L), ("B", vsop87_earth.B), ("R", vsop87_earth.R)):
        assert [list(terms) for terms in series] == expected[name]
    assert sum(len(t) for s in (vsop87_earth.L, vsop87_earth.B, vsop87_earth.R) for t in s) == 2425


@pytest.mark.parametrize("entry", vsop87_chk_earth(), ids=lambda e: f"JD{e.jd.day}")
def test_imcce_check_values(entry: ChkEntry) -> None:
    position = earth_heliocentric(tt_ns_from_jde(entry.jd))
    longitude, latitude, radius = entry.values
    assert position.longitude_rad == pytest.approx(longitude, abs=TOLERANCE_RAD)
    assert position.latitude_rad == pytest.approx(latitude, abs=TOLERANCE_RAD)
    assert position.radius_au == pytest.approx(radius, abs=TOLERANCE_AU)


def test_check_file_coverage() -> None:
    assert len(vsop87_chk_earth()) == 10
