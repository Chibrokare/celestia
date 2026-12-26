"""Digits of the time finer than its uncertainty are shown dimmed (D-062)."""

from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from celestia.app.display import build_snapshot, certain_characters, render_text
from celestia.app.gui_view import MASKED, MUTED, UNCERTAIN, build_main_view, split_time
from celestia.astro.constants import NS_PER_S
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import utc_from_calendar, utc_to_tai_ns
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings
from tests.test_gui import _make, context  # noqa: F401 - fixture

UTC_NOW = utc_from_calendar(2026, 10, 9, 21, 5, 17, 293_000_000)
TAI_NOW = utc_to_tai_ns(UTC_NOW)
SETTINGS = Settings(-16.83333, 49.91666, 180)
MS = 1_000_000


def _reading(uncertainty_ns: int, status: ClockStatus = ClockStatus.SYNCHRONISED) -> ClockReading:
    return ClockReading(status, UTC_NOW, TAI_NOW, uncertainty_ns, False, True)


@pytest.mark.parametrize(
    ("uncertainty_ns", "certain"),
    [
        (0, 12),
        (999_999, 12),  # below the millisecond: every digit certain
        (MS, 11),  # 1 ms: the milliseconds digit is not
        (9_999_999, 11),
        (10 * MS, 10),
        (99 * MS, 10),
        (100 * MS, 9),  # tenths of a second uncertain: "HH:MM:SS." certain
        (171 * MS, 9),
        (NS_PER_S - 1, 9),
        (NS_PER_S, 7),  # the seconds digit itself
        (10 * NS_PER_S, 6),
        (60 * NS_PER_S, 4),
        (600 * NS_PER_S, 3),
        (3600 * NS_PER_S, 1),
        (36_000 * NS_PER_S, 0),
    ],
)
def test_certain_characters(uncertainty_ns: int, certain: int) -> None:
    assert certain_characters(uncertainty_ns) == certain


@pytest.mark.parametrize(
    ("uncertainty_ns", "parts"),
    [
        (500_000, ("00:05:17", "", ".293", "")),
        (4 * MS, ("00:05:17", "", ".29", "3")),
        (40 * MS, ("00:05:17", "", ".2", "93")),
        (171 * MS, ("00:05:17", "", ".", "293")),
        (2 * NS_PER_S, ("00:05:1", "7", "", ".293")),
        (90 * NS_PER_S, ("00:0", "5:17", "", ".293")),
    ],
)
def test_view_splits_the_time(uncertainty_ns: int, parts: tuple[str, str, str, str]) -> None:
    view = build_main_view(_reading(uncertainty_ns), None, SETTINGS, Hemisphere.SOUTH)
    # The time itself is unchanged: resolution stays the millisecond (cahier des charges).
    assert (view.time_main, view.time_ms) == ("00:05:17", ".293")
    assert split_time(view) == parts
    assert "".join(parts) == "00:05:17.293"


def test_masked_view_is_not_split() -> None:
    hidden = ClockReading(ClockStatus.SYNC_REQUIRED, None, None, None, False, True)
    view = build_main_view(hidden, None, SETTINGS, Hemisphere.SOUTH)
    assert split_time(view) == ("--:--:--", "", ".---", "")


def test_console_renders_uncertain_digits_faint() -> None:
    snapshot = build_snapshot(_reading(171 * MS), None, SETTINGS)
    assert snapshot.time == "00:05:17.293"
    assert snapshot.time_certain == 9
    assert "  00:05:17.293  UTC+03:00" in render_text(snapshot)  # plain text: no sequence
    assert "  00:05:17.\x1b[2m293\x1b[22m  UTC+03:00" in render_text(snapshot, dim=True)
    exact = build_snapshot(_reading(500_000), None, SETTINGS)
    assert "\x1b" not in render_text(exact, dim=True)


def test_gui_shows_uncertain_digits_dimmed(context: None, tmp_path: Path) -> None:  # noqa: F811
    gui, _ = _make(tmp_path)  # synchronised to ±123 ms
    gui.update()
    assert (dpg.get_value("time"), dpg.get_value("time_dim")) == ("00:05:17", "")
    assert (dpg.get_value("millis"), dpg.get_value("millis_dim")) == (".", "293")
    for tag, colour in (("millis", MUTED), ("millis_dim", UNCERTAIN), ("time_dim", UNCERTAIN)):
        shown = dpg.get_item_configuration(tag)["color"][:3]
        assert [round(channel * 255) for channel in shown] == list(colour)
    assert MASKED != UNCERTAIN != MUTED
