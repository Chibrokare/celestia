"""Console prototype of CELESTIA (before the Dear PyGui interface, D-020).

``python -m celestia``: synchronises with NTP in the background, then shows
the display model once per second. The only settings accepted are the
coordinates and the UTC offset (D-006: never a time or a date).
"""

import argparse
import sys
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final, TextIO

from celestia.app.display import (
    AstroState,
    astro_is_stale,
    build_snapshot,
    compute_astro,
    hemisphere_of,
    render_text,
)
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_to_tai_ns
from celestia.timesource.anchor import ANCHOR_FILE_NAME, AnchorKeeper
from celestia.timesource.clock import FrozenInstant, ReferenceClock
from celestia.timesource.constants import RESYNC_INTERVAL_NS, RETRY_INTERVAL_NS
from celestia.timesource.gps import (
    GPS_LATENCY_MAX_NS,
    GPS_SOURCE_PREFIX,
    LISTEN_NS,
    GpsFix,
    SerialPort,
    candidate_ports,
    gps_port,
    open_port,
    read_fixes,
    synchronise_gps,
    with_gps_fallback,
)
from celestia.timesource.ntp import (
    DEFAULT_SERVERS,
    MAX_SYNC_DURATION_S,
    ServerReport,
    Synchronisation,
    SynchronisationError,
    synchronise,
)
from celestia.timesource.sntp import PROBE_ATTEMPTS, PROBE_TIMEOUT_S, ProbeResult, probe
from celestia.timesource.state import Settings, StateError, load, save, state_path

_CLEAR: Final = "\x1b[2J\x1b[H"
_STD_OUTPUT_HANDLE: Final = -11
_ENABLE_VIRTUAL_TERMINAL_PROCESSING: Final = 0x0004


def enable_ansi(platform: str = sys.platform) -> bool:
    """Let the Windows console interpret ANSI sequences (screen clearing); return success.

    cmd.exe prints ``←[2J←[H`` instead of clearing the screen until virtual
    terminal processing is enabled on the output handle.
    """
    if platform != "win32":
        return True
    import ctypes  # noqa: PLC0415 - Windows only

    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined,unused-ignore]
    handle = kernel32.GetStdHandle(_STD_OUTPUT_HANDLE)
    mode = ctypes.c_uint32()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(kernel32.SetConsoleMode(handle, mode.value | _ENABLE_VIRTUAL_TERMINAL_PROCESSING))


_NS_PER_S: Final = 1_000_000_000
FIRST_SYNC_WAIT_S: Final = MAX_SYNC_DURATION_S + LISTEN_NS / _NS_PER_S + 5.0
"""--once waits at most this long for the first synchronisation (NTP, then one GPS port)."""
GPS_TEST_FIXES: Final = 10


def synchronise_sources() -> Synchronisation:
    """Synchronise with NTP, or with the USB GPS receiver if NTP fails (D-057)."""
    return with_gps_fallback(synchronise, synchronise_gps)


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(prog="celestia", description="CELESTIA — prototype console")
    parser.add_argument("--once", action="store_true", help="afficher une seule fois puis quitter")
    parser.add_argument(
        "--ntp-test",
        nargs="*",
        metavar="SERVEUR",
        help="tester chaque adresse des serveurs NTP indiqués (par défaut : la liste fixe), "
        "puis quitter",
    )
    parser.add_argument(
        "--gps-test",
        action="store_true",
        help="écouter les récepteurs GPS USB et mesurer leur latence contre NTP, puis quitter",
    )
    parser.add_argument("--latitude", type=float, help="latitude WGS 84 en degrés décimaux")
    parser.add_argument("--longitude", type=float, help="longitude WGS 84 en degrés décimaux")
    parser.add_argument("--offset", type=int, help="décalage fixe en minutes (ex. 180 = UTC+03:00)")
    return parser.parse_args(argv)


