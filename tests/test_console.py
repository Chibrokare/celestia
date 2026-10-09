"""Tests of celestia.app.console (prototype, no network)."""

import io
import runpy
import threading
from pathlib import Path

import pytest

from celestia.app import console
from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ReferenceClock
from celestia.timesource.ntp import ServerReport, Synchronisation, SynchronisationError
from celestia.timesource.state import STATE_FILE_NAME, Settings, load

TAI_NOW = utc_to_tai_ns(utc_from_calendar(2026, 10, 9, 12, 0, 0))
MONO = 10**12


def _good() -> Synchronisation:
    return Synchronisation(MONO, TAI_NOW, 8_000_000, ("a", "b", "c"), ())


def _bad() -> Synchronisation:
    raise SynchronisationError(
        "a: timed out", (ServerReport("a", False, None, None, None, "a: timed out"),)
    )


def test_worker_success_and_failure() -> None:
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, _bad)
    worker.run_once()
    assert worker.first_done.is_set()
    assert worker.last_error == "a: timed out"
    assert clock.read().utc is None
    worker = console.SyncWorker(clock, _good)
    worker.run_once()
    assert worker.servers == 3
    assert worker.last_error is None
    assert clock.read().tai_ns == TAI_NOW


def test_frame_reports_sync_error() -> None:
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, _bad)
    worker.run_once()
    text, astro = console.frame(clock, worker, Settings(), None, None)
    assert "SYNCHRONISATION REQUISE" in text
    assert "Dernière synchronisation échouée" in text
    assert astro is None


@pytest.fixture
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / STATE_FILE_NAME
    monkeypatch.setattr(console, "state_path", lambda: path)
    monkeypatch.setattr(console, "synchronise", _good)
    monkeypatch.setattr(console, "ReferenceClock", lambda: ReferenceClock(lambda: MONO + NS_PER_S))
    return path


def test_main_once_saves_settings(isolated: Path) -> None:
    output = io.StringIO()
    status = console.main(
        ["--once", "--latitude", "-17.1", "--longitude", "49.85", "--offset", "180"], output
    )
    assert status == 0
    assert load(isolated).settings == Settings(-17.1, 49.85, 180)
    text = output.getvalue()
    assert "15:00:01.000  UTC+03:00   [SYNCHRONISÉ]" in text
    assert "Printemps" in text


def test_main_rejects_invalid_settings(isolated: Path) -> None:
    output = io.StringIO()
    assert console.main(["--once", "--latitude", "95", "--longitude", "0"], output) == 2
    assert "Réglages refusés" in output.getvalue()
    assert not isolated.exists()


def test_main_loop_stops_on_interrupt(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupt(_: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("celestia.app.console.time.sleep", interrupt)
    output = io.StringIO()
    assert console.main([], output) == 0
    assert "\x1b[2J" in output.getvalue()


def test_worker_thread_runs_and_stops() -> None:
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, _good)
    worker.start()
    assert worker.first_done.wait(5)
    worker.stop()
    assert clock.read().tai_ns == TAI_NOW


def test_module_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(console, "main", lambda: 7)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module("celestia", run_name="__main__")
    assert raised.value.code == 7


def test_server_lines_and_explanations() -> None:
    reports = (
        ServerReport("a", True, 236_000_000, 118_000_000, 2_400_000, None),
        ServerReport("b", False, None, None, None, "b: timed out"),
        ServerReport("c", False, 240_000_000, 120_000_000, 900_000_000, "false ticker"),
    )
    lines = console.server_lines(reports)
    assert lines[1] == "    ✓ a — aller-retour 236 ms, borne ±118 ms, écart +2 ms"
    assert lines[2] == "    ✗ b — pas de réponse (délai dépassé) [b: timed out]"
    assert lines[3].startswith("    ✗ c — aller-retour 240 ms")
    assert "en désaccord" in lines[3]
    assert console.explain(None) == "raison inconnue"
    assert console.explain("odd") == "odd"


def test_frame_lists_servers() -> None:
    clock = ReferenceClock(lambda: MONO)
    reports = (ServerReport("a", True, 1_000_000, 500_000, 0, None),)
    worker = console.SyncWorker(
        clock, lambda: Synchronisation(MONO, TAI_NOW, 500_000, ("a",), (), reports)
    )
    worker.run_once()
    text, _ = console.frame(clock, worker, Settings(), None, None)
    assert "Serveurs NTP :" in text
    assert "✓ a — aller-retour 1 ms" in text


def test_failure_lists_servers() -> None:
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, _bad)
    worker.run_once()
    text, _ = console.frame(clock, worker, Settings(), None, None)
    assert "✗ a — pas de réponse (délai dépassé)" in text


def test_once_reports_unfinished_sync(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()

    def slow() -> Synchronisation:
        release.wait(5)
        return _good()

    monkeypatch.setattr(console, "synchronise", slow)
    monkeypatch.setattr(console, "FIRST_SYNC_WAIT_S", 0.05)
    output = io.StringIO()
    try:
        assert console.main(["--once"], output) == 0
    finally:
        release.set()
    text = output.getvalue()
    assert text.startswith("Synchronisation NTP en cours")
    assert "Synchronisation non terminée" in text
