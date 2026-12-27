"""The RTC module in the clock, the console and the interface (D-010, D-011)."""

import io
from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from celestia.app import console
from celestia.app.display import build_snapshot
from celestia.app.gui import AstroWorker, CelestiaGui
from celestia.app.gui_view import GOOD, WARNING, build_main_view
from celestia.astro.constants import NS_PER_S
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_utc
from celestia.timesource.clock import ClockStatus, FrozenInstant, ReferenceClock
from celestia.timesource.constants import FRESH_SYNC_NS
from celestia.timesource.ntp import Synchronisation
from celestia.timesource.rtc import (
    EVENT_AGING,
    EVENT_INCOMPATIBLE,
    EVENT_REFUSED,
    EVENT_RESTARTED,
    EVENT_SET,
    EVENT_STOPPED,
    RtcReading,
    RtcStatus,
)
from celestia.timesource.rtc_protocol import FLAG_EEPROM, FLAG_JUMPER, FLAG_OSF, FLAG_RTC_ERROR
from celestia.timesource.state import Settings
from tests.test_gui import context  # noqa: F401 - fixture
from tests.test_rtc import MONO0, MS, TAI0, Bench, ntp

SETTINGS = Settings(-16.83333, 49.91666, 180)
ABSENT = RtcStatus(None, "", "", 0, None, False, False, None, None, None, "")
PRESENT = RtcStatus("COM5", "E661", "1.0.0", FLAG_EEPROM, 2725, True, True, -1.234, 0.045, -3, "")


class Module:
    """Stand-in for RtcSource.reading: a time and a bound, or nothing."""

    def __init__(self, reading: RtcReading | None) -> None:
        self.value = reading

    def __call__(self, mono_ns: int) -> RtcReading | None:
        if self.value is None:
            return None
        return self.value._replace(tai_ns=self.value.tai_ns + (mono_ns - MONO0))


def test_clock_uses_the_module_without_any_synchronisation() -> None:
    # The point of the module: the time right after a reboot, with no network.
    clock = ReferenceClock(lambda: MONO0)
    module = Module(RtcReading(TAI0, 250 * MS, True))
    clock.attach_rtc(module)
    reading = clock.read()
    assert reading.status is ClockStatus.RTC_CALIBRATED
    assert (reading.tai_ns, reading.uncertainty_ns) == (TAI0, 250 * MS)
    assert reading.utc == tai_ns_to_utc(TAI0)
    assert (reading.rtc, reading.drift_measured, reading.frozen, reading.restored) == (
        True,
        True,
        False,
        False,
    )
    module.value = RtcReading(TAI0, 900 * MS, False)
    reading = clock.read()
    assert reading.status is ClockStatus.RTC_UNCALIBRATED
    assert reading.drift_measured is False
    module.value = None  # module unplugged: the clock behaves as without it
    assert clock.read().status is ClockStatus.SYNC_REQUIRED


def test_clock_keeps_the_tighter_of_module_and_synchronisation() -> None:
    clock = ReferenceClock(lambda: MONO0)
    clock.attach_rtc(Module(RtcReading(TAI0, 101 * MS, False)))
    clock.apply(Synchronisation(MONO0, TAI0, 100 * MS, ("a",), ()))
    # Just after a synchronisation the counter reading is tighter (100 ms against 101 ms).
    first = clock.read(MONO0)
    assert (first.rtc, first.status, first.uncertainty_ns) == (
        False,
        ClockStatus.SYNCHRONISED,
        100 * MS,
    )
    # One minute later the PC counter may have drifted by 6 ms (100 ppm): the module wins.
    later = clock.read(MONO0 + 60 * NS_PER_S)
    assert (later.rtc, later.status, later.uncertainty_ns) == (
        True,
        ClockStatus.SYNCHRONISED,
        101 * MS,
    )
    assert later.tai_ns == TAI0 + 60 * NS_PER_S
    # Once the synchronisation is no longer fresh, the status names the module.
    old = clock.read(MONO0 + FRESH_SYNC_NS + NS_PER_S)
    assert (old.rtc, old.status) == (True, ClockStatus.RTC_UNCALIBRATED)


