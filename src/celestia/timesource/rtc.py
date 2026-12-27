"""External RTC module: master time source offline (D-010, D-011, D-016, D-017, D-023).

Chain (CONTEXT.md §4.2):

1. The DS3231 emits a 1 Hz square wave; its falling edge marks the seconds.
2. The microcontroller timestamps each edge with its own counter (µs) and
   sends an ``E`` sentence (``timesource.rtc_protocol``).
3. After each edge the host pings the module: the two counters of the
   microcontroller (reception, emission) and the two of the host (before the
   request, at the answer) give a point of correspondence between the two
   counters, exact to half the round trip (as in NTP). The edge is carried
   to the host counter through the point obtained just after it, a few
   milliseconds later: a fix never rests on an older correspondence, which a
   suspended PC or a restarted module would have made false (R-03).
4. The time is ``RTC + offset(t)``; the offset and its drift come from
   ``timesource.rtc_calibration``, disciplined at each synchronisation by
   NTP, or by the USB GPS receiver when NTP is unreachable (Q-016).

Writes (D-017, D-023): the RTC time, the aging register and the EEPROM
record are written only here, only after an NTP synchronisation, and only
when the module reports its jumper; the firmware refuses them otherwise,
whatever the host asks. A GPS synchronisation never writes to the module: it
only updates the calibration kept on the PC.

Detection is passive: a port is opened and listened to, never written,
until a well-framed sentence of this protocol has been received (a GPS
receiver must never be written to, AGENTS.md §4).

The RTC gives no time when: no module answers; it was never calibrated; or
its time was rewritten since the calibration (generation counter). The clock
then behaves as without module. The system clock is never read.

Oscillator stopped (OSF flag, backup battery): the RTC is late by an unknown
time. Its reading is then marked ``doubtful`` (D-078): the clock shows it
only when it has nothing else, as UNVERIFIED with an unknown error. A reading
earlier than the last calibration is not given at all: the chip lost its
registers with the power.
"""

import contextlib
import threading
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple, Protocol, TypeVar

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import tai_ns_to_utc
from celestia.calendar.gregorian import days_from_civil
from celestia.timesource.constants import ASSUMED_MONO_DRIFT_PPM
from celestia.timesource.counter import monotonic_ns
from celestia.timesource.gps import gps_port
from celestia.timesource.ntp import Synchronisation
from celestia.timesource.rtc_calibration import (
    Calibration,
    CalibrationError,
    Measurement,
    after_aging_change,
    aging_correction,
    deserialise,
    discipline,
    from_record,
    measured_drift,
    newest,
    predict,
    serialise,
    start,
    to_record,
)
from celestia.timesource.rtc_protocol import (
    FLAG_EEPROM,
    FLAG_JUMPER,
    FLAG_OSF,
    FLAG_RTC_ERROR,
    PROTOCOL_MAJOR,
    STATUS_OK,
    Ack,
    Edge,
    Hello,
    Pong,
    hello_request,
    parse,
    ping_request,
    read_aging_request,
    read_record_request,
    set_time_request,
    write_aging_request,
    write_record_request,
)

_T = TypeVar("_T")
_NS_PER_US: Final = 1_000
_NS_PER_MS: Final = 1_000_000
_PPM: Final = 1_000_000
_DAYS_2000: Final = days_from_civil(2000, 1, 1)
_SECONDS_PER_DAY: Final = 86_400

