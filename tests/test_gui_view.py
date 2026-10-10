"""Tests of celestia.app.gui_view (strings and geometry of the Dear PyGui screens).

Reference instant: the real trial of 2026-10-10 00:05:17 at Sainte-Marie
(UTC+03:00), i.e. 2026-10-09 21:05:17.293 UTC.
"""

import math

import pytest

from celestia.app.display import AstroState, compute_astro
from celestia.app.gui_view import (
    GOOD,
    WARNING,
    build_main_view,
    moon_segments,
    offset_choices,
    parse_angle,
    place_line,
    short_datetime,
    sync_age,
)
from celestia.astro.constants import NS_PER_S
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings

UTC_NOW = utc_from_calendar(2026, 10, 9, 21, 5, 17, 293_000_000)
TAI_NOW = utc_to_tai_ns(UTC_NOW)
TT_NOW = tai_ns_to_tt_ns(TAI_NOW)
SAINTE_MARIE = Settings(-16.83333, 49.91666, 180)
READING = ClockReading(ClockStatus.SYNCHRONISED, UTC_NOW, TAI_NOW, 171_000_000, False, True)
MASKED = ClockReading(ClockStatus.SYNC_REQUIRED, None, None, None, False, True)


@pytest.fixture(scope="module")
def astro() -> AstroState:
    return compute_astro(TT_NOW, Hemisphere.SOUTH)


def test_main_view_matches_trial(astro: AstroState) -> None:
    view = build_main_view(READING, astro, SAINTE_MARIE, Hemisphere.SOUTH, 3, None, 125 * NS_PER_S)
    assert not view.masked
    assert (view.status, view.status_colour) == ("SYNCHRONISÉ", GOOD)
    assert (view.time_main, view.time_ms, view.offset) == ("00:05:17", ".293", "UTC+03:00")
    assert view.uncertainty == "Incertitude ±171 ms (dérive estimée)"
    assert view.source == "NTP (3 sources) + compteur monotone · dernière synchro il y a 2 min"
    assert view.date == "Samedi 10 octobre 2026"
    assert view.day_line == "Jour 283 / 365 · Année non bissextile"
    assert view.progress_text == "77,3 %"
    assert view.progress == pytest.approx(0.773, abs=0.001)
    assert view.season_title == "Saison actuelle (hémisphère Sud)"
    assert view.season == "Printemps"
    assert view.next_event == "Solstice de décembre (début : été)"
    assert view.event_instant == "21 déc. 2026 · 23:50:16"
    assert view.event_in == "73,0 jours"
    assert view.moon_phase == "Dernier croissant"
    assert view.moon_fraction_text == "0,8 %"
    assert not view.moon_waxing
    assert view.moon_age == "28,7 jours"
    assert view.new_moon == "10 oct. 2026 · 18:50:04"
    assert view.full_moon == "26 oct. 2026 · 07:11:48"
    assert view.south
    assert view.place == "Lieu : −16,833° ; 49,917° · instants affichés en UTC+03:00"
    assert view.notes == ()


def test_main_view_without_astronomy_and_with_notes() -> None:
    reading = READING._replace(status=ClockStatus.UNVERIFIED, drift_measured=True,
                               leap_table_valid=False)  # fmt: skip
    view = build_main_view(reading, None, Settings(), Hemisphere.NORTH, 1, "signature")
    assert view.status_colour == WARNING
    assert view.source == "NTP (1 source) + compteur monotone"
    assert view.uncertainty.endswith("(dérive mesurée)")
    assert view.time_main == "21:05:17"
    assert view.season == ""
    assert view.place.startswith("Lieu : non renseigné")
    assert len(view.notes) == 3


def test_masked_view() -> None:
    view = build_main_view(MASKED, None, SAINTE_MARIE, Hemisphere.SOUTH)
    assert view.masked
    assert (view.time_main, view.time_ms) == ("--:--:--", ".---")
    assert view.status == "SYNCHRONISATION REQUISE"
    assert view.date == ""


def test_short_datetime_and_sync_age() -> None:
    assert short_datetime(TT_NOW, 0) == "9 oct. 2026 · 21:05:17"
    assert sync_age(None) == ""
    assert sync_age(-5) == " · dernière synchro il y a 0 s"
    assert sync_age(59 * NS_PER_S) == " · dernière synchro il y a 59 s"
    assert sync_age(60 * NS_PER_S) == " · dernière synchro il y a 1 min"
    assert sync_age(7199 * NS_PER_S) == " · dernière synchro il y a 119 min"
    assert sync_age(47 * 3600 * NS_PER_S) == " · dernière synchro il y a 47 h"
    assert sync_age(5 * 86_400 * NS_PER_S) == " · dernière synchro il y a 5 j"


def test_place_line_positive_coordinates() -> None:
    assert place_line(Settings(48.8, 2.35, 60)).startswith("Lieu : 48,800° ; 2,350°")


