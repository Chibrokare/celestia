"""Readers for the reference files of docs/references/ (test support only)."""

import re
from pathlib import Path
from typing import NamedTuple

from celestia.astro.constants import NS_PER_DAY
from celestia.astro.julian import JulianDay

REFERENCES = Path(__file__).resolve().parents[1] / "docs" / "references"


class ChkEntry(NamedTuple):
    jd: JulianDay
    date: tuple[int, int, int]
    values: tuple[float, float, float]


class HorizonsRow(NamedTuple):
    jd: JulianDay
    distance_au: float
    longitude_deg: float
    latitude_deg: float


def julian_day(text: str) -> JulianDay:
    """Parse a decimal Julian day exactly (at most 9 decimals)."""
    whole, _, decimals = text.partition(".")
    nanodays = int((decimals + "000000000")[:9])
    return JulianDay(int(whole), nanodays * NS_PER_DAY // 1_000_000_000)


def vsop87_chk_earth() -> list[ChkEntry]:
    """VSOP87D Earth check values (l, b, r) from IMCCE vsop87.chk."""
    lines = (REFERENCES / "vsop87.chk").read_text(encoding="ascii").splitlines()
    entries = []
    for index, line in enumerate(lines):
        match = re.match(r"\s*VSOP87D\s+EARTH\s+JD(\S+)\s+(\d+)/(\d+)/(\d+)", line)
        if match:
            values = re.findall(r"[lbr]\s+(-?\d*\.\d+)", lines[index + 1])
            day, month, year = (int(match.group(i)) for i in (2, 3, 4))
            entries.append(
                ChkEntry(
                    julian_day(match.group(1)),
                    (year, month, day),
                    (float(values[0]), float(values[1]), float(values[2])),
                )
            )
    return entries


def horizons_sun() -> list[HorizonsRow]:
    """Apparent Sun from JPL Horizons (quantities 20 and 31, TT epochs)."""
    text = (REFERENCES / "horizons_sun_apparent.txt").read_text(encoding="ascii")
    body = text.split("$$SOE")[1].split("$$EOE")[0]
    rows = []
    for line in body.strip().splitlines():
        fields = [field.strip() for field in line.split(",")]
        rows.append(
            HorizonsRow(julian_day(fields[0]), float(fields[3]), float(fields[5]), float(fields[6]))
        )
    return rows


class HorizonsLongitude(NamedTuple):
    jd: JulianDay
    longitude_deg: float


def horizons_sun_events() -> list[HorizonsLongitude]:
    """Apparent solar longitude (quantity 31) at computed event instants, TT."""
    text = (REFERENCES / "horizons_sun_events.txt").read_text(encoding="ascii")
    rows = []
    for block in text.split("$$SOE")[1:]:
        for line in block.split("$$EOE")[0].strip().splitlines():
            fields = [field.strip() for field in line.split(",")]
            rows.append(HorizonsLongitude(julian_day(fields[0]), float(fields[3])))
    return rows


class HorizonsMoonRow(NamedTuple):
    jd: JulianDay
    illuminated_percent: float
    longitude_deg: float
    latitude_deg: float


def _soe_rows(name: str) -> list[list[str]]:
    text = (REFERENCES / name).read_text(encoding="ascii")
    rows = []
    for block in text.split("$$SOE")[1:]:
        for line in block.split("$$EOE")[0].strip().splitlines():
            rows.append([field.strip() for field in line.split(",")])
    return rows


def horizons_moon() -> list[HorizonsMoonRow]:
    """Apparent Moon (quantities 10 and 31) at TT epochs, 1975-2100."""
    return [
        HorizonsMoonRow(julian_day(f[0]), float(f[3]), float(f[6]), float(f[7]))
        for f in _soe_rows("horizons_moon_apparent.txt")
    ]


def horizons_moon_distances() -> list[tuple[JulianDay, float]]:
    """Geometric geocentric distance of the Moon (vectors table, km), 1975-2100."""
    rows = []
    for f in _soe_rows("horizons_moon_vectors.txt"):
        x, y, z = (float(v) for v in f[2:5])
        rows.append((julian_day(f[0]), (x * x + y * y + z * z) ** 0.5))
    return rows


def horizons_phases() -> list[tuple[JulianDay, float, float]]:
    """(epoch, apparent Moon longitude, apparent Sun longitude) at computed phases."""
    moon = _soe_rows("horizons_phase_moon.txt")
    sun = _soe_rows("horizons_phase_sun.txt")
    assert [m[0] for m in moon] == [s[0] for s in sun]
    return [(julian_day(m[0]), float(m[3]), float(s[3])) for m, s in zip(moon, sun, strict=True)]
