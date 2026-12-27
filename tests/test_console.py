"""Tests of celestia.app.console (prototype, no network)."""

import io
import runpy
import sys
import threading
from pathlib import Path

import pytest

from celestia import __main__ as entry
from celestia.app import console, gui
from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ReferenceClock
from celestia.timesource.ntp import ServerReport, Synchronisation, SynchronisationError
from celestia.timesource.rtc import RtcSource
from celestia.timesource.sntp import NtpSample, ProbeResult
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
    monkeypatch.setattr(console, "synchronise_gps", _bad)
    monkeypatch.setattr(console, "ReferenceClock", lambda: ReferenceClock(lambda: MONO + NS_PER_S))
    # No serial port is touched by the tests: the RTC source finds no module.
    monkeypatch.setattr(console, "RtcSource", lambda file: RtcSource(file, list))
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
    monkeypatch.setattr(console, "enable_ansi", lambda: True)
    output = io.StringIO()
    assert console.main([], output) == 0
    assert "\x1b[2J" in output.getvalue()


def test_main_loop_without_ansi_console(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A console that refuses ANSI sequences (old cmd.exe, redirected output) gets none."""

    def interrupt(_: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("celestia.app.console.time.sleep", interrupt)
    monkeypatch.setattr(console, "enable_ansi", lambda: False)
    output = io.StringIO()
    assert console.main([], output) == 0
    assert "CELESTIA" in output.getvalue()
    assert "\x1b[" not in output.getvalue()


def test_worker_thread_runs_and_stops() -> None:
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, _good)
    worker.start()
    assert worker.first_done.wait(5)
    worker.stop()
    assert clock.read().tai_ns == TAI_NOW


def test_module_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[list[str]] = []

    def fake_main(argv: list[str]) -> int:
        received.append(argv)
        return 7

    monkeypatch.setattr(console, "main", fake_main)
    monkeypatch.setattr("sys.argv", ["celestia", "--console", "--once"])
    monkeypatch.delitem(sys.modules, "celestia.__main__", raising=False)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module("celestia", run_name="__main__")
    assert raised.value.code == 7
    assert received == [["--once"]]


def test_entry_point_chooses_interface(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gui, "main", lambda language=None: 3 if language is None else 4)
    monkeypatch.setattr(console, "main", lambda argv: 5)
    assert entry.main([]) == 3
    assert entry.main(["--latitude=-16.8"]) == 5
    monkeypatch.setattr("sys.argv", ["celestia"])
    assert entry.main() == 3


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
    assert console.explain("duplicate of a (same network)").startswith("non compté : même réseau")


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


def test_ntp_test_mode() -> None:
    sample = NtpSample("ok", 0, 0, 124_000_000, 39_000_000, 3, 0, 104_500_000, 9_000_000)

    def fake_probe(server: str) -> list[ProbeResult]:
        if server == "bad":
            return [ProbeResult("bad", "192.0.2.9", None, "bad: timed out", 0, 3)]
        if server == "dns":
            return [ProbeResult("dns", "", None, "dns: getaddrinfo failed", 0, 0)]
        return [ProbeResult("ok", "162.159.200.1", sample, None, 3, 3)]

    output = io.StringIO()
    assert console.ntp_test(output, ("ok", "bad", "dns"), fake_probe) == 0
    text = output.getvalue()
    assert "✓ ok [162.159.200.1] — 3/3 réponses — aller-retour 39 ms, borne ±124 ms" in text
    assert "(trajet ±20 ms + serveur ±104 ms), strate 3" in text
    assert "[délai racine 9 ms, dispersion racine 100 ms]" in text
    assert "✗ bad [192.0.2.9] — 0/3 réponses — pas de réponse" in text
    assert "✗ dns — nom introuvable (DNS)" in text


def test_main_ntp_test(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, ...]] = []

    def fake(output: object, servers: tuple[str, ...] = ("défaut",)) -> int:
        calls.append(tuple(servers))
        return 0

    monkeypatch.setattr(console, "ntp_test", fake)
    assert console.main(["--ntp-test"], io.StringIO()) == 0
    assert console.main(["--ntp-test", "a.example", "b.example"], io.StringIO()) == 0
    assert calls == [("défaut",), ("a.example", "b.example")]


def test_server_lines_with_breakdown() -> None:
    report = ServerReport("c", True, 39_000_000, 124_000_000, 0, None, 3, 104_000_000, "1.2.3.4")
    line = console.server_lines([report])[1]
    assert line == (
        "    ✓ c [1.2.3.4] — aller-retour 39 ms, borne ±124 ms "
        "(trajet ±20 ms + serveur ±104 ms), strate 3, écart +0 ms"
    )


class _Kernel32:
    def __init__(self, console: bool) -> None:
        self.console = console
        self.mode = 0

    def GetStdHandle(self, handle: int) -> int:  # noqa: N802 - Windows API name
        return handle

    def GetConsoleMode(self, handle: int, mode: object) -> int:  # noqa: N802
        return int(self.console)

    def SetConsoleMode(self, handle: int, mode: int) -> int:  # noqa: N802
        self.mode = mode
        return 1


def test_enable_ansi(monkeypatch: pytest.MonkeyPatch) -> None:
    import ctypes  # noqa: PLC0415

    assert console.enable_ansi("linux")
    kernel = _Kernel32(console=True)
    monkeypatch.setattr(ctypes, "windll", type("W", (), {"kernel32": kernel}), raising=False)
    assert console.enable_ansi("win32")
    assert kernel.mode & 0x0004
    monkeypatch.setattr(
        ctypes, "windll", type("W", (), {"kernel32": _Kernel32(False)}), raising=False
    )
    assert not console.enable_ansi("win32")


def test_main_loop_without_ansi(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupt(_: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("celestia.app.console.time.sleep", interrupt)
    monkeypatch.setattr(console, "enable_ansi", lambda: False)
    monkeypatch.setattr(console.SyncWorker, "start", lambda self: None)
    output = io.StringIO()
    assert console.main([], output) == 0
    assert output.getvalue().startswith("\n\nCELESTIA")


def test_worker_records_successful_syncs_and_retries_sooner() -> None:
    from celestia.timesource.constants import RESYNC_INTERVAL_NS, RETRY_INTERVAL_NS  # noqa: PLC0415

    recorded: list[object] = []
    clock = ReferenceClock(lambda: MONO)
    failing = console.SyncWorker(clock, _bad, recorded.append)
    failing.run_once()
    assert recorded == []
    assert not failing.succeeded
    worker = console.SyncWorker(clock, _good, recorded.append)
    worker.run_once()
    assert len(recorded) == 1
    assert worker.succeeded
    assert RETRY_INTERVAL_NS < RESYNC_INTERVAL_NS


def test_start_clock_resumes_previous_run(tmp_path: Path) -> None:
    from celestia.timesource import anchor  # noqa: PLC0415
    from celestia.timesource.ntp import Synchronisation  # noqa: PLC0415

    path = tmp_path / anchor.ANCHOR_FILE_NAME
    anchor.save(path, anchor.Anchor("boot-x", NS_PER_S, TAI_NOW, 1))
    keeper = anchor.AnchorKeeper(path, lambda: "boot-x", lambda: 2 * NS_PER_S)
    clock, worker = console.start_clock(
        tmp_path / STATE_FILE_NAME, lambda: Synchronisation(0, 0, 1, (), ()), keeper
    )
    reading = clock.read()
    assert reading.restored
    assert reading.status.value == "unverified"
    assert worker.servers == 0
    fresh, _ = console.start_clock(tmp_path / "other" / STATE_FILE_NAME)
    assert fresh.read().tai_ns is None


def test_start_clock_freezes_after_reboot(tmp_path: Path) -> None:
    from celestia.timesource import anchor  # noqa: PLC0415
    from celestia.timesource.ntp import Synchronisation  # noqa: PLC0415

    path = tmp_path / anchor.ANCHOR_FILE_NAME
    anchor.save(path, anchor.Anchor("boot-x", NS_PER_S, TAI_NOW, 140_000_000))
    keeper = anchor.AnchorKeeper(path, lambda: "boot-y", lambda: 2 * NS_PER_S)
    clock, worker = console.start_clock(
        tmp_path / STATE_FILE_NAME, lambda: Synchronisation(0, 0, 1, (), ()), keeper
    )
    reading = clock.read()
    assert reading.frozen
    assert reading.status.value == "frozen"
    assert (reading.tai_ns, reading.uncertainty_ns) == (TAI_NOW, 140_000_000)
    text, _ = console.frame(clock, worker, Settings(None, None, 180), None, None)
    assert "[FIGÉ · DERNIÈRE SYNCHRO]" in text
    assert "temps écoulé inconnu" in text
    assert "redémarrage du PC" in text


# --- GPS (D-057) --------------------------------------------------------------------------------


def _gps_ok() -> Synchronisation:
    report = ServerReport("GPS COM4", True, 0, 260_000_000, 0, None)
    return Synchronisation(MONO, TAI_NOW, 260_000_000, ("GPS COM4",), (), (report,))


def test_sources_fall_back_to_gps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(console, "synchronise", _bad)
    monkeypatch.setattr(console, "synchronise_gps", _gps_ok)
    result = console.synchronise_sources()
    assert result.accepted == ("GPS COM4",)
    assert result.reports[0].server == "a"
    clock = ReferenceClock(lambda: MONO)
    worker = console.SyncWorker(clock, console.synchronise_sources)
    worker.run_once()
    assert worker.gps_port == "COM4"
    text, _ = console.frame(clock, worker, Settings(), None, None)
    assert "Source : GPS USB (COM4) + compteur monotone" in text
    assert "✓ GPS COM4 — borne ±260 ms (latence de sortie supposée ≤ 500 ms)" in text
    assert "✗ a — pas de réponse" in text


@pytest.mark.parametrize(
    ("reason", "start"),
    [
        ("no GPS receiver", "aucun récepteur GPS USB"),
        ("cannot open port: busy", "port série inaccessible"),
        ("no NMEA data", "aucune trame NMEA"),
        ("no valid GPS fix", "pas de position valide"),
        ("GPS date before 2026-10-01 (week rollover?)", "date GPS invalide"),
        ("inconsistent GPS times", "trames GPS incohérentes"),
    ],
)
def test_explain_gps(reason: str, start: str) -> None:
    assert console.explain(reason).startswith(start)


def _gps_port_factory(clock: list[int]):  # type: ignore[no-untyped-def]
    from tests.fake_gps import FakePort, bursts  # noqa: PLC0415

    first = utc_from_calendar(2026, 10, 9, 12, 0, 0)

    def opener(device: str) -> FakePort:
        if device == "COM1":
            raise OSError("busy")
        clock[0] = MONO - NS_PER_S // 2
        return FakePort(bursts(first, 6 if device == "COM4" else 0, 120_000_000), clock)

    return opener


def test_gps_test_measures_latency() -> None:
    clock = [MONO]
    output = io.StringIO()
    sync = lambda: Synchronisation(MONO, TAI_NOW, 8_000_000, ("a",), ())  # noqa: E731
    code = console.gps_test(
        output, sync, lambda: ["COM1", "COM2", "COM4"], _gps_port_factory(clock),
        lambda: clock[0], 4,
    )  # fmt: skip
    assert code == 0
    text = output.getvalue()
    assert "NTP : ± 8 ms" in text
    assert "✗ COM1 — port série inaccessible" in text
    assert "✗ COM2 — aucune position valide reçue" in text
    assert "✓ COM4 — 4 positions, dernière 12:00:04 UTC" in text
    assert (
        "min 120 ms, médiane 120 ms, max 120 ms (± 8 ms NTP) ; hypothèse actuelle ≤ 500 ms" in text
    )


def test_gps_test_without_ntp_or_ports() -> None:
    clock = [MONO]
    output = io.StringIO()
    console.gps_test(output, _bad, lambda: ["COM4"], _gps_port_factory(clock), lambda: clock[0], 3)
    assert "NTP indisponible" in output.getvalue()
    assert "Latence non mesurée" in output.getvalue()
    output = io.StringIO()
    console.gps_test(output, _bad, list)
    assert "Aucun port série détecté." in output.getvalue()


def test_gps_test_option(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(console, "gps_test", lambda output: 7)
    assert console.main(["--gps-test"], io.StringIO()) == 7
    assert "--gps-test" in entry.CONSOLE_OPTIONS
