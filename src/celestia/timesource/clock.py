"""Reference clock: synchronisations, RTC module and monotonic counter (CONTEXT.md §4).

With the RTC module (``timesource.rtc``, attached by :meth:`ReferenceClock.attach_rtc`)
the module gives the time as soon as it is calibrated: status SYNCHRONISED
while a synchronisation is fresh, then RTC_CALIBRATED or RTC_UNCALIBRATED
according to whether its drift has been measured. When a synchronisation
interpolated by the PC counter is tighter than the module (just after a
synchronisation, or while the module has not caught up with it), it is used
instead: both readings are valid within their bounds, the tighter one wins.

Without the module, or while it gives no time, the behaviour is that of
D-021 (CONTEXT.md §4.4):

* no synchronisation since start: time hidden, status SYNC_REQUIRED;
* last synchronisation younger than FRESH_SYNC_NS: status SYNCHRONISED;
* otherwise: status UNVERIFIED, time still shown with a growing uncertainty;
* no synchronisation yet in this run but one restored from the previous run
  of the same boot session (D-054, ``timesource.anchor``): status UNVERIFIED
  until the first synchronisation of the run;
* no synchronisation in this run nor in this boot session, but a last
  synchronisation kept from before the reboot (D-059): status FROZEN. The
  reading is that instant, frozen: no counter ran while the PC was off, so
  the elapsed time is unknown and no current time is derived from it.

Time is carried in TAI (continuous) and converted to UTC only for display.
Uncertainty: error bound of the last synchronisation + drift bound x elapsed
time. The drift bound is ASSUMED_MONO_DRIFT_PPM until the drift has been
measured between two synchronisations at least MIN_CALIBRATION_SPAN_NS
apart; the measured drift then corrects the interpolation and its own
uncertainty becomes the bound (D-041).

The system clock is never read: the monotonic counter is that of
``timesource.counter`` (CONTEXT.md §4.1).
"""

import threading
from collections.abc import Callable
from enum import Enum
from typing import Final, NamedTuple

from celestia.astro.timescales import UtcTime, is_leap_table_valid, tai_ns_to_utc
from celestia.timesource.constants import (
    ASSUMED_MONO_DRIFT_PPM,
    FRESH_SYNC_NS,
    MIN_CALIBRATION_SPAN_NS,
)
from celestia.timesource.counter import monotonic_ns
from celestia.timesource.ntp import Synchronisation
from celestia.timesource.rtc import RtcReading

_PPM: Final = 1_000_000


class ClockStatus(Enum):
    """Status shown with the time (CONTEXT.md §4.4)."""

    SYNCHRONISED = "synchronised"
    UNVERIFIED = "unverified"
    SYNC_REQUIRED = "sync_required"
    FROZEN = "frozen"
    RTC_CALIBRATED = "rtc_calibrated"
    RTC_UNCALIBRATED = "rtc_uncalibrated"


class ClockReading(NamedTuple):
    """One reading of the reference clock.

    ``utc``, ``tai_ns`` and ``uncertainty_ns`` are None when the status is
    SYNC_REQUIRED. When ``frozen`` is True (status FROZEN) they describe the
    last synchronisation instant, not the present: ``uncertainty_ns`` is the
    error bound of that instant and the time elapsed since is unknown.
    ``rtc`` is True when the time comes from the RTC module; ``drift_measured``
    then tells whether the drift of the module has been measured. ``doubtful``
    is True when that module stopped for an unknown time (D-078): the time is
    late by an unknown amount and ``uncertainty_ns`` is not a bound.
    """

    status: ClockStatus
    utc: UtcTime | None
    tai_ns: int | None
    uncertainty_ns: int | None
    drift_measured: bool
    leap_table_valid: bool
    restored: bool = False
    frozen: bool = False
    rtc: bool = False
    doubtful: bool = False


class FrozenInstant(NamedTuple):
    """Last synchronisation kept from before a reboot (D-059)."""

    tai_ns: int
    error_ns: int


class DriftEstimate(NamedTuple):
    """Drift of the monotonic counter relative to TAI.

    Attributes:
        drift: (TAI rate / counter rate) - 1, dimensionless.
        bound_ppm: Uncertainty of ``drift``, in ppm.
    """

    drift: float
    bound_ppm: float


