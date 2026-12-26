"""USB GPS receiver (NMEA 0183) as a time source when NTP fails (D-057).

Chain (CONTEXT.md §4.1, rank 2 after NTP):

1. The receiver sends one burst of NMEA sentences per second, shortly after
   the UTC second it describes; the RMC sentence carries that second
   (``hhmmss``, ``ddmmyy``) and its validity (``A``).
2. The host timestamps the first byte of each burst with the monotonic
   counter (gap of at least BURST_GAP_NS before it).
3. UTC at the start of the burst lies in
   ``[rmc, rmc + GPS_LATENCY_MAX_NS + READ_RESOLUTION_NS]``; the intervals of
   several consecutive bursts, carried to the last one by the monotonic
   counter, are intersected. An empty intersection rejects the receiver.

The output latency of a receiver is not published as a bound by every
maker: GPS_LATENCY_MAX_NS is a conservative assumption (R-23), to be
replaced by a measurement against NTP (``--gps-test``).

Only the RMC sentence is used (UTC directly, no GPS-UTC leap second to
apply). Dates before GPS_MIN_DATE are rejected (week-number rollover of old
receivers). The serial port is read only; nothing is ever written to the
receiver. The system clock is never read.
"""

from collections.abc import Callable, Sequence
from typing import Final, NamedTuple, Protocol

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import UtcTime, utc_from_calendar, utc_to_tai_ns
from celestia.calendar.gregorian import days_from_civil
from celestia.timesource.constants import ASSUMED_MONO_DRIFT_PPM
from celestia.timesource.counter import monotonic_ns
from celestia.timesource.ntp import ServerReport, Synchronisation, SynchronisationError

_NS_PER_MS: Final = 1_000_000

GPS_SOURCE_PREFIX: Final = "GPS "
"""Prefix of the source name in :class:`Synchronisation` (``GPS COM3``)."""
GPS_BAUD: Final = 9600
"""NMEA 0183 default rate (ignored by USB CDC receivers such as u-blox)."""
READ_TIMEOUT_S: Final = 0.05
BURST_GAP_NS: Final = 100 * _NS_PER_MS
"""Silence that separates two bursts (1 Hz output)."""
READ_RESOLUTION_NS: Final = 20 * _NS_PER_MS
"""Bound of the delay between the arrival of a byte and its timestamp (USB, scheduler)."""
GPS_LATENCY_MAX_NS: Final = 500 * _NS_PER_MS
"""Assumed bound of the delay between the UTC second and the start of its burst (R-23)."""
MIN_FIXES: Final = 3
LISTEN_NS: Final = 8 * NS_PER_S
"""Listening time per port, enough for MIN_FIXES bursts after the discarded first one."""
GPS_MIN_DATE: Final = (2026, 10, 1)
"""Earliest plausible date: earlier dates reveal a week-number rollover."""
_GPS_MIN_DAYS: Final = days_from_civil(*GPS_MIN_DATE)
_RMC_FIELDS: Final = 10
_SKIPPED_DESCRIPTIONS: Final = ("bluetooth",)
_UBLOX_VID: Final = 0x1546
_RTC_MODULE_VID: Final = 0x2E8A
"""USB vendor of the RTC module's microcontroller: its port is left to ``timesource.rtc``."""


class SerialPort(Protocol):
    """Subset of ``serial.Serial`` used here."""

    @property
    def in_waiting(self) -> int:
        """Bytes already received."""
        ...

    def read(self, size: int = 1) -> bytes:
        """Read up to ``size`` bytes, waiting at most the port timeout."""
        ...

    def close(self) -> None:
        """Release the port."""
        ...


class GpsFix(NamedTuple):
    """UTC second of an RMC sentence and monotonic counter at the start of its burst."""

    mono_ns: int
    utc: UtcTime


def checksum_ok(sentence: str) -> bool:
    """Return True if ``$...*hh`` carries a correct NMEA checksum."""
    if not sentence.startswith("$") or len(sentence) < 4 or sentence[-3] != "*":
        return False
    value = 0
    for character in sentence[1:-3]:
        value ^= ord(character)
    try:
        return value == int(sentence[-2:], 16)
    except ValueError:
        return False


def parse_rmc(sentence: str) -> UtcTime | None:
    """Return the UTC instant of a valid RMC sentence, or None.

    None for any other sentence, a bad checksum, a fix flagged invalid
    (status other than ``A``) or malformed fields. Two-digit years are read
    as 2000-2099.
    """
    if not checksum_ok(sentence):
        return None
    fields = sentence[1:-3].split(",")
    if len(fields) < _RMC_FIELDS or fields[0][2:] != "RMC" or fields[2] != "A":
        return None
    clock, date = fields[1], fields[9]
    if len(clock) < 6 or len(date) != 6:
        return None
    try:
        hour, minute, second = int(clock[0:2]), int(clock[2:4]), int(clock[4:6])
        fraction = clock[6:]
        nanosecond = round(float(fraction) * NS_PER_S) if fraction else 0
        day, month, year = int(date[0:2]), int(date[2:4]), 2000 + int(date[4:6])
        return utc_from_calendar(year, month, day, hour, minute, second, nanosecond)
    except ValueError:
        return None