RTC_BAUD: Final = 115_200
"""Ignored by USB-CDC; required by the serial API."""
READ_TIMEOUT_S: Final = 0.05
MODULE_VID: Final = 0x2E8A
"""USB vendor identifier of the Raspberry Pi Pico SDK (the module's microcontroller)."""
DETECT_NS: Final = 2_500 * _NS_PER_MS
"""Passive listening time per port: the module sends at least one sentence per second."""
REPLY_TIMEOUT_NS: Final = 1_500 * _NS_PER_MS
SET_REPLY_TIMEOUT_NS: Final = 3 * NS_PER_S
"""The module answers a time setting only once the chosen second has begun."""
RETRY_NS: Final = 5 * NS_PER_S
"""Pause between two searches for the module."""
COUNTER_DRIFT_PPM: Final = 2 * ASSUMED_MONO_DRIFT_PPM
"""Bound of the relative drift between the host counter and the module counter."""
FIXES_KEPT: Final = 64
FIX_MAX_AGE_NS: Final = 2_500 * _NS_PER_MS
"""Without an edge for this long the module no longer gives the time (unplugged)."""
SYNC_MATCH_NS: Final = 5 * NS_PER_S
"""A synchronisation is compared with an edge at most this far from it.

Kept short: the two are joined by the host counter, which must not have
stopped in between (PC suspended).
"""
SET_THRESHOLD_NS: Final = NS_PER_S // 2
"""The RTC is rewritten (jumper present) when it is this far from UTC, or stopped."""
SET_LEAD_NS: Final = 400 * _NS_PER_MS
"""Shortest notice given to the module before the second it must start."""
SETTLE_EDGES: Final = 2
"""Edges awaited after a time setting before the RTC is measured again."""
SET_GUARD_US: Final = 500_000
"""Edges earlier than this after a time setting belong to the previous time: ignored.

The first edge of the new time comes one second after the write (data sheet).
"""


class RtcPort(Protocol):
    """Subset of ``serial.Serial`` used here."""

    @property
    def in_waiting(self) -> int:
        """Bytes already received."""
        ...

    def read(self, size: int = 1) -> bytes:
        """Read up to ``size`` bytes, waiting at most the port timeout."""
        ...

    def write(self, data: bytes) -> int | None:
        """Send ``data``."""
        ...

    def close(self) -> None:
        """Release the port."""
        ...


class CounterLink(NamedTuple):
    """The module counter read ``mcu_us`` when the host counter read ``mono_ns``, ± ``error_ns``."""

    mono_ns: int
    mcu_us: int
    error_ns: int


class RtcFix(NamedTuple):
    """One RTC second boundary on the host counter."""

    mono_ns: int
    rtc_ns: int
    error_ns: int
    temperature_centi_c: int
    flags: int


class RtcReading(NamedTuple):
    """Time given by the module at one instant."""

    tai_ns: int
    error_ns: int
    calibrated: bool
    doubtful: bool = False
    """The oscillator stopped for an unknown time: ``error_ns`` is then no bound (D-078)."""


class RtcStatus(NamedTuple):
    """State of the module, for display.

    ``event`` is the last notable event (key of a display message), or "".
    """

    device: str | None
    module_id: str
    firmware: str
    flags: int
    temperature_centi_c: int | None
    usable: bool
    calibrated: bool
    drift_ppm: float | None
    drift_bound_ppm: float | None
    aging: int | None
    event: str


EVENT_SET: Final = "set"
EVENT_RESTARTED: Final = "restarted"
EVENT_AGING: Final = "aging"
EVENT_STOPPED: Final = "stopped"
EVENT_REFUSED: Final = "refused"
EVENT_INCOMPATIBLE: Final = "incompatible"
_JUMPER_EVENTS: Final = (EVENT_SET, EVENT_AGING, EVENT_REFUSED)
"""Events that only concern a session with the jumper fitted."""


def link_from_ping(t1_ns: int, t4_ns: int, pong: Pong) -> CounterLink:
    """Return the correspondence of the two counters given by one ping.

    The module held the request for ``tx - rx``; the rest of the round trip
    is transit, of unknown split: the midpoints coincide to half of it.
    """
    held_ns = (pong.tx_us - pong.rx_us) * _NS_PER_US
    transit_ns = max(0, (t4_ns - t1_ns) - held_ns)
    return CounterLink(
        (t1_ns + t4_ns) // 2, (pong.rx_us + pong.tx_us) // 2, transit_ns // 2 + _NS_PER_US
    )


def to_host(link: CounterLink, mcu_us: int) -> tuple[int, int]:
    """Return (host counter, error bound) of an instant read on the module counter."""
    delta_ns = (mcu_us - link.mcu_us) * _NS_PER_US
    return link.mono_ns + delta_ns, link.error_ns + abs(delta_ns) * COUNTER_DRIFT_PPM // _PPM


