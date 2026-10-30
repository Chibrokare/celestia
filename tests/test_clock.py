"""Tests of celestia.timesource.clock (statuses of D-021, uncertainty, drift)."""

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import tai_ns_to_utc, utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ClockStatus, ReferenceClock
from celestia.timesource.constants import (
    ASSUMED_MONO_DRIFT_PPM,
    FRESH_SYNC_NS,
    MIN_CALIBRATION_SPAN_NS,
)
from celestia.timesource.ntp import Synchronisation

TAI_2026 = utc_to_tai_ns(utc_from_calendar(2026, 10, 9, 12, 0, 0))
MONO0 = 10**12
ERROR = 5_000_000


def _sync(mono: int, tai: int, error: int = ERROR) -> Synchronisation:
    return Synchronisation(mono, tai, error, ("a",), ())


def test_no_sync_hides_time() -> None:
    reading = ReferenceClock(lambda: MONO0).read()
    assert reading.status is ClockStatus.SYNC_REQUIRED
    assert reading.utc is None
    assert reading.uncertainty_ns is None


def test_interpolation_and_uncertainty_growth() -> None:
    clock = ReferenceClock(lambda: MONO0)
    clock.apply(_sync(MONO0, TAI_2026))
    at_sync = clock.read()
    assert at_sync.status is ClockStatus.SYNCHRONISED
    assert at_sync.tai_ns == TAI_2026
    assert at_sync.uncertainty_ns == ERROR
    assert at_sync.utc == tai_ns_to_utc(TAI_2026)
    one_hour = 3_600 * NS_PER_S
    later = clock.read(MONO0 + one_hour)
    assert later.tai_ns == TAI_2026 + one_hour
    assert later.uncertainty_ns == ERROR + one_hour * ASSUMED_MONO_DRIFT_PPM // 10**6
    assert later.status is ClockStatus.UNVERIFIED  # older than FRESH_SYNC_NS
    assert clock.read(MONO0 + FRESH_SYNC_NS).status is ClockStatus.SYNCHRONISED
    assert not later.drift_measured
    assert later.leap_table_valid


def test_measured_drift_corrects_interpolation() -> None:
    drift = 40e-6  # counter runs 40 ppm slow relative to TAI
    span = 2 * MIN_CALIBRATION_SPAN_NS
    clock = ReferenceClock(lambda: MONO0)
    clock.apply(_sync(MONO0, TAI_2026, 1_000_000))
    assert clock.drift() is None
    clock.apply(_sync(MONO0 + span, TAI_2026 + round(span * (1 + drift)), 1_000_000))
    estimate = clock.drift()
    assert estimate is not None
    assert estimate.drift == pytest.approx(drift, abs=1e-12)
    assert estimate.bound_ppm == pytest.approx(2_000_000 / span * 1e6)
    elapsed = 3_600 * NS_PER_S
    reading = clock.read(MONO0 + span + elapsed)
    assert reading.drift_measured
    true_tai = TAI_2026 + round((span + elapsed) * (1 + drift))
    assert abs(reading.tai_ns - true_tai) <= 2  # type: ignore[operator]
    assert reading.uncertainty_ns < ERROR + elapsed * ASSUMED_MONO_DRIFT_PPM // 10**6  # type: ignore[operator]


def test_drift_ignored_when_span_too_short_or_too_uncertain() -> None:
    clock = ReferenceClock(lambda: MONO0)
    clock.apply(_sync(MONO0, TAI_2026))
    clock.apply(_sync(MONO0 + MIN_CALIBRATION_SPAN_NS - 1, TAI_2026 + MIN_CALIBRATION_SPAN_NS))
    assert clock.drift() is None
    noisy = ReferenceClock(lambda: MONO0)
    noisy.apply(_sync(MONO0, TAI_2026, 10 * NS_PER_S))
    noisy.apply(_sync(MONO0 + MIN_CALIBRATION_SPAN_NS, TAI_2026 + MIN_CALIBRATION_SPAN_NS))
    assert noisy.drift() is None


def test_never_reads_system_clock() -> None:
    reads: list[int] = []

    def counter() -> int:
        reads.append(1)
        return MONO0

    clock = ReferenceClock(counter)
    clock.apply(_sync(MONO0, TAI_2026))
    clock.read()
    assert reads == [1]


def test_drift_without_sync() -> None:
    assert ReferenceClock(lambda: MONO0).drift() is None


# --- Frozen display after a reboot (D-059) ------------------------------------------------------


def test_frozen_instant_does_not_advance() -> None:
    from celestia.timesource.clock import FrozenInstant  # noqa: PLC0415

    counter = {"mono": MONO0}
    clock = ReferenceClock(lambda: counter["mono"])
    clock.freeze(FrozenInstant(TAI_2026, ERROR))
    reading = clock.read()
    assert reading.status is ClockStatus.FROZEN
    assert reading.frozen
    assert not reading.restored
    assert (reading.tai_ns, reading.uncertainty_ns) == (TAI_2026, ERROR)
    assert clock.last_synchronisation_mono_ns() is None
    counter["mono"] += 3600 * NS_PER_S
    assert clock.read().tai_ns == TAI_2026  # frozen: the elapsed time is unknown
    # A restored or real synchronisation takes precedence.
    clock.restore(_sync(counter["mono"], TAI_2026 + 3600 * NS_PER_S))
    assert clock.read().status is ClockStatus.UNVERIFIED
    clock.apply(_sync(counter["mono"], TAI_2026 + 3600 * NS_PER_S))
    assert clock.read().status is ClockStatus.SYNCHRONISED
    assert not clock.read().frozen
