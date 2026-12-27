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
from celestia.app.i18n import apply_language, decimal, tr
from celestia.astro.timescales import tai_ns_to_tt_ns, utc_to_tai_ns
from celestia.timesource.anchor import ANCHOR_FILE_NAME, AnchorKeeper
from celestia.timesource.clock import FrozenInstant, ReferenceClock
from celestia.timesource.constants import RESYNC_INTERVAL_NS, RETRY_INTERVAL_NS
from celestia.timesource.counter import monotonic_ns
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
from celestia.timesource.rtc import (
    EVENT_AGING,
    EVENT_INCOMPATIBLE,
    EVENT_REFUSED,
    EVENT_RESTARTED,
    EVENT_SET,
    EVENT_STOPPED,
    RtcSource,
    RtcStatus,
)
from celestia.timesource.rtc_calibration import RTC_FILE_NAME
from celestia.timesource.rtc_protocol import FLAG_EEPROM, FLAG_JUMPER, FLAG_OSF, FLAG_RTC_ERROR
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
RTC_TEST_NS: Final = 12 * _NS_PER_S
"""--rtc-test listens this long (detection, identity, a few edges)."""


def synchronise_sources() -> Synchronisation:
    """Synchronise with NTP, or with the USB GPS receiver if NTP fails (D-057)."""
    return with_gps_fallback(synchronise, synchronise_gps)


def parse_arguments(argv: Sequence[str]) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(
        prog="celestia", description=tr("CELESTIA — prototype console")
    )
    parser.add_argument(
        "--once", action="store_true", help=tr("afficher une seule fois puis quitter")
    )
    parser.add_argument(
        "--ntp-test",
        nargs="*",
        metavar=tr("SERVEUR"),
        help=tr(
            "tester chaque adresse des serveurs NTP indiqués (par défaut : la liste fixe), "
            "puis quitter"
        ),
    )
    parser.add_argument(
        "--gps-test",
        action="store_true",
        help=tr("écouter les récepteurs GPS USB et mesurer leur latence contre NTP, puis quitter"),
    )
    parser.add_argument(
        "--rtc-test",
        action="store_true",
        help=tr("interroger le module RTC USB et afficher son état, puis quitter"),
    )
    parser.add_argument("--latitude", type=float, help=tr("latitude WGS 84 en degrés décimaux"))
    parser.add_argument("--longitude", type=float, help=tr("longitude WGS 84 en degrés décimaux"))
    parser.add_argument(
        "--offset", type=int, help=tr("décalage fixe en minutes (ex. 180 = UTC+03:00)")
    )
    parser.add_argument("--lang", choices=("fr", "en"), help=tr("langue de l'interface (fr ou en)"))
    return parser.parse_args(argv)


class SyncWorker:
    """Background synchronisations every RESYNC_INTERVAL_NS (D-041)."""

    def __init__(
        self,
        clock: ReferenceClock,
        sync: Callable[[], Synchronisation] = synchronise_sources,
        on_sync: Callable[[Synchronisation], object] | None = None,
        rtc: RtcSource | None = None,
    ) -> None:
        """Prepare the worker; :meth:`start` launches it.

        ``on_sync`` receives each successful synchronisation (anchor saving, D-054).
        ``rtc`` is the RTC module, calibrated against each synchronisation (D-012).
        """
        self.clock = clock
        self._sync = sync
        self._on_sync = on_sync
        self.rtc = rtc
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
            if self.rtc is not None:
                self.rtc.on_sync(result)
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
        """Start the background threads (synchronisations, RTC module)."""
        if self.rtc is not None:
            self.rtc.start()
        threading.Thread(target=self._loop, name="celestia-ntp", daemon=True).start()

    def stop(self) -> None:
        """Ask the background threads to stop."""
        self._stop.set()
        if self.rtc is not None:
            self.rtc.stop()


