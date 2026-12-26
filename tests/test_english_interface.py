"""The interface in English (D-061): same values, English labels and number format."""

import io
from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from celestia import __main__ as entry
from celestia.app import console
from celestia.app.display import AstroState, build_snapshot, compute_astro, render_text
from celestia.app.gui_view import (
    build_main_view,
    compass_point,
    estimate_view,
    parse_angle,
    parse_length,
    parse_local_date,
    place_line,
    shadow_view,
    short_datetime,
    solar_estimate,
    sync_age,
)
from celestia.app.i18n import Language, current_language, set_language
from celestia.astro.constants import NS_PER_S
from celestia.astro.horizon import SunPosition
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings, load
from tests.test_gui import SAINTE_MARIE, _make, context  # noqa: F401 - fixture

UTC_NOW = utc_from_calendar(2026, 10, 9, 21, 5, 17, 293_000_000)
TAI_NOW = utc_to_tai_ns(UTC_NOW)
TT_NOW = tai_ns_to_tt_ns(TAI_NOW)
READING = ClockReading(ClockStatus.SYNCHRONISED, UTC_NOW, TAI_NOW, 171_000_000, False, True)


@pytest.fixture(scope="module")
def astro() -> AstroState:
    return compute_astro(TT_NOW, Hemisphere.SOUTH)


@pytest.fixture
def english() -> None:
    set_language(Language.EN)


def test_main_view_in_english(english: None, astro: AstroState) -> None:
    view = build_main_view(READING, astro, SAINTE_MARIE, Hemisphere.SOUTH, 3, None, 125 * NS_PER_S)
    # Same instant as tests/test_gui_view.py::test_main_view_matches_trial, in English.
    assert view.status == "SYNCHRONISED"
    assert (view.time_main, view.time_ms, view.offset) == ("00:05:17", ".293", "UTC+03:00")
    assert view.uncertainty == "Uncertainty ±171 ms (estimated drift)"
    assert view.source == "NTP (3 sources) + monotonic counter · last sync 2 min ago"
    assert view.date == "Saturday 10 October 2026"
    assert view.day_line == "Day 283 / 365 · Not a leap year"
    assert view.progress_text == "77.3 %"
    assert view.season_title == "Current season (Southern hemisphere)"
    assert view.season == "Spring"
    assert view.next_event == "December solstice (start of summer)"
    assert view.event_instant == "21 Dec 2026 · 23:50:16"
    assert view.event_in == "73.0 days"
    assert view.moon_phase == "Waning crescent"
    assert view.moon_fraction_text == "0.8 %"
    assert view.place == "Place: -16.833°; 49.917° · instants shown in UTC+03:00".replace("-", "−")
    assert view.notes == ()


def test_small_texts_in_english(english: None) -> None:
    assert sync_age(3 * 86_400 * NS_PER_S) == " · last sync 3 d ago"
    assert sync_age(40 * NS_PER_S) == " · last sync 40 s ago"
    assert short_datetime(TT_NOW, 180).startswith("10 Oct 2026 · 00:")
    assert place_line(Settings()) == (
        "Place: not set (northern hemisphere by default) · instants in UTC+00:00"
    )
    assert (compass_point(270.0), compass_point(202.5)) == ("W", "SSW")
    shadow = shadow_view(SunPosition(78.25, 37.0, 258.25, 1.327))
    assert shadow.direction == "258.2°"
    assert shadow.compass == "WSW"
    assert shadow.length == "1.33 × height"
    assert shadow.example == "133 cm for a 1 m stick"
    assert shadow.sun == "azimuth 78.2° · altitude 37.0°"
    assert shadow_view(None).message == "Enter the coordinates (Settings) to compute the shadow."


def test_form_errors_in_english(english: None) -> None:
    with pytest.raises(ValueError, match=r"^Latitude: out of range \(−90 to 90\)\.$"):
        parse_angle("91", "Latitude", 90.0, "NS", "S")
    with pytest.raises(ValueError, match=r"^Longitude: value required\.$"):
        parse_angle(" ", "Longitude", 180.0, "EWO", "WO")
    with pytest.raises(ValueError, match="invalid letter E"):
        parse_angle("16°50′ E", "Latitude", 90.0, "NS", "S")
    with pytest.raises(ValueError, match=r"^Stick height: must be greater than 0\.$"):
        parse_length("0", "Hauteur du poteau")
    with pytest.raises(ValueError, match=r"^Date: invalid month\.$"):
        parse_local_date("10/13/2026")
    with pytest.raises(ValueError, match="in the afternoon on this date"):
        solar_estimate("10/10/2026", "100 cm", "1 cm", "0", False, SAINTE_MARIE)
    result = solar_estimate("10/10/2026", "100 cm", "76 cm", "1 cm", True, SAINTE_MARIE)
    assert result.detail.startswith("Sun altitude 52.8° · solar noon 11:2")
    assert "Margin from the measurement alone" in result.detail
    assert estimate_view is not None