def _lit_area(segments: list[tuple[float, float, float, float]], radius: float) -> float:
    return sum(abs(x2 - x1) for x1, _, x2, _ in segments) * (2 * radius / math.ceil(2 * radius))


@pytest.mark.parametrize("fraction", [0.0, 0.008, 0.25, 0.5, 0.75, 1.0])
def test_moon_lit_area(fraction: float) -> None:
    radius = 200.0
    area = _lit_area(moon_segments(fraction, True, False, 0.0, radius), radius)
    assert area == pytest.approx(fraction * math.pi * radius**2, rel=2e-3, abs=50)


def test_moon_lit_side() -> None:
    # Waning crescent seen from the south: lit on the right (mirror of the north).
    south = moon_segments(0.2, False, True, 28.0, 24.0)
    north = moon_segments(0.2, False, False, 28.0, 24.0)
    assert all(max(x1, x2) > 28.0 for x1, _, x2, _ in south)
    assert all(min(x1, x2) < 28.0 for x1, _, x2, _ in north)
    assert moon_segments(-1.0, True, False, 0.0, 10.0) == []
    assert len(moon_segments(2.0, True, False, 0.0, 10.0)) == 20


def test_offset_choices() -> None:
    choices = offset_choices()
    assert choices[0] == (-720, "UTC-12:00")
    assert choices[-1] == (840, "UTC+14:00")
    assert (180, "UTC+03:00") in choices
    assert len(choices) == 105


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("-16.83333", -16.83333),
        ("−16,83333", -16.83333),
        ("16°50′00″ S", -(16 + 50 / 60)),
        ("S 16°50'", -(16 + 50 / 60)),
        ("16 50 30 N", 16 + 50 / 60 + 30 / 3600),
        ("16°", 16.0),
        ("90", 90.0),
    ],
)
def test_parse_latitude(text: str, expected: float) -> None:
    assert parse_angle(text, "Latitude", 90.0, "NS", "S") == pytest.approx(expected)


def test_parse_longitude_west_letters() -> None:
    assert parse_angle("1°30′ O", "Longitude", 180.0, "EWO", "WO") == pytest.approx(-1.5)
    assert parse_angle("1°30′ W", "Longitude", 180.0, "EWO", "WO") == pytest.approx(-1.5)
    assert parse_angle("49°55′ E", "Longitude", 180.0, "EWO", "WO") == pytest.approx(49 + 55 / 60)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "valeur requise"),
        ("91", r"hors bornes \(−90 à 90\)"),
        ("nan", "hors bornes"),
        ("abc", "format non reconnu"),
        ("N 16° S", "format non reconnu"),
        ("16°61′", "inférieures à 60"),
        ("16° E", "lettre E invalide"),
    ],
)
def test_parse_angle_errors(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_angle(text, "Latitude", 90.0, "NS", "S")


def test_logo_circles_match_icon_generator() -> None:
    import importlib.util  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    from celestia.app import gui_view  # noqa: PLC0415

    path = Path(__file__).resolve().parents[1] / "tools" / "gen_icon.py"
    spec = importlib.util.spec_from_file_location("gen_icon", path)
    assert spec is not None
    assert spec.loader is not None
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    assert generator.MAIN.outer == gui_view.LOGO_OUTER
    assert generator.MAIN.inner_radius == gui_view.LOGO_INNER_RADIUS
    assert generator.MAIN.dot == gui_view.LOGO_DOT
    outer, inner, dot = gui_view.logo_circles(64)
    assert inner == pytest.approx(generator.MAIN.inner())
    assert (outer, dot) == (gui_view.LOGO_OUTER, gui_view.LOGO_DOT)
    # The cut-out disc passes through both horns of the crescent.
    x, y, r = outer
    ix, iy, ir = inner
    assert math.hypot(x - ix, (y - r) - iy) == pytest.approx(ir)
    assert gui_view.logo_circles(32)[0] == (16.5, 16.0, 10.5)


def test_details_viewport_height() -> None:
    from celestia.app.gui_view import details_viewport_height  # noqa: PLC0415

    assert details_viewport_height(760, False, 1200.0, 60.0, 1040) == 760
    assert details_viewport_height(760, True, 900.2, 60.0, 1040) == 961
    assert details_viewport_height(760, True, 600.0, 60.0, 1040) == 760  # already fits
    assert details_viewport_height(760, True, 1200.0, 60.0, 1040) == 1040  # screen limit


def test_restored_source(astro: AstroState) -> None:
    reading = READING._replace(status=ClockStatus.UNVERIFIED, restored=True)
    view = build_main_view(
        reading, astro, SAINTE_MARIE, Hemisphere.SOUTH, 0, None, 3 * 3600 * NS_PER_S
    )
    assert view.status == "NON VÉRIFIÉ"
    assert (
        view.source
        == "Dernière synchro conservée (lancement précédent) · dernière synchro il y a 3 h"
    )
