"""Tests of celestia.app.gui, run in a Dear PyGui context without a viewport (no display)."""

import threading
from collections.abc import Iterator
from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from celestia.app import gui as gui_module
from celestia.app.console import SyncWorker
from celestia.app.display import AstroState, compute_astro
from celestia.app.gui import AstroWorker, CelestiaGui
from celestia.app.gui_view import MUTED
from celestia.astro.constants import NS_PER_S
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ReferenceClock
from celestia.timesource.gps import (
    POSITION_NO_DATA,
    POSITION_NO_FIX,
    POSITION_NO_RECEIVER,
    GpsPosition,
    PositionError,
)
from celestia.timesource.ntp import ServerReport, Synchronisation, SynchronisationError
from celestia.timesource.state import Settings, load

MONO = 1_000 * NS_PER_S
TAI = utc_to_tai_ns(utc_from_calendar(2026, 10, 9, 21, 5, 17, 293_000_000))
SAINTE_MARIE = Settings(-16.83333, 49.91666, 180)
REPORTS = (ServerReport("time.cloudflare.com", True, 40_000_000, 124_000_000, 0, None, 3,
                        104_000_000, "162.159.200.1"),)  # fmt: skip


class Clock:
    def __init__(self) -> None:
        self.now = MONO

    def __call__(self) -> int:
        return self.now


@pytest.fixture(scope="module")
def astro_south() -> AstroState:
    return compute_astro(tai_ns_to_tt_ns(TAI), Hemisphere.SOUTH)


@pytest.fixture
def context() -> Iterator[None]:
    dpg.create_context()
    yield
    dpg.destroy_context()


def _make(tmp_path: Path, synced: bool = True) -> tuple[CelestiaGui, Clock]:
    mono = Clock()
    clock = ReferenceClock(mono)
    if synced:
        clock.apply(Synchronisation(MONO, TAI, 123_000_000, ("a",), (), REPORTS))
    sync = SyncWorker(clock, lambda: Synchronisation(MONO, TAI, 1, (), ()))
    sync.servers, sync.reports = 3, REPORTS
    gui = CelestiaGui(clock, sync, AstroWorker(clock, lambda: Hemisphere.SOUTH), SAINTE_MARIE,
                      tmp_path / "celestia-state.json", None, mono)  # fmt: skip
    gui.load_fonts()
    gui.build()
    return gui, mono


@pytest.mark.usefixtures("context")
def test_main_screen(tmp_path: Path, astro_south: AstroState) -> None:
    gui, mono = _make(tmp_path)
    gui.astro.astro = astro_south
    mono.now = MONO + 125 * NS_PER_S
    view = gui.update()
    assert dpg.get_value("time") == "00:07:22"
    assert dpg.get_value("status") == "SYNCHRONISÉ"
    assert dpg.get_value("source").endswith("dernière synchro il y a 2 min")
    assert dpg.get_value("season") == "Printemps"
    assert dpg.get_value("moon_fraction") == view.moon_fraction_text
    assert dpg.get_value("servers").startswith("✓ time.cloudflare.com [162.159.200.1]")
    assert dpg.get_item_configuration("astro_panels")["show"]
    assert not dpg.get_item_configuration("sync_group")["show"]
    moon = dpg.get_item_children("moon", 2)
    assert len(moon) > 1
    gui.update()
    assert dpg.get_item_children("moon", 2) == moon  # unchanged phase: not redrawn


@pytest.mark.usefixtures("context")
def test_astro_of_other_hemisphere_is_ignored(tmp_path: Path, astro_south: AstroState) -> None:
    gui, _ = _make(tmp_path)
    gui.settings = Settings(48.8, 2.35, 60)
    gui.astro.astro = astro_south
    gui.update()
    assert not dpg.get_item_configuration("astro_panels")["show"]


@pytest.mark.usefixtures("context")
def test_masked_screen_and_sync_progress(tmp_path: Path) -> None:
    gui, mono = _make(tmp_path, synced=False)
    mono.now = MONO + 6 * NS_PER_S
    view = gui.update()
    assert view.masked
    assert dpg.get_value("time") == "--:--:--"
    assert not dpg.get_item_configuration("date_group")["show"]
    assert dpg.get_item_configuration("sync_group")["show"]
    assert "(6 s / 13 s max.)" in dpg.get_value("sync_text")
    assert dpg.get_value("sync_bar") == pytest.approx(6 / 13)
    gui.sync.first_done.set()
    gui.update()
    assert dpg.get_value("sync_text").startswith("Synchronisation impossible")
    assert dpg.get_value("servers_header")