def start_clock(
    state_file: Path,
    sync: Callable[[], Synchronisation] | None = None,
    keeper: AnchorKeeper | None = None,
    rtc: RtcSource | None = None,
) -> tuple[ReferenceClock, SyncWorker]:
    """Return the clock and its worker.

    The RTC module, when present and calibrated, gives the time at once
    (D-010). Otherwise the clock resumes from the previous run when the PC has
    not rebooted (D-054); after a reboot it shows the last synchronisation
    frozen (D-059).
    """
    clock = ReferenceClock()
    rtc = RtcSource(state_file.parent / RTC_FILE_NAME) if rtc is None else rtc
    clock.attach_rtc(rtc.reading)
    keeper = AnchorKeeper(state_file.parent / ANCHOR_FILE_NAME) if keeper is None else keeper
    restored = keeper.restored()
    if restored is not None:
        clock.restore(restored)
    else:
        last = keeper.last()
        if last is not None:
            clock.freeze(FrozenInstant(last.tai_ns, last.error_ns))
    return clock, SyncWorker(
        clock, synchronise_sources if sync is None else sync, keeper.record, rtc
    )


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
    """Return an explanation of a server failure (raw reason kept in brackets)."""
    if reason is None:
        return tr("raison inconnue")
    for key, text in _REASONS:
        if key in reason:
            return f"{tr(text)} [{reason}]"
    return reason


_RTC_EVENTS: Final = {
    EVENT_SET: "Module RTC remis à l'heure sur NTP (cavalier présent).",
    EVENT_RESTARTED: (
        "Module RTC : écart incompatible avec la calibration ; calibration reprise sur la "
        "dernière synchronisation."
    ),
    EVENT_AGING: "Module RTC : registre de vieillissement corrigé (dérive mesurée).",
    EVENT_STOPPED: (
        "Module RTC : oscillateur arrêté (pile de sauvegarde à remplacer). Son heure retarde "
        "d'une durée inconnue jusqu'à une remise à l'heure : placer le cavalier et connecter "
        "Internet."
    ),
    EVENT_REFUSED: "Module RTC : écriture refusée par le module (cavalier absent ?).",
    EVENT_INCOMPATIBLE: (
        "Module RTC : version de protocole incompatible ; mettre à jour le firmware ou CELESTIA."
    ),
}
"""French source messages of the module events (shown through ``tr``)."""


def rtc_notes(status: RtcStatus | None) -> tuple[str, ...]:
    """Return the warnings about the RTC module to show on the main screen."""
    if status is None or status.device is None:
        return ()
    notes = []
    if status.event in _RTC_EVENTS:
        notes.append(tr(_RTC_EVENTS[status.event]))
    if status.flags & FLAG_RTC_ERROR:
        notes.append(
            tr(
                "Module RTC : le DS3231 ne répond pas ou son signal 1 Hz n'arrive pas "
                "(câblage SDA, SCL, SQW à vérifier)."
            )
        )
    if status.flags & FLAG_JUMPER:
        notes.append(
            tr(
                "Cavalier du module RTC en place : écriture autorisée. Le retirer après la "
                "mise à l'heure."
            )
        )
    return tuple(notes)


def rtc_lines(status: RtcStatus | None) -> list[str]:
    """Return the diagnostic lines of the RTC module."""
    lines = [tr("  Module RTC :")]
    if status is None or status.device is None:
        lines.append(tr("    ✗ aucun module détecté (facultatif)"))
        return lines
    temperature = (
        ""
        if status.temperature_centi_c is None
        else f", {decimal(status.temperature_centi_c / 100, 2)} °C"
    )
    jumper = tr("cavalier présent") if status.flags & FLAG_JUMPER else tr("cavalier absent")
    eeprom = tr("EEPROM présente") if status.flags & FLAG_EEPROM else tr("sans EEPROM")
    mark = "✓" if status.usable else "✗"
    lines.append(
        f"    {mark} {status.device} — firmware {status.firmware}{temperature}, {jumper}, {eeprom}"
    )
    if status.flags & FLAG_OSF:
        lines.append(
            tr("      oscillateur arrêté (OSF) : heure du module en retard d'une durée inconnue")
        )
    elif not status.usable:
        lines.append(tr("      pas encore calibré : une synchronisation NTP ou GPS est nécessaire"))
    elif status.drift_ppm is None or status.drift_bound_ppm is None:
        lines.append(
            tr("      dérive non encore mesurée (au moins 6 h entre deux synchronisations)")
        )
    else:
        lines.append(
            tr("      dérive mesurée {drift} ppm ± {bound} ppm").format(
                drift=decimal(status.drift_ppm, 3).replace("-", "−"),
                bound=decimal(status.drift_bound_ppm, 3),
            )
        )
    if status.aging is not None:
        lines.append(tr("      registre de vieillissement : {aging}").format(aging=status.aging))
    return lines