def test_doubtful_module_is_the_last_resort() -> None:
    # D-078: a module whose oscillator stopped is late by an unknown time.
    clock = ReferenceClock(lambda: MONO0)
    clock.attach_rtc(Module(RtcReading(TAI0, 250 * MS, False, True)))
    alone = clock.read()
    assert (alone.status, alone.rtc, alone.doubtful) == (ClockStatus.UNVERIFIED, True, True)
    assert (alone.tai_ns, alone.drift_measured) == (TAI0, False)
    # A frozen instant later than the module proves the module late: the instant is shown.
    clock.freeze(FrozenInstant(TAI0 + NS_PER_S, 100 * MS))
    assert clock.read().status is ClockStatus.FROZEN
    clock.freeze(FrozenInstant(TAI0 - NS_PER_S, 100 * MS))
    assert clock.read().doubtful
    # Any synchronisation wins, however wide its bound.
    clock.apply(Synchronisation(MONO0, TAI0 + 5 * NS_PER_S, 900 * MS, ("a",), ()))
    synced = clock.read(MONO0)
    assert (synced.rtc, synced.doubtful, synced.tai_ns) == (False, False, TAI0 + 5 * NS_PER_S)


def test_view_and_snapshot_flag_a_doubtful_module() -> None:
    clock = ReferenceClock(lambda: MONO0)
    clock.attach_rtc(Module(RtcReading(TAI0, 250 * MS, False, True)))
    reading = clock.read()
    view = build_main_view(reading, None, SETTINGS, Hemisphere.SOUTH)
    assert (view.status, view.status_colour) == ("NON VÉRIFIÉ", WARNING)
    assert view.uncertainty == "Incertitude inconnue · l'heure retarde d'une durée inconnue"
    assert view.source == "Module RTC, arrêté pendant une durée inconnue (pile)"
    assert view.time_certain == 0  # every digit shown as uncertain
    assert view.notes[0].startswith("Heure du module RTC non vérifiée")
    assert not view.masked
    snapshot = build_snapshot(reading, None, SETTINGS)
    assert snapshot.status == "NON VÉRIFIÉ"
    assert snapshot.source == (
        "Source : module RTC, arrêté pendant une durée inconnue • Incertitude : inconnue"
    )
    assert snapshot.notes[0].startswith("Heure du module RTC non vérifiée")
    assert snapshot.time_certain == 0


def test_view_and_snapshot_name_the_module() -> None:
    clock = ReferenceClock(lambda: MONO0)
    clock.attach_rtc(Module(RtcReading(TAI0, 250 * MS, True)))
    reading = clock.read()
    view = build_main_view(
        reading, None, SETTINGS, Hemisphere.SOUTH, 0, None, None, None, ("note du module",)
    )
    assert (view.status, view.status_colour) == ("RTC CALIBRÉE", GOOD)
    assert view.source == "Module RTC + compteur monotone"
    assert view.uncertainty == "Incertitude ±250 ms (dérive mesurée)"
    assert view.notes == ("note du module",)
    assert not view.masked
    snapshot = build_snapshot(reading, None, SETTINGS)
    assert snapshot.status == "RTC CALIBRÉE"
    assert snapshot.source == (
        "Source : module RTC + compteur monotone • Incertitude : ±250 ms (dérive mesurée)"
    )
    clock.attach_rtc(Module(RtcReading(TAI0, 250 * MS, False)))
    view = build_main_view(clock.read(), None, SETTINGS, Hemisphere.SOUTH)
    assert (view.status, view.status_colour) == ("RTC NON CALIBRÉE", WARNING)
    assert view.uncertainty == "Incertitude ±250 ms (dérive estimée)"