def read_fixes(
    port: SerialPort,
    monotonic_ns: Callable[[], int],
    wanted: int = MIN_FIXES,
    duration_ns: int = LISTEN_NS,
) -> tuple[list[GpsFix], int]:
    """Listen to ``port``; return the fixes (one per burst) and the count of NMEA sentences.

    The first burst is discarded: it may have started before the listening.
    """
    start = monotonic_ns()
    fixes: list[GpsFix] = []
    sentences = 0
    bursts = 0
    burst_mono = start
    last_byte: int | None = None
    fixed_burst = -1
    pending = b""
    while len(fixes) < wanted and monotonic_ns() - start < duration_ns:
        chunk = port.read(max(1, port.in_waiting))
        now = monotonic_ns()
        if not chunk:
            continue
        if last_byte is None or now - last_byte >= BURST_GAP_NS:
            bursts += 1
            burst_mono = now
        last_byte = now
        *lines, pending = (pending + chunk).split(b"\n")
        for raw in lines:
            text = raw.decode("ascii", "replace").strip()
            if not text.startswith("$"):
                continue
            sentences += 1
            utc = parse_rmc(text)
            if utc is not None and bursts > 1 and fixed_burst != bursts:
                fixes.append(GpsFix(burst_mono, utc))
                fixed_burst = bursts
    return fixes, sentences


def combine_fixes(fixes: Sequence[GpsFix]) -> tuple[int, int, int]:
    """Return ``(mono_ns, tai_ns, error_ns)`` at the last burst from intersected intervals.

    Raises:
        ValueError: If the intervals do not intersect, or a date is implausible.
    """
    reference = fixes[-1].mono_ns
    low, high = -(2**62), 2**62
    for fix in fixes:
        if fix.utc.days < _GPS_MIN_DAYS:
            raise ValueError("GPS date before 2026-10-01 (week rollover?)")
        span = reference - fix.mono_ns
        drift = span * ASSUMED_MONO_DRIFT_PPM // 1_000_000
        start = utc_to_tai_ns(fix.utc) + span
        low = max(low, start - drift)
        high = min(high, start + GPS_LATENCY_MAX_NS + READ_RESOLUTION_NS + drift)
    if low > high:
        raise ValueError("inconsistent GPS times")
    return reference, (low + high) // 2, (high - low + 1) // 2


def candidate_ports() -> list[str]:  # pragma: no cover - lists the host's serial ports
    """Return the serial ports to probe, u-blox receivers first.

    Bluetooth links and the RTC module are skipped.
    """
    from serial.tools import list_ports  # type: ignore[import-untyped]  # noqa: PLC0415

    ports = [
        port
        for port in list_ports.comports()
        if port.vid != _RTC_MODULE_VID
        and not any(word in (port.description or "").lower() for word in _SKIPPED_DESCRIPTIONS)
    ]
    ports.sort(key=lambda port: (port.vid != _UBLOX_VID, port.device))
    return [port.device for port in ports]


def open_port(device: str) -> SerialPort:  # pragma: no cover - opens real hardware
    """Open ``device`` read-only in practice (nothing is written) and drop stale input."""
    import serial  # type: ignore[import-untyped]  # noqa: PLC0415

    port: SerialPort = serial.Serial(device, GPS_BAUD, timeout=READ_TIMEOUT_S)
    port.reset_input_buffer()  # type: ignore[attr-defined]
    return port


def _listen(
    device: str, opener: Callable[[str], SerialPort], monotonic_ns: Callable[[], int]
) -> tuple[int, int, int]:
    try:
        port = opener(device)
    except OSError as error:
        raise ValueError(f"cannot open port: {error}") from error
    try:
        fixes, sentences = read_fixes(port, monotonic_ns)
    finally:
        port.close()
    if len(fixes) < MIN_FIXES:
        raise ValueError("no NMEA data" if sentences == 0 else "no valid GPS fix")
    return combine_fixes(fixes)


def synchronise_gps(
    lister: Callable[[], list[str]] = candidate_ports,
    opener: Callable[[str], SerialPort] = open_port,
    monotonic_ns: Callable[[], int] = monotonic_ns,
) -> Synchronisation:
    """Read the first USB GPS receiver that gives MIN_FIXES consistent fixes.

    Raises:
        SynchronisationError: If no port gives a usable result.
    """
    devices = lister()
    if not devices:
        raise SynchronisationError("no GPS receiver")
    reports: list[ServerReport] = []
    for device in devices:
        name = GPS_SOURCE_PREFIX + device
        try:
            mono_ns, tai_ns, error_ns = _listen(device, opener, monotonic_ns)
        except ValueError as error:
            reports.append(ServerReport(name, False, None, None, None, str(error)))
            continue
        reports.append(ServerReport(name, True, 0, error_ns, 0, None))
        failed = tuple((report.server, report.reason or "") for report in reports[:-1])
        return Synchronisation(mono_ns, tai_ns, error_ns, (name,), failed, tuple(reports))
    raise SynchronisationError(
        "; ".join(f"{report.server}: {report.reason}" for report in reports), tuple(reports)
    )


def gps_port(synchronisation: Synchronisation) -> str | None:
    """Return the port of a GPS synchronisation (``COM3``), or None for NTP."""
    first = synchronisation.accepted[0] if synchronisation.accepted else ""
    return first[len(GPS_SOURCE_PREFIX) :] if first.startswith(GPS_SOURCE_PREFIX) else None


def with_gps_fallback(
    ntp: Callable[[], Synchronisation], gps: Callable[[], Synchronisation]
) -> Synchronisation:
    """Synchronise with NTP; if it fails, with the GPS receiver (D-057).

    Raises:
        SynchronisationError: If both fail; the reports of both are kept.
    """
    try:
        return ntp()
    except SynchronisationError as ntp_error:
        try:
            result = gps()
        except SynchronisationError as gps_error:
            raise SynchronisationError(
                f"{ntp_error}; {gps_error}", ntp_error.reports + gps_error.reports
            ) from gps_error
        return result._replace(reports=ntp_error.reports + result.reports)
