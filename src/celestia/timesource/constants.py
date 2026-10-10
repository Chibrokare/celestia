"""Constants of the time source (CONTEXT.md §4)."""

from typing import Final

from celestia.astro.constants import NS_PER_S

ASSUMED_MONO_DRIFT_PPM: Final = 100
"""Bound assumed for the drift of the PC monotonic counter before it is measured (D-041).

Conservative assumption (the usual tolerance of PC quartz oscillators is a
few tens of ppm); replaced by the drift measured between two
synchronisations as soon as one is available (CONTEXT.md §4.3).
"""

RESYNC_INTERVAL_NS: Final = 15 * 60 * NS_PER_S
"""Interval between two synchronisations while the network is available (D-041)."""

RETRY_INTERVAL_NS: Final = 2 * 60 * NS_PER_S
"""Interval between attempts while no synchronisation has succeeded in this run (offline start)."""

FRESH_SYNC_NS: Final = 2 * RESYNC_INTERVAL_NS
"""A synchronisation older than this no longer gives the SYNCHRONISED status (D-041)."""

MIN_CALIBRATION_SPAN_NS: Final = 15 * 60 * NS_PER_S
"""Shortest span between two synchronisations used to measure the drift."""