class SyncWorker:
    """Background synchronisations every RESYNC_INTERVAL_NS (D-041)."""

    def __init__(
        self,
        clock: ReferenceClock,
        sync: Callable[[], Synchronisation] = synchronise_sources,
        on_sync: Callable[[Synchronisation], object] | None = None,
    ) -> None:
        """Prepare the worker; :meth:`start` launches it.

        ``on_sync`` receives each successful synchronisation (anchor saving, D-054).
        """
        self.clock = clock
        self._sync = sync
        self._on_sync = on_sync
        self.succeeded = False
        self.servers = 0
        self.gps_port: str | None = None
        self.reports: tuple[ServerReport, ...] = ()
        self.last_error: str | None = None
        self.first_done = threading.Event()
        self._stop = threading.Event()

    def run_once(self) -> None:
        """Synchronise once and feed the clock."""
        try:
            result = self._sync()
        except SynchronisationError as error:
            self.last_error = str(error)
            self.reports = error.reports
        else:
            self.clock.apply(result)
            if self._on_sync is not None:
                self._on_sync(result)
            self.succeeded = True
            self.servers = len(result.accepted)
            self.gps_port = gps_port(result)
            self.reports = result.reports
            self.last_error = None
        self.first_done.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.run_once()
            interval = RESYNC_INTERVAL_NS if self.succeeded else RETRY_INTERVAL_NS
            self._stop.wait(interval / _NS_PER_S)

    def start(self) -> None:
        """Start the background thread."""
        threading.Thread(target=self._loop, name="celestia-ntp", daemon=True).start()

    def stop(self) -> None:
        """Ask the background thread to stop."""
        self._stop.set()


def start_clock(
    state_file: Path,
    sync: Callable[[], Synchronisation] | None = None,
    keeper: AnchorKeeper | None = None,
) -> tuple[ReferenceClock, SyncWorker]:
    """Return the clock and its worker.

    The clock resumes from the previous run when the PC has not rebooted
    (D-054); after a reboot it shows the last synchronisation frozen (D-059).
    """
    clock = ReferenceClock()
    keeper = AnchorKeeper(state_file.parent / ANCHOR_FILE_NAME) if keeper is None else keeper
    restored = keeper.restored()
    if restored is not None:
        clock.restore(restored)
    else:
        last = keeper.last()
        if last is not None:
            clock.freeze(FrozenInstant(last.tai_ns, last.error_ns))
    return clock, SyncWorker(clock, synchronise_sources if sync is None else sync, keeper.record)


_REASONS: Final = (
    ("timed out", "pas de réponse (délai dépassé)"),
    ("getaddrinfo", "nom introuvable (DNS)"),
    ("Name or service not known", "nom introuvable (DNS)"),
    ("unreachable", "réseau injoignable"),
    ("false ticker", "écarté : en désaccord avec les autres serveurs"),
    ("duplicate of", "non compté : même réseau qu'un autre serveur retenu"),
    ("kiss-o'-death", "refus du serveur (kiss-o'-death)"),
    ("not synchronised", "serveur non synchronisé"),
    ("does not match", "réponse ne correspondant pas à la requête"),
    ("no GPS receiver", "aucun récepteur GPS USB détecté"),
    ("cannot open port", "port série inaccessible (utilisé par un autre logiciel ?)"),
    ("no NMEA data", "aucune trame NMEA (pas un récepteur GPS)"),
    ("no valid GPS fix", "pas de position valide (antenne sans vue dégagée du ciel ?)"),
    ("week rollover", "date GPS invalide (récepteur ancien : semaine GPS)"),
    ("inconsistent GPS times", "trames GPS incohérentes entre elles"),
)


def explain(reason: str | None) -> str:
    """Return a French explanation of a server failure (raw reason kept in brackets)."""
    if reason is None:
        return "raison inconnue"
    for key, text in _REASONS:
        if key in reason:
            return f"{text} [{reason}]"
    return reason


def _ms(value_ns: int, signed: bool = False) -> str:
    milliseconds = round(value_ns / 1_000_000)
    return f"{milliseconds:+d} ms" if signed else f"{milliseconds} ms"