def to_module(link: CounterLink, mono_ns: int) -> int:
    """Return the module counter (µs) at an instant of the host counter."""
    return link.mcu_us + (mono_ns - link.mono_ns) // _NS_PER_US


def rtc_seconds_of_tai(tai_ns: int) -> tuple[int, int]:
    """Return (RTC seconds since 2000, ns into that second) of the UTC time at ``tai_ns``.

    The RTC cannot hold 23:59:60: during a leap second it is given 23:59:59
    again (CONTEXT.md §4.5), the offset absorbs the difference.
    """
    utc = tai_ns_to_utc(tai_ns)
    second, fraction = divmod(utc.tod_ns, NS_PER_S)
    second = min(second, _SECONDS_PER_DAY - 1)
    return (utc.days - _DAYS_2000) * _SECONDS_PER_DAY + second, fraction


def candidate_ports() -> list[str]:  # pragma: no cover - lists the host's serial ports
    """Return the serial ports whose USB vendor is that of the module's microcontroller."""
    from serial.tools import list_ports  # type: ignore[import-untyped]  # noqa: PLC0415

    return sorted(port.device for port in list_ports.comports() if port.vid == MODULE_VID)


def open_port(device: str) -> RtcPort:  # pragma: no cover - opens real hardware
    """Open ``device`` and drop stale input."""
    import serial  # type: ignore[import-untyped]  # noqa: PLC0415

    port: RtcPort = serial.Serial(device, RTC_BAUD, timeout=READ_TIMEOUT_S, write_timeout=1.0)
    port.reset_input_buffer()  # type: ignore[attr-defined]
    return port


