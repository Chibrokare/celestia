"""Tests of celestia.timesource.counter: one monotonic counter, suspend-proof on Linux."""

import sys
import time

from celestia.timesource import counter


def test_counter_selection() -> None:
    assert counter.select("win32", False) is time.perf_counter_ns
    assert counter.select("win32", True) is time.perf_counter_ns  # QPC on Windows
    assert counter.select("linux", False) is time.perf_counter_ns
    assert counter.select("linux", True) is counter._boottime_ns
    assert counter.select("darwin", True) is time.perf_counter_ns
    expected = sys.platform.startswith("linux") and hasattr(time, "CLOCK_BOOTTIME")
    assert (counter.monotonic_ns is counter._boottime_ns) == expected


def test_counter_is_monotonic() -> None:
    first = counter.monotonic_ns()
    second = counter.monotonic_ns()
    assert isinstance(first, int)
    assert second >= first
