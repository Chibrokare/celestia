"""Integrity of the embedded leap-second table against the IERS source file.

Reference: docs/references/Leap_Second.dat (IERS, Bulletin C 72, July 2026).
"""

import hashlib
import re
from itertools import pairwise
from pathlib import Path

from celestia.astro.constants import LEAP_TABLE_EXPIRY_UTC_DATE, TAI_MINUS_UTC_TABLE
from celestia.calendar.gregorian import days_from_civil

IERS_FILE = Path(__file__).resolve().parents[1] / "docs" / "references" / "Leap_Second.dat"
IERS_FILE_SHA256 = "6cb6f5d4b819f2e568e25db4b0b26d89dedf031fdffb18bc94d40f4e94e268d7"
MJD_OF_1970_01_01 = 40_587
MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
}  # fmt: skip


def _iers_rows() -> list[tuple[int, tuple[int, int, int], int]]:
    rows = []
    for line in IERS_FILE.read_text(encoding="ascii").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        mjd, day, month, year, offset = line.split()
        rows.append((int(float(mjd)), (int(year), int(month), int(day)), int(offset)))
    return rows


def test_reference_file_unchanged() -> None:
    assert hashlib.sha256(IERS_FILE.read_bytes()).hexdigest() == IERS_FILE_SHA256


def test_table_matches_iers_file() -> None:
    assert [(date, offset) for _, date, offset in _iers_rows()] == list(TAI_MINUS_UTC_TABLE)


def test_dates_match_iers_mjd() -> None:
    for mjd, date, _ in _iers_rows():
        assert days_from_civil(*date) + MJD_OF_1970_01_01 == mjd


def test_expiry_matches_iers_file() -> None:
    text = IERS_FILE.read_text(encoding="ascii")
    match = re.search(r"File expires on (\d+) (\w+) (\d{4})", text)
    assert match is not None
    expiry = (int(match.group(3)), MONTHS[match.group(2)], int(match.group(1)))
    assert expiry == LEAP_TABLE_EXPIRY_UTC_DATE


def test_table_shape() -> None:
    dates = [date for date, _ in TAI_MINUS_UTC_TABLE]
    assert dates == sorted(dates)
    assert all(month in (1, 7) and day == 1 for _, month, day in dates)
    offsets = [offset for _, offset in TAI_MINUS_UTC_TABLE]
    assert offsets[0] == 10
    assert all(b - a == 1 for a, b in pairwise(offsets))
