"""Tests of celestia.app.display (display model of the specification mock-up).

Reference instants: USNO (docs/references/usno_*.json) for October-December
2026, to the minute: New Moon 2026-10-10 15:50 UT, Full Moon 2026-10-26
04:12 UT, December solstice 2026-12-21 20:50 UT.
"""

import re
from datetime import UTC, datetime, timedelta

import pytest

from celestia.app.display import (
    ASTRO_REFRESH_NS,
    AstroState,
    astro_is_stale,
    build_snapshot,
    compute_astro,
    format_uncertainty,
    hemisphere_of,
    render_text,
)
from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings

UTC_NOW = utc_from_calendar(2026, 10, 9, 12, 0, 0, 482_000_000)
TAI_NOW = utc_to_tai_ns(UTC_NOW)
TT_NOW = tai_ns_to_tt_ns(TAI_NOW)
SAINTE_MARIE = Settings(-17.1, 49.85, 180)
READING = ClockReading(ClockStatus.SYNCHRONISED, UTC_NOW, TAI_NOW, 12_000_000, False, True)
MONTHS = {"octobre": 10, "novembre": 11, "décembre": 12}


@pytest.fixture(scope="module")
def astro_south() -> AstroState:
    return compute_astro(TT_NOW, Hemisphere.SOUTH)


def _parse_local(text: str) -> datetime:
    match = re.search(r"(\d+) (\w+) (\d{4}) – (\d\d):(\d\d):(\d\d)", text)
    assert match is not None, text
    day, month, year, hour, minute, second = match.groups()
    return datetime(int(year), MONTHS[month], int(day), int(hour), int(minute), int(second),
                    tzinfo=UTC)  # fmt: skip


def _usno_local(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC) + timedelta(hours=3)


def test_full_snapshot(astro_south: AstroState) -> None:
    snapshot = build_snapshot(READING, astro_south, SAINTE_MARIE, servers=4)
    assert snapshot.status == "SYNCHRONISÉ"
    assert snapshot.time == "15:00:00.482"
    assert snapshot.offset == "UTC+03:00"
    assert snapshot.date == "Vendredi 9 octobre 2026"
    assert snapshot.day_of_year is not None
    assert snapshot.day_of_year.startswith("Jour 282 / 365 • 77,")
    assert snapshot.leap_year == "Année non bissextile"
    assert snapshot.season == "Printemps"  # southern hemisphere
    assert snapshot.next_event == "Solstice de décembre (début : été)"
    assert snapshot.moon_phase is not None
    assert snapshot.moon_phase.startswith("Dernier croissant • ")
    assert snapshot.notes == ()
    assert snapshot.source.startswith("Source : NTP (4 serveurs)")
    assert "±12 ms" in snapshot.source
    for text, usno in (
        (snapshot.next_event_in, "2026-12-21T20:50"),
        (snapshot.next_full_moon, "2026-10-26T04:12"),
        (snapshot.next_new_moon, "2026-10-10T15:50"),
    ):
        assert text is not None
        assert abs((_parse_local(text) - _usno_local(usno)).total_seconds()) <= 60


def test_countdown_and_age(astro_south: AstroState) -> None:
    snapshot = build_snapshot(READING, astro_south, SAINTE_MARIE)
    assert snapshot.next_event_in is not None
    days = float(snapshot.next_event_in.split(" jours")[0].replace(",", "."))
    assert days == pytest.approx(73.4, abs=0.1)  # 2026-10-09 12:00 -> 2026-12-21 20:50 UT
    assert snapshot.moon_age is not None
    age = float(snapshot.moon_age.split(" ")[0].replace(",", "."))
    assert 27.0 < age < 29.0  # last New Moon on 2026-09-11, next on 2026-10-10


def test_north_default_and_notes(astro_south: AstroState) -> None:
    settings = Settings(utc_offset_minutes=0)
    assert hemisphere_of(settings) is Hemisphere.NORTH
    astro = compute_astro(TT_NOW, Hemisphere.NORTH)
    snapshot = build_snapshot(READING._replace(leap_table_valid=False), astro, settings, 1, "x")
    assert snapshot.season == "Automne"
    assert snapshot.next_event == "Solstice de décembre (début : hiver)"
    assert snapshot.source.startswith("Source : NTP (1 serveur) ")
    assert len(snapshot.notes) == 3