def server_lines(reports: Sequence[ServerReport]) -> list[str]:
    """Return one diagnostic line per NTP server."""
    lines = ["  Serveurs NTP :"]
    for report in reports:
        if report.server.startswith(GPS_SOURCE_PREFIX) and report.error_ns is not None:
            lines.append(
                f"    ✓ {report.server} — borne ±{_ms(report.error_ns)} "
                f"(latence de sortie supposée ≤ {_ms(GPS_LATENCY_MAX_NS)})"
            )
            continue
        if report.delay_ns is None or report.error_ns is None or report.deviation_ns is None:
            lines.append(f"    ✗ {report.server} — {explain(report.reason)}")
            continue
        mark = "✓" if report.accepted else "✗"
        address = f" [{report.address}]" if report.address else ""
        detail = (
            f"aller-retour {_ms(report.delay_ns)}, borne ±{_ms(report.error_ns)}"
            + _breakdown(report.delay_ns, report.root_ns)
            + (f", strate {report.stratum}" if report.stratum is not None else "")
            + f", écart {_ms(report.deviation_ns, signed=True)}"
        )
        suffix = "" if report.accepted else f" — {explain(report.reason)}"
        lines.append(f"    {mark} {report.server}{address} — {detail}{suffix}")
    return lines


def _breakdown(delay_ns: int, root_ns: int | None) -> str:
    """Return `` (trajet ±20 ms + serveur ±104 ms)``: split of the error bound."""
    if root_ns is None:
        return ""
    return f" (trajet ±{_ms(delay_ns // 2)} + serveur ±{_ms(root_ns)})"


def probe_lines(results: Sequence[ProbeResult]) -> list[str]:
    """Return one line per probed address (``--ntp-test``)."""
    lines = []
    for result in results:
        address = f" [{result.address}]" if result.address else ""
        count = f" — {result.replies}/{result.attempts} réponses" if result.attempts else ""
        if result.sample is None:
            lines.append(f"    ✗ {result.server}{address}{count} — {explain(result.error)}")
            continue
        sample = result.sample
        root_dispersion_ns = sample.root_ns - sample.root_delay_ns // 2
        lines.append(
            f"    ✓ {result.server}{address}{count} — aller-retour {_ms(sample.delay_ns)}, "
            f"borne ±{_ms(sample.error_ns)}{_breakdown(sample.delay_ns, sample.root_ns)}, "
            f"strate {sample.stratum} [délai racine {_ms(sample.root_delay_ns)}, "
            f"dispersion racine {_ms(root_dispersion_ns)}]"
        )
    return lines


def ntp_test(
    output: TextIO,
    servers: Sequence[str] = DEFAULT_SERVERS,
    probe_server: Callable[[str], list[ProbeResult]] = probe,
) -> int:
    """Probe every address of every server once and print the results; return 0."""
    output.write(
        f"Test NTP : chaque adresse interrogée {PROBE_ATTEMPTS} fois "
        f"(attente {PROBE_TIMEOUT_S:.0f} s par requête)…\n"
    )
    output.flush()
    with ThreadPoolExecutor(max_workers=max(1, len(servers))) as pool:
        results = list(pool.map(probe_server, servers))
    for server_results in results:
        output.write("\n".join(probe_lines(server_results)) + "\n")
    return 0


def gps_latency_lines(
    device: str, fixes: Sequence[GpsFix], clock: ReferenceClock | None
) -> list[str]:
    """Return the ``--gps-test`` lines of one port: fixes and, with NTP, measured latency."""
    if not fixes:
        return [f"    ✗ {device} — aucune position valide reçue"]
    last = fixes[-1].utc.calendar()
    lines = [
        f"    ✓ {device} — {len(fixes)} positions, dernière "
        f"{last.hour:02d}:{last.minute:02d}:{last.second:02d} UTC"
    ]
    if clock is None:
        lines.append("      Latence non mesurée : synchronisation NTP indisponible.")
        return lines
    latencies = []
    bound = 0
    for fix in fixes:
        reading = clock.read(fix.mono_ns)
        if reading.tai_ns is None or reading.uncertainty_ns is None:  # pragma: no cover
            continue
        latencies.append(reading.tai_ns - utc_to_tai_ns(fix.utc))
        bound = max(bound, reading.uncertainty_ns)
    latencies.sort()
    lines.append(
        f"      Latence mesurée (début de trame - seconde UTC) : min {_ms(latencies[0])}, "
        f"médiane {_ms(latencies[len(latencies) // 2])}, max {_ms(latencies[-1])} "
        f"(± {_ms(bound)} NTP) ; hypothèse actuelle ≤ {_ms(GPS_LATENCY_MAX_NS)}"
    )
    return lines