class RtcSource:
    """Thread-safe access to the RTC module; :meth:`start` runs it in the background."""

    def __init__(
        self,
        path: Path,
        lister: Callable[[], list[str]] = candidate_ports,
        opener: Callable[[str], RtcPort] = open_port,
        monotonic_ns: Callable[[], int] = monotonic_ns,
    ) -> None:
        """Keep the calibration file path and the collaborators (injectable for tests)."""
        self.path = path
        self._lister = lister
        self._opener = opener
        self._monotonic_ns = monotonic_ns
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._port: RtcPort | None = None
        self._device: str | None = None
        self._hello: Hello | None = None
        self._pending = b""
        self._link: CounterLink | None = None
        self._fixes: deque[RtcFix] = deque(maxlen=FIXES_KEPT)
        self._calibration: Calibration | None = None
        self._aging: int | None = None
        self._generation = 0
        self._flags = 0
        self._event = ""
        self._token = 0
        self._ping: tuple[int, int, Edge] | None = None
        self._acks: dict[int, Ack] = {}
        self._syncs: deque[Synchronisation] = deque()
        self._next_search_ns: int | None = None
        self._edges_valid_from_us = 0

    # Public, any thread ---------------------------------------------------------------------

    @property
    def device(self) -> str | None:
        """Return the serial port of the module, or None while it is not connected."""
        with self._lock:
            return self._device

    def on_sync(self, synchronisation: Synchronisation) -> None:
        """Queue a synchronisation; the background thread calibrates the RTC against it."""
        with self._lock:
            self._syncs.append(synchronisation)

    def reading(self, mono_ns: int) -> RtcReading | None:
        """Return the time given by the module at ``mono_ns``, or None (see module docstring)."""
        with self._lock:
            fix = self._fixes[-1] if self._fixes else None
            calibration = self._calibration
        if fix is None or calibration is None or not 0 <= mono_ns - fix.mono_ns <= FIX_MAX_AGE_NS:
            return None
        if fix.flags & FLAG_RTC_ERROR:
            return None
        elapsed = mono_ns - fix.mono_ns
        rtc_ns = fix.rtc_ns + elapsed
        predicted = predict(calibration, rtc_ns, fix.temperature_centi_c)
        error = predicted.error_ns + fix.error_ns + elapsed * ASSUMED_MONO_DRIFT_PPM // _PPM
        tai_ns = rtc_ns + predicted.offset_ns
        if fix.flags & FLAG_OSF:
            if tai_ns < calibration.stamp_tai_ns:
                return None  # before its own calibration: the registers were lost
            return RtcReading(tai_ns, error, False, True)
        return RtcReading(tai_ns, error, predicted.calibrated)

    def status(self) -> RtcStatus:
        """Return the state of the module for display."""
        with self._lock:
            fix = self._fixes[-1] if self._fixes else None
            calibration, hello, device = self._calibration, self._hello, self._device
            aging, event, flags = self._aging, self._event, self._flags
        estimate = None if calibration is None else measured_drift(calibration.history)
        usable = (
            fix is not None
            and calibration is not None
            and not fix.flags & (FLAG_OSF | FLAG_RTC_ERROR)
        )
        calibrated = bool(
            usable
            and fix is not None
            and calibration is not None
            and predict(calibration, fix.rtc_ns, fix.temperature_centi_c).calibrated
        )
        return RtcStatus(
            device,
            "" if hello is None else hello.unique_id,
            "" if hello is None else hello.firmware,
            flags,
            None if fix is None else fix.temperature_centi_c,
            usable,
            calibrated,
            None if estimate is None else estimate[0].rate * _PPM,
            None if estimate is None else estimate[0].bound_ppm,
            aging,
            event,
        )

    def start(self) -> None:
        """Start the background thread."""
        threading.Thread(target=self._loop, name="celestia-rtc", daemon=True).start()

    def stop(self) -> None:
        """Ask the background thread to stop."""
        self._stop.set()

    def _loop(self) -> None:  # pragma: no cover - thread wrapper around step()
        while not self._stop.is_set():
            if not self.step():
                self._stop.wait(READ_TIMEOUT_S)
        self._disconnect()

    # Background thread ----------------------------------------------------------------------

    def step(self) -> bool:
        """Do one unit of work; return False when there is nothing to wait for on a port."""
        if self._port is None:
            now = self._monotonic_ns()
            if self._next_search_ns is not None and now < self._next_search_ns:
                return False
            if not self._connect():
                self._next_search_ns = self._monotonic_ns() + RETRY_NS
                return False
            return True
        try:
            self._read()
            while True:
                with self._lock:
                    if not self._syncs:
                        break
                    synchronisation = self._syncs.popleft()
                self._calibrate(synchronisation)
        except OSError:
            self._disconnect()
        return True

    def _disconnect(self) -> None:
        port = self._port
        self._port = None
        self._pending = b""
        self._ping = None
        self._acks.clear()
        self._link = None
        self._edges_valid_from_us = 0
        with self._lock:
            self._device = None
            self._hello = None
            self._fixes.clear()
            self._calibration = None
        if port is not None:
            with contextlib.suppress(OSError):
                port.close()

    def _connect(self) -> bool:
        for device in self._lister():
            try:
                port = self._opener(device)
            except OSError:
                continue
            self._port = port
            with contextlib.suppress(OSError):
                if self._identify(device):
                    return True
            self._disconnect()
        return False

    def _identify(self, device: str) -> bool:
        """Listen without writing; once the module is recognised, read its identity and records."""
        deadline = self._monotonic_ns() + DETECT_NS
        recognised = False
        while not recognised and self._monotonic_ns() < deadline:
            recognised = any(sentence is not None for sentence in self._sentences())
        if not recognised:
            return False
        self._send(hello_request())
        hello = self._await(lambda: self._hello, REPLY_TIMEOUT_NS)
        if hello is None:
            return False
        with self._lock:
            self._device = device
            self._flags = hello.flags
        if hello.major != PROTOCOL_MAJOR:
            self._note(EVENT_INCOMPATIBLE)
            return True
        aging = self._command(read_aging_request)
        self._aging = int(aging.data) if aging is not None and aging.status == STATUS_OK else None
        self._load_calibration(hello)
        return True

    def _load_calibration(self, hello: Hello) -> None:
        stored: Calibration | None = None
        try:
            stored = deserialise(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, CalibrationError):
            stored = None
        if stored is not None and stored.module_id != hello.unique_id:
            stored = None
        record: Calibration | None = None
        if hello.flags & FLAG_EEPROM:
            answer = self._command(read_record_request)
            if answer is not None and answer.status == STATUS_OK:
                try:
                    record = from_record(bytes.fromhex(answer.data))._replace(
                        module_id=hello.unique_id
                    )
                except (ValueError, CalibrationError):
                    record = None
        chosen = newest(stored, record)
        if chosen is not None and chosen.generation != self._generation:
            chosen = None
        with self._lock:
            self._calibration = chosen

    def _note(self, event: str) -> None:
        with self._lock:
            self._event = event

    def _send(self, data: bytes) -> None:
        assert self._port is not None
        self._port.write(data)

    def _sentences(self) -> list[Hello | Edge | Pong | Ack | None]:
        """Read what the port holds; return the sentences of its complete lines."""
        assert self._port is not None
        chunk = self._port.read(max(1, self._port.in_waiting))
        if not chunk:
            return []
        *lines, self._pending = (self._pending + chunk).split(b"\n")
        return [parse(raw.decode("ascii", "replace")) for raw in lines]

    def _read(self) -> None:
        for sentence in self._sentences():
            now = self._monotonic_ns()
            if isinstance(sentence, Edge):
                self._on_edge(sentence)
            elif isinstance(sentence, Pong):
                if self._ping is not None and self._ping[0] == sentence.token:
                    self._on_pong(link_from_ping(self._ping[1], now, sentence), self._ping[2])
                    self._ping = None
            elif isinstance(sentence, Hello):
                with self._lock:
                    self._hello = sentence
                self._generation = sentence.generation
            elif isinstance(sentence, Ack):
                self._acks[sentence.token] = sentence

    def _on_edge(self, edge: Edge) -> None:
        if edge.edge_us < self._edges_valid_from_us:
            return
        with self._lock:
            self._flags = edge.flags
        if edge.flags & FLAG_OSF:
            self._note(EVENT_STOPPED)
        elif self._event in _JUMPER_EVENTS and not edge.flags & FLAG_JUMPER:
            self._note("")  # the jumper is off again: nothing left to report
        self._token += 1
        self._ping = (self._token, self._monotonic_ns(), edge)
        self._send(ping_request(self._token))

    def _on_pong(self, link: CounterLink, edge: Edge) -> None:
        """Keep the correspondence of the counters; date the edge that asked for it."""
        self._link = link
        mono_ns, error_ns = to_host(link, edge.edge_us)
        fix = RtcFix(mono_ns, edge.rtc_s * NS_PER_S, error_ns, edge.temperature_centi_c, edge.flags)
        with self._lock:
            self._fixes.append(fix)

    def _await(self, ready: Callable[[], _T | None], timeout_ns: int) -> _T | None:
        deadline = self._monotonic_ns() + timeout_ns
        while True:
            value = ready()
            if value is not None or self._monotonic_ns() >= deadline:
                return value
            self._read()

    def _command(
        self, build: Callable[[int], bytes], timeout_ns: int = REPLY_TIMEOUT_NS
    ) -> Ack | None:
        self._token += 1
        token = self._token
        self._send(build(token))
        return self._await(lambda: self._acks.pop(token, None), timeout_ns)

    # Calibration ----------------------------------------------------------------------------

    def _measure(self, synchronisation: Synchronisation) -> Measurement | None:
        """Return the offset TAI - RTC seen by ``synchronisation``, or None without a close edge."""
        with self._lock:
            fixes = list(self._fixes)
        if not fixes:
            return None
        fix = min(fixes, key=lambda item: abs(item.mono_ns - synchronisation.mono_ns))
        gap = synchronisation.mono_ns - fix.mono_ns
        if abs(gap) > SYNC_MATCH_NS or fix.flags & FLAG_RTC_ERROR:
            return None
        rtc_ns = fix.rtc_ns + gap
        error = synchronisation.error_ns + fix.error_ns + abs(gap) * ASSUMED_MONO_DRIFT_PPM // _PPM
        return Measurement(rtc_ns, synchronisation.tai_ns - rtc_ns, error, fix.temperature_centi_c)

    def _calibrate(self, synchronisation: Synchronisation) -> None:
        hello = self._hello
        if hello is None or hello.major != PROTOCOL_MAJOR:
            return
        measurement = self._measure(synchronisation)
        if measurement is None:
            return
        from_ntp = gps_port(synchronisation) is None
        writable = from_ntp and bool(self._flags & FLAG_JUMPER)
        target_s, fraction_ns = rtc_seconds_of_tai(measurement.rtc_ns + measurement.offset_ns)
        misalignment = measurement.rtc_ns - (target_s * NS_PER_S + fraction_ns)
        stopped = bool(self._flags & FLAG_OSF)
        if writable and (stopped or abs(misalignment) > SET_THRESHOLD_NS):
            written, after = self._set_time(synchronisation)
            if written and after is None:
                return  # set, but not seen again yet: calibrated at the next synchronisation
            if after is not None:
                measurement = after
        with self._lock:
            calibration = self._calibration
        stamp = synchronisation.tai_ns
        if calibration is None:
            calibration = start(
                hello.unique_id, self._generation, self._aging or 0, measurement, stamp
            )
        else:
            calibration, restarted = discipline(calibration, measurement, stamp)
            if restarted:
                self._note(EVENT_RESTARTED)
            elif self._event == EVENT_RESTARTED:
                self._note("")  # the calibration agrees again
        if writable:
            calibration = self._correct_aging(calibration, stamp)
        with self._lock:
            self._calibration = calibration
        self._save(calibration, writable and bool(self._flags & FLAG_EEPROM))

    def _set_time(self, synchronisation: Synchronisation) -> tuple[bool, Measurement | None]:
        """Write UTC into the RTC (NTP validated, jumper present).

        Return (whether the RTC was written, its measurement afterwards). Once
        written, every earlier calibration and edge is void.
        """
        link = self._link
        assert link is not None  # a measurement exists, so an edge was dated through a link
        start_ns = self._monotonic_ns() + SET_LEAD_NS
        tai_ns = synchronisation.tai_ns + (start_ns - synchronisation.mono_ns)
        second, fraction_ns = rtc_seconds_of_tai(tai_ns)
        boundary_ns = start_ns + (NS_PER_S - fraction_ns)
        at_us = to_module(link, boundary_ns)
        answer = self._command(
            lambda token: set_time_request(token, second + 1, at_us), SET_REPLY_TIMEOUT_NS
        )
        if answer is not None and answer.status != STATUS_OK:
            self._note(EVENT_REFUSED)
            return False, None
        if answer is None:
            # No answer: the write may still have happened. The generation tells.
            before = self._generation
            if self._module_generation() == before:
                self._note(EVENT_REFUSED)
                return False, None
        else:
            self._generation = int(answer.data)
        self._edges_valid_from_us = at_us + SET_GUARD_US
        with self._lock:
            self._fixes.clear()
            self._calibration = None
        self._note(EVENT_SET)
        self._await(
            lambda: True if len(self._fixes) >= SETTLE_EDGES else None, SETTLE_EDGES * 2 * NS_PER_S
        )
        return True, self._measure(synchronisation)

    def _module_generation(self) -> int | None:
        """Ask the module for its identity again; return its generation, or None if silent."""
        with self._lock:
            previous, self._hello = self._hello, None
        self._send(hello_request())
        hello = self._await(lambda: self._hello, REPLY_TIMEOUT_NS)
        if hello is None:
            with self._lock:
                self._hello = previous
            return None
        return hello.generation

    def _correct_aging(self, calibration: Calibration, stamp_tai_ns: int) -> Calibration:
        aging = aging_correction(calibration)
        if aging is None:
            return calibration
        answer = self._command(lambda token: write_aging_request(token, aging))
        if answer is None or answer.status != STATUS_OK:
            self._note(EVENT_REFUSED)
            return calibration
        self._aging = aging
        self._note(EVENT_AGING)
        return after_aging_change(calibration, aging, stamp_tai_ns)

    def _save(self, calibration: Calibration, eeprom: bool) -> None:
        with contextlib.suppress(OSError):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(serialise(calibration), encoding="utf-8")
            temporary.replace(self.path)
        if eeprom:
            record = to_record(calibration)
            answer = self._command(lambda token: write_record_request(token, record))
            if answer is None or answer.status != STATUS_OK:
                self._note(EVENT_REFUSED)