def test_rtc_lines() -> None:
    assert console.rtc_lines(None) == ["  Module RTC :", "    ✗ aucun module détecté (facultatif)"]
    assert console.rtc_lines(ABSENT)[1] == "    ✗ aucun module détecté (facultatif)"
    assert console.rtc_lines(PRESENT) == [
        "  Module RTC :",
        "    ✓ COM5 — firmware 1.0.0, 27,25 °C, cavalier absent, EEPROM présente",
        "      dérive mesurée −1,234 ppm ± 0,045 ppm",
        "      registre de vieillissement : -3",
    ]
    uncalibrated = PRESENT._replace(
        calibrated=False,
        drift_ppm=None,
        drift_bound_ppm=None,
        flags=FLAG_JUMPER,
        temperature_centi_c=None,
        aging=None,
    )
    assert console.rtc_lines(uncalibrated) == [
        "  Module RTC :",
        "    ✓ COM5 — firmware 1.0.0, cavalier présent, sans EEPROM",
        "      dérive non encore mesurée (au moins 6 h entre deux synchronisations)",
    ]
    unusable = uncalibrated._replace(usable=False, flags=0)
    assert console.rtc_lines(unusable)[1:] == [
        "    ✗ COM5 — firmware 1.0.0, cavalier absent, sans EEPROM",
        "      pas encore calibré : une synchronisation NTP ou GPS est nécessaire",
    ]
    stopped = unusable._replace(flags=FLAG_OSF)
    assert console.rtc_lines(stopped)[2] == (
        "      oscillateur arrêté (OSF) : heure du module en retard d'une durée inconnue"
    )


def test_rtc_notes() -> None:
    assert console.rtc_notes(None) == ()
    assert console.rtc_notes(ABSENT) == ()
    assert console.rtc_notes(PRESENT) == ()
    for event, start in (
        (EVENT_SET, "Module RTC remis à l'heure sur NTP"),
        (EVENT_RESTARTED, "Module RTC : écart incompatible"),
        (EVENT_AGING, "Module RTC : registre de vieillissement corrigé"),
        (EVENT_STOPPED, "Module RTC : oscillateur arrêté"),
        (EVENT_REFUSED, "Module RTC : écriture refusée"),
        (EVENT_INCOMPATIBLE, "Module RTC : version de protocole incompatible"),
    ):
        notes = console.rtc_notes(PRESENT._replace(event=event))
        assert len(notes) == 1
        assert notes[0].startswith(start)
    both = console.rtc_notes(PRESENT._replace(flags=FLAG_JUMPER | FLAG_RTC_ERROR))
    assert both == (
        "Module RTC : le DS3231 ne répond pas ou son signal 1 Hz n'arrive pas "
        "(câblage SDA, SCL, SQW à vérifier).",
        "Cavalier du module RTC en place : écriture autorisée. Le retirer après la mise à l'heure.",
    )


def _started(
    tmp_path: Path, rtc_error_ns: int = 0, **options: object
) -> tuple[Bench, ReferenceClock, console.SyncWorker]:
    """A clock and its worker on a simulated module, synchronised once by NTP."""
    bench = Bench(tmp_path, rtc_error_ns, **options)
    clock, worker = console.start_clock(
        tmp_path / "celestia-state.json", lambda: ntp(bench.clock[0]), rtc=bench.source
    )
    clock._monotonic_ns = lambda: bench.clock[0]
    bench.run(5 * NS_PER_S)
    worker.run_once()  # feeds the clock, the anchor and the module
    bench.run(3 * NS_PER_S)
    return bench, clock, worker