def gps_test(  # noqa: PLR0913, PLR0917 - injected collaborators
    output: TextIO,
    sync: Callable[[], Synchronisation] = synchronise,
    lister: Callable[[], list[str]] = candidate_ports,
    opener: Callable[[str], SerialPort] = open_port,
    monotonic_ns: Callable[[], int] = time.perf_counter_ns,
    fixes_wanted: int = GPS_TEST_FIXES,
) -> int:
    """Listen to each serial port and measure the receiver latency against NTP; return 0."""
    output.write("Test GPS : synchronisation NTP de référence…\n")
    output.flush()
    clock: ReferenceClock | None = None
    try:
        result = sync()
    except SynchronisationError as error:
        output.write(f"  NTP indisponible ({error}) : latence non mesurable.\n")
    else:
        clock = ReferenceClock(monotonic_ns)
        clock.apply(result)
        output.write(f"  NTP : ± {_ms(result.error_ns)}\n")
    devices = lister()
    if not devices:
        output.write("  Aucun port série détecté.\n")
        return 0
    for device in devices:
        try:
            port = opener(device)
        except OSError as error:
            output.write(f"    ✗ {device} — {explain(f'cannot open port: {error}')}\n")
            continue
        try:
            fixes, _ = read_fixes(port, monotonic_ns, fixes_wanted, (fixes_wanted + 3) * _NS_PER_S)
        finally:
            port.close()
        output.write("\n".join(gps_latency_lines(device, fixes, clock)) + "\n")
    return 0


def frame(
    clock: ReferenceClock,
    worker: SyncWorker,
    settings: Settings,
    astro: AstroState | None,
    problem: str | None,
) -> tuple[str, AstroState | None]:
    """Return the text of one frame and the (possibly refreshed) astronomical state."""
    reading = clock.read()
    if reading.tai_ns is not None:
        tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
        hemisphere = hemisphere_of(settings)
        if astro_is_stale(astro, tt_ns, hemisphere):
            astro = compute_astro(tt_ns, hemisphere)
    text = render_text(
        build_snapshot(reading, astro, settings, worker.servers, problem, worker.gps_port)
    )
    if worker.last_error is not None:
        text += "\n  ! Dernière synchronisation échouée (détail ci-dessous)."
    if worker.reports:
        text += "\n\n" + "\n".join(server_lines(worker.reports))
    return text, astro


def main(argv: Sequence[str] | None = None, output: TextIO = sys.stdout) -> int:
    """Run the console prototype; return the exit status."""
    arguments = parse_arguments(sys.argv[1:] if argv is None else argv)
    if arguments.gps_test:
        return gps_test(output)
    if arguments.ntp_test is not None:
        if arguments.ntp_test:
            return ntp_test(output, arguments.ntp_test)
        return ntp_test(output)
    path = state_path()
    loaded = load(path)
    settings, problem = loaded.settings, loaded.problem
    if (
        arguments.latitude is not None
        or arguments.longitude is not None
        or arguments.offset is not None
    ):
        settings = Settings(
            arguments.latitude if arguments.latitude is not None else settings.latitude_deg,
            arguments.longitude if arguments.longitude is not None else settings.longitude_deg,
            arguments.offset if arguments.offset is not None else settings.utc_offset_minutes,
        )
        try:
            save(path, settings)
        except (StateError, OSError) as error:
            output.write(f"Réglages refusés : {error}\n")
            return 2
        problem = None
    clock, worker = start_clock(path)
    worker.start()
    astro: AstroState | None = None
    try:
        if arguments.once:
            output.write(
                f"Synchronisation NTP en cours, puis GPS USB si NTP échoue "
                f"(au plus {FIRST_SYNC_WAIT_S:.0f} s)…\n"
            )
            output.flush()
            finished = worker.first_done.wait(FIRST_SYNC_WAIT_S)
            text, _ = frame(clock, worker, settings, astro, problem)
            if not finished:
                text += (
                    f"\n  ! Synchronisation non terminée après {FIRST_SYNC_WAIT_S:.0f} s "
                    "(aucune réponse exploitable des serveurs)."
                )
            output.write(text + "\n")
            return 0
        clear = _CLEAR if enable_ansi() else "\n" * 2
        while True:
            text, astro = frame(clock, worker, settings, astro, problem)
            output.write(clear + text + "\n")
            output.flush()
            time.sleep(1.0)
    except KeyboardInterrupt:
        return 0
    finally:
        worker.stop()