def rtc_test(
    output: TextIO,
    source: RtcSource,
    monotonic_ns: Callable[[], int] = monotonic_ns,
    duration_ns: int = RTC_TEST_NS,
) -> int:
    """Listen to the RTC module for a few seconds and print its state; return 0."""
    output.write(tr("Test du module RTC : écoute des ports série…") + "\n")
    output.flush()
    deadline = monotonic_ns() + duration_ns
    while monotonic_ns() < deadline:
        if not source.step() and source.device is None:
            break
    output.write("\n".join(rtc_lines(source.status())) + "\n")
    source.stop()
    return 0


def _ms(value_ns: int, signed: bool = False) -> str:
    milliseconds = round(value_ns / 1_000_000)
    return f"{milliseconds:+d} ms" if signed else f"{milliseconds} ms"


def server_lines(reports: Sequence[ServerReport]) -> list[str]:
    """Return one diagnostic line per NTP server."""
    lines = [tr("  Serveurs NTP :")]
    for report in reports:
        if report.server.startswith(GPS_SOURCE_PREFIX) and report.error_ns is not None:
            lines.append(
                tr(
                    "    ✓ {server} — borne ±{bound} (latence de sortie supposée ≤ {latency})"
                ).format(
                    server=report.server,
                    bound=_ms(report.error_ns),
                    latency=_ms(GPS_LATENCY_MAX_NS),
                )
            )
            continue
        if report.delay_ns is None or report.error_ns is None or report.deviation_ns is None:
            lines.append(f"    ✗ {report.server} — {explain(report.reason)}")
            continue
        mark = "✓" if report.accepted else "✗"
        address = f" [{report.address}]" if report.address else ""
        detail = (
            tr("aller-retour {delay}, borne ±{bound}").format(
                delay=_ms(report.delay_ns), bound=_ms(report.error_ns)
            )
            + _breakdown(report.delay_ns, report.root_ns)
            + (
                tr(", strate {stratum}").format(stratum=report.stratum)
                if report.stratum is not None
                else ""
            )
            + tr(", écart {deviation}").format(deviation=_ms(report.deviation_ns, signed=True))
        )
        suffix = "" if report.accepted else f" — {explain(report.reason)}"
        lines.append(f"    {mark} {report.server}{address} — {detail}{suffix}")
    return lines