def test_worker_calibrates_the_module_and_frame_reports_it(tmp_path: Path) -> None:
    bench, clock, worker = _started(tmp_path, jumper=True)
    assert not clock.read().rtc  # seconds after the synchronisation the PC counter is tighter
    bench.run(2 * 60 * NS_PER_S)  # two minutes later the module is
    reading = clock.read()
    assert reading.rtc
    assert reading.status is ClockStatus.SYNCHRONISED
    text, _ = console.frame(clock, worker, SETTINGS, None, None)
    assert "Source : module RTC + compteur monotone" in text
    assert "! Cavalier du module RTC en place" in text
    assert "  Module RTC :\n    ✓ COM5 — firmware 1.0.0, 27,25 °C, cavalier présent" in text
    # A restart of CELESTIA without network: the module gives the time at once.
    bench.module.skip(3 * 24 * 3600 * NS_PER_S)
    restarted = bench.new_source()
    clock, worker = console.start_clock(
        tmp_path / "celestia-state.json", lambda: ntp(bench.clock[0]), rtc=restarted
    )
    clock._monotonic_ns = lambda: bench.clock[0]
    bench.run(6 * NS_PER_S, restarted)
    reading = clock.read()
    assert reading.status is ClockStatus.RTC_UNCALIBRATED
    assert reading.uncertainty_ns is not None
    assert abs(reading.tai_ns - (TAI0 + bench.clock[0] - MONO0)) <= reading.uncertainty_ns  # type: ignore[operator]
    assert reading.uncertainty_ns < 3 * NS_PER_S  # 100 ms + 7 ppm x 3 days = 1.9 s


def test_worker_starts_and_stops_the_module_thread(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.ports = {}
    _, worker = console.start_clock(
        tmp_path / "celestia-state.json", lambda: ntp(bench.clock[0]), rtc=bench.source
    )
    worker.start()
    worker.stop()
    assert worker.rtc is bench.source
    default = console.start_clock(tmp_path / "celestia-state.json")[1]
    assert default.rtc is not None
    assert default.rtc.path == tmp_path / "celestia-rtc.json"


def test_rtc_test_command(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    output = io.StringIO()
    assert console.rtc_test(output, bench.source, lambda: bench.clock[0]) == 0
    text = output.getvalue()
    assert text.startswith("Test du module RTC : écoute des ports série…\n  Module RTC :\n")
    assert "✗ COM5 — firmware 1.0.0, 27,25 °C, cavalier absent, EEPROM présente" in text
    assert "pas encore calibré" in text
    # Without any module the test ends at once.
    empty = Bench(tmp_path)
    empty.ports = {}
    output = io.StringIO()
    assert console.rtc_test(output, empty.source, lambda: empty.clock[0]) == 0
    assert "aucun module détecté" in output.getvalue()
    assert empty.clock[0] == MONO0


def test_rtc_test_from_the_command_line(
    tmp_path: Path,
    monkeypatch: "pytest.MonkeyPatch",
) -> None:
    monkeypatch.setattr(console, "state_path", lambda: tmp_path / "celestia-state.json")
    made: list[Path] = []

    def source(path: Path) -> object:
        made.append(path)
        return Bench(tmp_path).source

    monkeypatch.setattr(console, "RtcSource", source)
    monkeypatch.setattr(console, "RTC_TEST_NS", 0)
    output = io.StringIO()
    assert console.main(["--rtc-test"], output) == 0
    assert made == [tmp_path / "celestia-rtc.json"]
    assert "Module RTC" in output.getvalue()


def test_gui_shows_the_module(context: None, tmp_path: Path) -> None:  # noqa: F811
    bench, clock, worker = _started(tmp_path, jumper=True, rtc_error_ns=4 * NS_PER_S)
    gui = CelestiaGui(clock, worker, AstroWorker(clock, lambda: Hemisphere.SOUTH), SETTINGS,
                      tmp_path / "celestia-state.json", None, lambda: bench.clock[0])  # fmt: skip
    gui.load_fonts()
    gui.build()
    bench.clock[0] += FRESH_SYNC_NS + NS_PER_S  # the synchronisation is no longer fresh
    bench.run(3 * NS_PER_S)
    view = gui.update()
    assert view.status == "RTC NON CALIBRÉE"
    assert dpg.get_value("source").startswith("Module RTC + compteur monotone · dernière synchro")
    assert view.notes[0].startswith("Module RTC remis à l'heure sur NTP")
    assert view.notes[1].startswith("Cavalier du module RTC en place")
    details = dpg.get_value("servers")
    assert "Module RTC :" in details
    assert "✓ COM5 — firmware 1.0.0, 27,25 °C, cavalier présent, EEPROM présente" in details
    assert not dpg.get_item_configuration("sync_group")["show"]  # the time is shown