def test_console_text_in_english(english: None, astro: AstroState) -> None:
    text = render_text(build_snapshot(READING, astro, SAINTE_MARIE, servers=1))
    assert text.startswith(
        "CELESTIA — ASTRONOMICAL CLOCK\n\n  00:05:17.293  UTC+03:00   [SYNCHRONISED]"
    )
    assert "  Saturday 10 October 2026\n  Day 283 / 365 • 77.3 % • Not a leap year" in text
    assert f"  {'Current season':<20}: Spring" in text
    assert f"  {'Next event':<20}: December solstice (start of summer)" in text
    assert f"  {'In':<20}: 73.0 days (21 December 2026 – 23:50:16)" in text
    assert "  Source: NTP (1 server) + monotonic counter • Uncertainty: ±171 ms" in text
    assert console.explain("a: timed out") == "no answer (timed out) [a: timed out]"
    assert console.explain(None) == "unknown reason"


def test_language_option_and_stored_language(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "celestia-state.json"
    monkeypatch.setattr(console, "state_path", lambda: path)
    output = io.StringIO()
    # --lang applies to this run, including the help text of the options.
    with pytest.raises(SystemExit):
        console.main(["--lang", "en", "--help"], output)
    assert current_language() is Language.EN
    assert console.parse_arguments(["--lang=en"]).lang == "en"
    assert console._language_option(["--once", "--lang=fr"]) == "fr"
    assert console._language_option(["--lang"]) is None
    assert console._language_option([]) is None
    assert entry.language_option(["--lang", "en"]) == "en"
    assert entry.language_option(["--lang=fr"]) == "fr"
    assert entry.language_option(["--lang"]) is None
    assert entry.language_option(["--once"]) is None
    # A language stored in the settings is kept when the coordinates change.
    from celestia.timesource.state import save  # noqa: PLC0415

    save(path, Settings(language="en"))
    monkeypatch.setattr(console, "RtcSource", lambda file: None)
    monkeypatch.setattr(
        console, "start_clock", lambda file: (_ for _ in ()).throw(KeyboardInterrupt)
    )
    with pytest.raises(KeyboardInterrupt):
        console.main(["--latitude", "-16.5", "--longitude", "49.9"], output)
    assert load(path).settings == Settings(-16.5, 49.9, 0, "en")
    assert current_language() is Language.EN


def test_entry_point_passes_the_language(monkeypatch: pytest.MonkeyPatch) -> None:
    from celestia.app import gui  # noqa: PLC0415

    seen: list[str | None] = []

    def main(language: str | None = None) -> int:
        seen.append(language)
        return 0

    monkeypatch.setattr(gui, "main", main)
    assert entry.main(["--lang", "en"]) == 0
    assert entry.main(["--lang=fr"]) == 0
    assert entry.main([]) == 0
    assert seen == ["en", "fr", None]


def test_gui_switches_language_from_the_settings(context: None, tmp_path: Path) -> None:  # noqa: F811
    gui, _ = _make(tmp_path)
    gui.update()
    assert dpg.get_value("status") == "SYNCHRONISÉ"
    assert dpg.get_item_configuration("save_button")["label"] == "Enregistrer"
    gui.open_settings()
    assert dpg.get_value("language_choice") == "Français"
    # Saving without touching the language keeps it unset (it follows the system).
    gui.save_settings()
    assert gui.settings.language is None
    gui.open_settings()
    dpg.set_value("language_choice", "English")
    gui.save_settings()
    assert gui.settings == SAINTE_MARIE._replace(language="en")
    assert load(gui.path).settings.language == "en"
    assert current_language() is Language.EN
    # Every widget has been rebuilt in English.
    assert dpg.get_item_configuration("save_button")["label"] == "Save"
    assert dpg.get_item_configuration("servers_header")["label"] == "Time source details"
    gui.update()
    assert dpg.get_value("status") == "SYNCHRONISED"
    assert dpg.get_value("uncertainty") == "Uncertainty ±123 ms (estimated drift)"
    assert dpg.get_value("date") == "Saturday 10 October 2026"
    gui.open_settings()
    assert dpg.get_value("language_choice") == "English"
    dpg.set_value("latitude", "95")
    gui.save_settings()
    assert dpg.get_value("settings_error") == "Latitude: out of range (−90 to 90)."
    # Back to French: the stored choice is explicit now.
    dpg.set_value("latitude", "-16.83333")
    dpg.set_value("language_choice", "Français")
    gui.save_settings()
    assert gui.settings.language == "fr"
    assert dpg.get_item_configuration("save_button")["label"] == "Enregistrer"
    # The solar estimate dialog follows the language too.
    set_language(Language.EN)
    gui.rebuild()
    gui.open_estimate()
    dpg.set_value("estimate_date", "10/10/2026")
    dpg.set_value("estimate_shadow", "76 cm")
    assert dpg.get_value("estimate_side") == "the west (morning)"
    gui.run_estimate()
    assert dpg.get_value("estimate_error") == ""
    assert dpg.get_value("estimate_time").startswith("≈ 0")
