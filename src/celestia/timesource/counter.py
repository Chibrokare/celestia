"""Monotonic counter of the reference clock (CONTEXT.md §4.1, D-060).

Every interval measured by CELESTIA (NTP exchanges, interpolation between
synchronisations or RTC edges, GPS bursts) is read on one counter that the
user cannot set and that never jumps:

* Windows: ``time.perf_counter_ns`` (QueryPerformanceCounter);
* Linux: ``CLOCK_BOOTTIME``, which keeps counting while the PC is suspended.
  ``time.perf_counter_ns`` is ``CLOCK_MONOTONIC`` there and stops during a
  suspension: the time interpolated from the last synchronisation would lag
  by the length of the suspension, with an uncertainty that ignores it.

The system clock is never read (AGENTS.md §4).
"""

import sys
import time
from collections.abc import Callable


def boottime_ns() -> int:  # pragma: no cover - Linux only
    """Return ``CLOCK_BOOTTIME`` in nanoseconds (Linux: time since boot, suspension included)."""
    if sys.platform == "win32":
        raise RuntimeError("CLOCK_BOOTTIME does not exist on Windows")
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def select(platform: str, has_boottime: bool) -> Callable[[], int]:
    """Return the counter for ``platform`` (see module docstring)."""
    if platform.startswith("linux") and has_boottime:
        return boottime_ns
    return time.perf_counter_ns


monotonic_ns: Callable[[], int] = select(sys.platform, hasattr(time, "CLOCK_BOOTTIME"))
"""Counter of the reference clock, in nanoseconds from an arbitrary origin."""