@pytest.mark.usefixtures("context")
def test_settings_dialog_saves_signed_state(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    gui.open_settings()
    assert dpg.get_item_configuration("settings")["show"]
    assert dpg.get_value("latitude") == "-16.83333"  # not rounded
    assert dpg.get_value("offset_choice") == "UTC+03:00"
    assert dpg.get_value("hemisphere_preview").startswith("Hémisphère déduit : Sud")
    dpg.set_value("latitude", "48°51′ N")
    dpg.set_value("longitude", "2°21′ E")
    dpg.set_value("offset_choice", "UTC+01:00")
    gui._preview_hemisphere()
    assert dpg.get_value("hemisphere_preview") == "Hémisphère déduit : Nord"
    gui.save_settings()
    assert not dpg.get_item_configuration("settings")["show"]
    assert gui.settings.latitude_deg == pytest.approx(48.85)
    assert gui.settings.longitude_deg == pytest.approx(2.35)
    assert gui.settings.utc_offset_minutes == 60
    assert load(gui.path).settings == gui.settings
    assert gui.hemisphere() is Hemisphere.NORTH


@pytest.mark.usefixtures("context")
def test_settings_dialog_errors_and_cancel(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    gui.open_settings()
    dpg.set_value("latitude", "abc")
    gui._preview_hemisphere()
    assert dpg.get_value("hemisphere_preview") == ""
    gui.save_settings()
    assert "format non reconnu" in dpg.get_value("settings_error")
    dpg.set_value("latitude", "")
    gui.save_settings()
    assert dpg.get_value("settings_error").startswith("Saisir la latitude et la longitude")
    dpg.set_value("longitude", "")
    gui.save_settings()  # both empty: coordinates cleared
    assert gui.settings == Settings(None, None, 180)
    gui.open_settings()
    assert dpg.get_value("latitude") == ""
    gui.close_settings()
    assert not dpg.get_item_configuration("settings")["show"]


@pytest.mark.usefixtures("context")
def test_settings_write_failure(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    gui.path = tmp_path  # a directory: the state file cannot replace it
    gui.open_settings()
    gui.save_settings()
    assert dpg.get_value("settings_error").startswith("Enregistrement impossible")
    assert dpg.get_item_configuration("settings")["show"]


def test_astro_worker(astro_south: AstroState) -> None:
    calls: list[Hemisphere] = []

    def compute(tt_ns: int, hemisphere: Hemisphere) -> AstroState:
        calls.append(hemisphere)
        return astro_south._replace(computed_tt_ns=tt_ns)

    empty = AstroWorker(ReferenceClock(lambda: MONO), lambda: Hemisphere.SOUTH, compute)
    empty.run_once()
    assert empty.astro is None
    clock = ReferenceClock(lambda: MONO)
    clock.apply(Synchronisation(MONO, TAI, 1, ("a",), ()))
    worker = AstroWorker(clock, lambda: Hemisphere.SOUTH, compute, period_s=0.01)
    worker.run_once()
    worker.run_once()
    assert calls == [Hemisphere.SOUTH]
    worker.start()
    worker.stop()


def test_sync_worker_failure_keeps_reports() -> None:
    clock = ReferenceClock(lambda: MONO)

    def fail() -> Synchronisation:
        raise SynchronisationError("none", REPORTS)

    worker = SyncWorker(clock, fail)
    worker.run_once()
    assert worker.reports == REPORTS
    assert pytest.approx(1 / 30) == gui_module.FRAME_PERIOD_S


def test_window_title_is_ascii() -> None:
    assert gui_module.WINDOW_TITLE.isascii()


@pytest.mark.usefixtures("context")
def test_update_fits_viewport_when_enabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gui, _ = _make(tmp_path)
    calls: list[bool] = []
    monkeypatch.setattr(gui, "_fit_viewport", lambda: calls.append(True))
    gui.update()
    gui.fit_viewport = True
    gui.update()
    assert calls == [True]


@pytest.mark.usefixtures("context")
def test_shadow_panel_night_day_and_no_place(tmp_path: Path) -> None:
    gui, mono = _make(tmp_path)
    gui.update()  # 00:05 at Sainte-Marie: Sun below the horizon
    assert dpg.get_item_configuration("shadow_panel")["show"]
    assert dpg.get_value("shadow_message") == "Soleil sous l'horizon : pas d'ombre."
    assert not dpg.get_item_configuration("shadow_values")["show"]
    assert dpg.get_item_configuration("sun_values")["show"]
    night = dpg.get_item_children("rose", 2)
    gui.update()
    assert dpg.get_item_children("rose", 2) == night  # same second: not redrawn
    mono.now = MONO + (8 * 3600 + 54 * 60 + 43) * NS_PER_S  # 09:00:00 local
    gui.update()
    assert dpg.get_value("shadow_direction") == "258,7°"
    assert dpg.get_value("shadow_compass") == "OSO"
    assert dpg.get_value("shadow_length") == "0,76 × hauteur"
    assert dpg.get_item_configuration("shadow_values")["show"]
    assert len(dpg.get_item_children("rose", 2)) > len(night)
    gui.settings = Settings(None, None, 180)
    mono.now += NS_PER_S
    gui.update()
    assert dpg.get_value("shadow_message").startswith("Renseigner les coordonnées")
    assert not dpg.get_item_configuration("sun_values")["show"]


@pytest.mark.usefixtures("context")
def test_estimate_dialog(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path, synced=False)
    view = gui.update()
    assert view.masked
    assert not dpg.get_item_configuration("shadow_panel")["show"]
    assert dpg.get_item_configuration("estimate_open")["show"]
    gui.open_estimate()
    assert dpg.get_item_configuration("estimate")["show"]
    gui.run_estimate()
    assert dpg.get_value("estimate_error").startswith("Date : format non reconnu")
    assert not dpg.get_item_configuration("estimate_result")["show"]
    dpg.set_value("estimate_date", "10/10/2026")
    dpg.set_value("estimate_shadow", "76,4 cm")
    gui.run_estimate()
    assert dpg.get_value("estimate_error") == ""
    assert dpg.get_value("estimate_time") == "≈ 09:00"
    assert dpg.get_value("estimate_margin") == "± 3 min · UTC+03:00"
    assert dpg.get_item_configuration("estimate_result")["show"]
    assert gui.clock.read().utc is None  # the estimate never sets the clock (D-006)
    dpg.set_value("estimate_side", "l'est (après-midi)")
    dpg.set_value("estimate_shadow", "1 cm")
    gui.run_estimate()
    assert dpg.get_value("estimate_error").startswith("Aucune ombre")
    gui.close_estimate()
    assert not dpg.get_item_configuration("estimate")["show"]


@pytest.mark.usefixtures("context")
def test_frozen_screen_after_reboot(tmp_path: Path, astro_south: AstroState) -> None:
    from celestia.timesource.clock import FrozenInstant  # noqa: PLC0415

    gui, mono = _make(tmp_path, synced=False)
    gui.clock.freeze(FrozenInstant(TAI, 140_000_000))
    gui.astro.run_once()
    assert gui.astro.astro is not None
    mono.now = MONO + 3600 * NS_PER_S
    view = gui.update()
    assert view.frozen
    assert not view.masked
    assert dpg.get_value("time") == "00:05:17"
    assert dpg.get_value("status") == "FIGÉ · DERNIÈRE SYNCHRO"
    colour = dpg.get_item_configuration("time")["color"][:3]
    assert [round(c * 255) for c in colour] == list(MUTED)  # dimmed, not masked
    assert dpg.get_item_configuration("frozen_banner")["show"]
    assert dpg.get_item_configuration("date_group")["show"]
    assert dpg.get_item_configuration("astro_panels")["show"]
    assert not dpg.get_item_configuration("shadow_panel")["show"]
    assert dpg.get_item_configuration("sync_group")["show"]
    assert dpg.get_item_configuration("estimate_open")["show"]
    assert dpg.get_value("event_in").endswith("à l'instant figé")
    assert gui.shadow.shadow_end is None  # the shadow needs the present: not computed
    gui.update()
    assert dpg.get_value("time") == "00:05:17"  # frozen: does not advance
    # A real synchronisation takes over.
    gui.clock.apply(Synchronisation(mono.now, TAI + 3600 * NS_PER_S, 1, ("a",), (), REPORTS))
    view = gui.update()
    assert not view.frozen
    assert not dpg.get_item_configuration("frozen_banner")["show"]
    assert dpg.get_item_configuration("shadow_panel")["show"]


@pytest.mark.usefixtures("context")
def test_gps_source_shown(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    gui.sync.gps_port = "COM4"
    gui.update()
    assert dpg.get_value("source").startswith("GPS USB (COM4) + compteur monotone")


# --- Position from a USB GPS receiver (D-072) ---------------------------------------------------


@pytest.mark.usefixtures("context")
def test_gps_position_fills_the_form_without_saving(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    calls: list[int] = []
    pending: list[object] = []

    def reader() -> GpsPosition:
        calls.append(1)
        return GpsPosition(48.856614, 2.352222, "COM7")

    gui._position_reader = reader
    gui._spawn = pending.append  # the reading stays "in progress" until run below
    gui.open_settings()
    assert dpg.get_value("gps_position_status").startswith("Facultatif")
    gui.request_gps_position()
    gui.request_gps_position()  # ignored: a reading is already in progress
    assert len(pending) == 1
    assert dpg.get_value("gps_position_status").startswith("Lecture du récepteur GPS")
    assert not dpg.get_item_configuration("gps_position_button")["enabled"]
    gui.update()  # nothing read yet: the form is untouched
    assert dpg.get_value("latitude") == "-16.83333"
    gui.open_settings()  # reopening does not hide the reading in progress
    assert dpg.get_value("gps_position_status").startswith("Lecture du récepteur GPS")

    gui._read_gps_position()
    gui.update()
    assert calls == [1]
    assert dpg.get_value("latitude") == "48.85661"
    assert dpg.get_value("longitude") == "2.35222"
    assert dpg.get_value("hemisphere_preview") == "Hémisphère déduit : Nord"
    assert dpg.get_value("gps_position_status").startswith("Position lue sur COM7")
    assert dpg.get_item_configuration("gps_position_button")["enabled"]
    # Nothing is stored until the user saves the form.
    assert gui.settings == SAINTE_MARIE
    assert not gui.path.exists()
    gui.save_settings()
    assert load(gui.path).settings.latitude_deg == pytest.approx(48.85661)
    assert load(gui.path).settings.longitude_deg == pytest.approx(2.35222)


@pytest.mark.usefixtures("context")
@pytest.mark.parametrize(
    ("kind", "message"),
    [
        (POSITION_NO_RECEIVER, "Aucun récepteur GPS USB détecté."),
        (POSITION_NO_DATA, "Aucune donnée GPS reçue sur les ports série."),
        (POSITION_NO_FIX, "Le récepteur n'a pas encore de position valide"),
    ],
)
def test_gps_position_failures_leave_the_form_untouched(
    tmp_path: Path, kind: str, message: str
) -> None:
    gui, _ = _make(tmp_path)

    def reader() -> GpsPosition:
        raise PositionError(kind)

    gui._position_reader = reader
    gui._spawn = lambda task: task()
    gui.open_settings()
    gui.request_gps_position()
    gui.update()
    assert dpg.get_value("gps_position_status").startswith(message)
    assert dpg.get_value("latitude") == "-16.83333"
    assert dpg.get_value("longitude") == "49.91666"
    assert dpg.get_item_configuration("gps_position_button")["enabled"]


@pytest.mark.usefixtures("context")
def test_gps_position_is_read_in_the_background(tmp_path: Path) -> None:
    gui, _ = _make(tmp_path)
    release = threading.Event()
    done = threading.Event()

    def reader() -> GpsPosition:
        release.wait(5)
        done.set()
        return GpsPosition(-16.9, 49.9, "COM3")

    gui._position_reader = reader
    gui.open_settings()
    gui.request_gps_position()  # default: a daemon thread; the interface is not blocked
    gui.update()
    assert dpg.get_value("latitude") == "-16.83333"
    release.set()
    assert done.wait(5)
    for _ in range(500):
        gui.update()
        if dpg.get_value("latitude") != "-16.83333":
            break
        threading.Event().wait(0.01)
    assert dpg.get_value("latitude") == "-16.90000"
    assert dpg.get_value("longitude") == "49.90000"