def test_hidden_time_without_sync() -> None:
    reading = ClockReading(ClockStatus.SYNC_REQUIRED, None, None, None, False, True)
    snapshot = build_snapshot(reading, None, SAINTE_MARIE)
    assert snapshot.time is None
    assert snapshot.date is None
    assert snapshot.status == "SYNCHRONISATION REQUISE"
    text = render_text(snapshot)
    assert "SYNCHRONISATION REQUISE" in text
    assert ":" not in text.split("\n")[2]  # no time shown


def test_time_without_astro_yet() -> None:
    snapshot = build_snapshot(READING, None, SAINTE_MARIE)
    assert snapshot.time == "15:00:00.482"
    assert snapshot.season is None


def test_render_text(astro_south: AstroState) -> None:
    text = render_text(build_snapshot(READING, astro_south, SAINTE_MARIE, 4))
    assert "15:00:00.482  UTC+03:00   [SYNCHRONISÉ]" in text
    assert "Saison actuelle     : Printemps" in text
    assert "Prochaine Nouvelle  : 10 octobre 2026 – 18:" in text


def test_staleness(astro_south: AstroState) -> None:
    astro = astro_south
    assert astro_is_stale(None, TT_NOW, Hemisphere.SOUTH)
    assert not astro_is_stale(astro, TT_NOW, Hemisphere.SOUTH)
    assert astro_is_stale(astro, TT_NOW, Hemisphere.NORTH)
    assert astro_is_stale(astro, TT_NOW + ASTRO_REFRESH_NS, Hemisphere.SOUTH)
    assert astro_is_stale(astro, TT_NOW - 1, Hemisphere.SOUTH)
    assert astro_is_stale(astro, astro.next_phase_tt_ns, Hemisphere.SOUTH)


def test_phase_names_near_events(astro_south: AstroState) -> None:
    new_moon = astro_south.next_new_moon_tt_ns
    for delta, expected in (
        (-11, "Nouvelle Lune"),
        (11, "Nouvelle Lune"),
        (13, "Premier croissant"),
    ):
        tt = new_moon + delta * 3_600 * NS_PER_S
        astro = compute_astro(tt, Hemisphere.SOUTH)
        reading = READING._replace(tai_ns=TAI_NOW + (tt - TT_NOW))
        assert build_snapshot(reading, astro, SAINTE_MARIE).moon_phase.startswith(expected)  # type: ignore[union-attr]
    assert NS_PER_DAY > 0


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (400_000, "±1 ms"),
        (12_400_000, "±12 ms"),
        (1_440_000_000, "±1,4 s"),
        (65 * NS_PER_S, "±65,0 s"),
    ],
)
def test_format_uncertainty(value: int, text: str) -> None:
    assert format_uncertainty(value) == text


def test_snapshot_restored_source() -> None:
    reading = READING._replace(status=ClockStatus.UNVERIFIED, restored=True)
    snapshot = build_snapshot(reading, None, SAINTE_MARIE)
    assert snapshot.source.startswith("Source : dernière synchro conservée (lancement précédent)")


def test_snapshot_frozen(astro_south: AstroState) -> None:
    reading = READING._replace(status=ClockStatus.FROZEN, frozen=True)
    snapshot = build_snapshot(reading, astro_south, SAINTE_MARIE)
    assert snapshot.frozen
    assert snapshot.status == "FIGÉ · DERNIÈRE SYNCHRO"
    assert snapshot.time == "15:00:00.482"
    assert snapshot.source == (
        "Source : dernière synchro conservée, figée • Instant figé ±12 ms • temps écoulé inconnu"
    )
    assert snapshot.next_event_in is not None
    assert " jours à l'instant figé (" in snapshot.next_event_in
    assert snapshot.moon_age is not None
    assert snapshot.moon_age.endswith(" jours à l'instant figé")
    assert snapshot.notes[0].startswith("Affichage figé à la dernière synchronisation")
    assert "temps écoulé inconnu" in render_text(snapshot)
    without_astro = build_snapshot(reading, None, SAINTE_MARIE)
    assert without_astro.frozen
    assert without_astro.season is None


def test_gps_source(astro_south: AstroState) -> None:
    snapshot = build_snapshot(READING, astro_south, SAINTE_MARIE, 1, None, "COM4")
    assert snapshot.source.startswith("Source : GPS USB (COM4) + compteur monotone")