def _breakdown(delay_ns: int, root_ns: int | None) -> str:
    """Return `` (trajet ±20 ms + serveur ±104 ms)``: split of the error bound."""
    if root_ns is None:
        return ""
    return tr(" (trajet ±{path} + serveur ±{server})").format(
        path=_ms(delay_ns // 2), server=_ms(root_ns)
    )


def probe_lines(results: Sequence[ProbeResult]) -> list[str]:
    """Return one line per probed address (``--ntp-test``)."""
    lines = []
    for result in results:
        address = f" [{result.address}]" if result.address else ""
        count = (
            tr(" — {replies}/{attempts} réponses").format(
                replies=result.replies, attempts=result.attempts
            )
            if result.attempts
            else ""
        )
        if result.sample is None:
            lines.append(f"    ✗ {result.server}{address}{count} — {explain(result.error)}")
            continue
        sample = result.sample
        root_dispersion_ns = sample.root_ns - sample.root_delay_ns // 2
        lines.append(
            f"    ✓ {result.server}{address}{count} — "
            + tr("aller-retour {delay}, borne ±{bound}").format(
                delay=_ms(sample.delay_ns), bound=_ms(sample.error_ns)
            )
            + _breakdown(sample.delay_ns, sample.root_ns)
            + tr(", strate {stratum}").format(stratum=sample.stratum)
            + tr(" [délai racine {delay}, dispersion racine {dispersion}]").format(
                delay=_ms(sample.root_delay_ns), dispersion=_ms(root_dispersion_ns)
            )
        )
    return lines


def ntp_test(
    output: TextIO,
    servers: Sequence[str] = DEFAULT_SERVERS,
    probe_server: Callable[[str], list[ProbeResult]] = probe,
) -> int:
    """Probe every address of every server once and print the results; return 0."""
    output.write(
        tr(
            "Test NTP : chaque adresse interrogée {attempts} fois (attente {wait} s par requête)…"
        ).format(attempts=PROBE_ATTEMPTS, wait=f"{PROBE_TIMEOUT_S:.0f}")
        + "\n"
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
        return [tr("    ✗ {device} — aucune position valide reçue").format(device=device)]
    last = fixes[-1].utc.calendar()
    lines = [
        tr("    ✓ {device} — {count} positions, dernière {time} UTC").format(
            device=device,
            count=len(fixes),
            time=f"{last.hour:02d}:{last.minute:02d}:{last.second:02d}",
        )
    ]
    if clock is None:
        lines.append(tr("      Latence non mesurée : synchronisation NTP indisponible."))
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
        tr(
            "      Latence mesurée (début de trame - seconde UTC) : min {low}, "
            "médiane {median}, max {high} (± {bound} NTP) ; hypothèse actuelle ≤ {assumed}"
        ).format(
            low=_ms(latencies[0]),
            median=_ms(latencies[len(latencies) // 2]),
            high=_ms(latencies[-1]),
            bound=_ms(bound),
            assumed=_ms(GPS_LATENCY_MAX_NS),
        )
    )
    return lines


def gps_test(  # noqa: PLR0913, PLR0917 - injected collaborators
    output: TextIO,
    sync: Callable[[], Synchronisation] = synchronise,
    lister: Callable[[], list[str]] = candidate_ports,
    opener: Callable[[str], SerialPort] = open_port,
    monotonic_ns: Callable[[], int] = monotonic_ns,
    fixes_wanted: int = GPS_TEST_FIXES,
) -> int:
    """Listen to each serial port and measure the receiver latency against NTP; return 0."""
    output.write(tr("Test GPS : synchronisation NTP de référence…") + "\n")
    output.flush()
    clock: ReferenceClock | None = None
    try:
        result = sync()
    except SynchronisationError as error:
        output.write(
            tr("  NTP indisponible ({error}) : latence non mesurable.").format(error=error) + "\n"
        )
    else:
        clock = ReferenceClock(monotonic_ns)
        clock.apply(result)
        output.write(f"  NTP : ± {_ms(result.error_ns)}\n")
    devices = lister()
    if not devices:
        output.write(tr("  Aucun port série détecté.") + "\n")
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


def frame(  # noqa: PLR0913, PLR0917 - one argument per independent source
    clock: ReferenceClock,
    worker: SyncWorker,
    settings: Settings,
    astro: AstroState | None,
    problem: str | None,
    dim: bool = False,
) -> tuple[str, AstroState | None]:
    """Return the text of one frame and the (possibly refreshed) astronomical state.

    ``dim``: render the uncertain digits of the time faint (ANSI terminal, D-062).
    """
    reading = clock.read()
    if reading.tai_ns is not None:
        tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
        hemisphere = hemisphere_of(settings)
        if astro_is_stale(astro, tt_ns, hemisphere):
            astro = compute_astro(tt_ns, hemisphere)
    text = render_text(
        build_snapshot(reading, astro, settings, worker.servers, problem, worker.gps_port),
        dim=dim,
    )
    if worker.last_error is not None:
        text += "\n" + tr("  ! Dernière synchronisation échouée (détail ci-dessous).")
    status = None if worker.rtc is None else worker.rtc.status()
    for note in rtc_notes(status):
        text += f"\n  ! {note}"
    if worker.reports:
        text += "\n\n" + "\n".join(server_lines(worker.reports))
    if status is not None and status.device is not None:
        text += "\n\n" + "\n".join(rtc_lines(status))
    return text, astro


def _language_option(arguments: Sequence[str]) -> str | None:
    """Return the value of ``--lang`` before the command line is parsed (help language)."""
    for index, argument in enumerate(arguments):
        if argument.startswith("--lang="):
            return argument.split("=", 1)[1]
        if argument == "--lang" and index + 1 < len(arguments):
            return arguments[index + 1]
    return None


def _run_test(arguments: argparse.Namespace, output: TextIO, path: Path) -> int | None:
    """Run the diagnostic asked on the command line; return None if none was asked."""
    if arguments.gps_test:
        return gps_test(output)
    if arguments.rtc_test:
        return rtc_test(output, RtcSource(path.parent / RTC_FILE_NAME))
    if arguments.ntp_test is not None:
        return ntp_test(output, arguments.ntp_test) if arguments.ntp_test else ntp_test(output)
    return None


def _settings_from(arguments: argparse.Namespace, settings: Settings) -> Settings | None:
    """Return the settings changed by the command line, or None if it changes none."""
    if arguments.latitude is None and arguments.longitude is None and arguments.offset is None:
        return None
    return Settings(
        arguments.latitude if arguments.latitude is not None else settings.latitude_deg,
        arguments.longitude if arguments.longitude is not None else settings.longitude_deg,
        arguments.offset if arguments.offset is not None else settings.utc_offset_minutes,
        settings.language,
    )


def main(argv: Sequence[str] | None = None, output: TextIO = sys.stdout) -> int:
    """Run the console prototype; return the exit status."""
    raw = list(sys.argv[1:] if argv is None else argv)
    path = state_path()
    loaded = load(path)
    apply_language(_language_option(raw) or loaded.settings.language)
    arguments = parse_arguments(raw)
    tested = _run_test(arguments, output, path)
    if tested is not None:
        return tested
    settings, problem = loaded.settings, loaded.problem
    changed = _settings_from(arguments, settings)
    if changed is not None:
        settings = changed
        try:
            save(path, settings)
        except (StateError, OSError) as error:
            output.write(tr("Réglages refusés : {error}").format(error=error) + "\n")
            return 2
        problem = None
    clock, worker = start_clock(path)
    worker.start()
    astro: AstroState | None = None
    try:
        if arguments.once:
            output.write(
                tr(
                    "Synchronisation NTP en cours, puis GPS USB si NTP échoue (au plus {wait} s)…"
                ).format(wait=f"{FIRST_SYNC_WAIT_S:.0f}")
                + "\n"
            )
            output.flush()
            finished = worker.first_done.wait(FIRST_SYNC_WAIT_S)
            text, _ = frame(clock, worker, settings, astro, problem)
            if not finished:
                text += "\n" + tr(
                    "  ! Synchronisation non terminée après {wait} s "
                    "(aucune réponse exploitable des serveurs)."
                ).format(wait=f"{FIRST_SYNC_WAIT_S:.0f}")
            output.write(text + "\n")
            return 0
        ansi = enable_ansi()
        clear = _CLEAR if ansi else "\n" * 2
        while True:
            text, astro = frame(clock, worker, settings, astro, problem, ansi)
            output.write(clear + text + "\n")
            output.flush()
            time.sleep(1.0)
    except KeyboardInterrupt:
        return 0
    finally:
        worker.stop()