class ReferenceClock:
    """Thread-safe reference clock fed by synchronisations."""

    def __init__(self, monotonic_ns: Callable[[], int] = monotonic_ns) -> None:
        """Create a clock with no synchronisation."""
        self._monotonic_ns = monotonic_ns
        self._first: Synchronisation | None = None
        self._last: Synchronisation | None = None
        self._restored: Synchronisation | None = None
        self._frozen: FrozenInstant | None = None
        self._rtc: Callable[[int], RtcReading | None] | None = None
        self._lock = threading.Lock()

    def attach_rtc(self, reading: Callable[[int], RtcReading | None]) -> None:
        """Use the RTC module: ``reading(mono_ns)`` gives its time, or None (D-010)."""
        self._rtc = reading

    def apply(self, synchronisation: Synchronisation) -> None:
        """Record a new synchronisation."""
        with self._lock:
            if self._first is None:
                self._first = synchronisation
            self._last = synchronisation

    def restore(self, synchronisation: Synchronisation) -> None:
        """Resume from a synchronisation of a previous run (D-054), until a real one."""
        with self._lock:
            self._restored = synchronisation

    def freeze(self, instant: FrozenInstant) -> None:
        """Show the last synchronisation kept from before a reboot, frozen (D-059).

        Used only while nothing better exists: a restored or real
        synchronisation takes precedence as soon as it is recorded.
        """
        with self._lock:
            self._frozen = instant

    def last_synchronisation_mono_ns(self) -> int | None:
        """Return the monotonic counter of the last synchronisation, or None."""
        with self._lock:
            last = self._last or self._restored
        return None if last is None else last.mono_ns

    def drift(self) -> DriftEstimate | None:
        """Return the measured drift, or None while it cannot be measured reliably."""
        with self._lock:
            first, last = self._first, self._last
        if first is None or last is None:
            return None
        span = last.mono_ns - first.mono_ns
        if span < MIN_CALIBRATION_SPAN_NS:
            return None
        bound_ppm = (first.error_ns + last.error_ns) / span * _PPM
        if bound_ppm >= ASSUMED_MONO_DRIFT_PPM:
            return None
        return DriftEstimate((last.tai_ns - first.tai_ns) / span - 1.0, bound_ppm)

    def read(self, mono_ns: int | None = None) -> ClockReading:
        """Return the clock reading at ``mono_ns`` (default: now)."""
        mono_now = self._monotonic_ns() if mono_ns is None else mono_ns
        with self._lock:
            restored = self._last is None and self._restored is not None
            last = self._last or self._restored
            frozen = self._frozen
        module = None if self._rtc is None else self._rtc(mono_now)
        if module is not None and module.doubtful:
            # D-078: a module whose oscillator stopped is late by an unknown time. Any
            # synchronisation wins; so does the frozen instant when it is later.
            if last is None and (frozen is None or module.tai_ns >= frozen.tai_ns):
                return self._from_doubtful_module(module)
            module = None
        if module is not None:
            fresh = last is not None and not restored and mono_now - last.mono_ns <= FRESH_SYNC_NS
            counter = None if last is None else self._from_counter(last, mono_now, restored)
            if (
                counter is not None
                and counter.uncertainty_ns is not None
                and (counter.uncertainty_ns < module.error_ns)
            ):
                return counter
            status = (
                ClockStatus.SYNCHRONISED
                if fresh
                else ClockStatus.RTC_CALIBRATED
                if module.calibrated
                else ClockStatus.RTC_UNCALIBRATED
            )
            utc = tai_ns_to_utc(module.tai_ns)
            return ClockReading(
                status,
                utc,
                module.tai_ns,
                module.error_ns,
                module.calibrated,
                is_leap_table_valid(utc.days),
                rtc=True,
            )
        if last is None:
            if frozen is None:
                return ClockReading(ClockStatus.SYNC_REQUIRED, None, None, None, False, True)
            utc = tai_ns_to_utc(frozen.tai_ns)
            return ClockReading(
                ClockStatus.FROZEN,
                utc,
                frozen.tai_ns,
                frozen.error_ns,
                False,
                is_leap_table_valid(utc.days),
                False,
                True,
            )
        return self._from_counter(last, mono_now, restored)

    @staticmethod
    def _from_doubtful_module(module: RtcReading) -> ClockReading:
        """Return the reading of a module that stopped for an unknown time (D-078)."""
        utc = tai_ns_to_utc(module.tai_ns)
        return ClockReading(
            ClockStatus.UNVERIFIED,
            utc,
            module.tai_ns,
            module.error_ns,
            False,
            is_leap_table_valid(utc.days),
            rtc=True,
            doubtful=True,
        )

    def _from_counter(self, last: Synchronisation, mono_now: int, restored: bool) -> ClockReading:
        """Return the reading interpolated from ``last`` by the monotonic counter."""
        elapsed = mono_now - last.mono_ns
        estimate = self.drift()
        if estimate is None:
            tai_ns = last.tai_ns + elapsed
            bound_ppm: float = ASSUMED_MONO_DRIFT_PPM
        else:
            tai_ns = last.tai_ns + elapsed + round(elapsed * estimate.drift)
            bound_ppm = estimate.bound_ppm
        uncertainty = last.error_ns + round(abs(elapsed) * bound_ppm / _PPM)
        fresh = elapsed <= FRESH_SYNC_NS and not restored
        status = ClockStatus.SYNCHRONISED if fresh else ClockStatus.UNVERIFIED
        utc = tai_ns_to_utc(tai_ns)
        return ClockReading(
            status,
            utc,
            tai_ns,
            uncertainty,
            estimate is not None,
            is_leap_table_valid(utc.days),
            restored,
        )
