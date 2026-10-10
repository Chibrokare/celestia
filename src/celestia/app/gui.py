"""Dear PyGui interface of CELESTIA (D-020, D-044; maquette validée le 2026-10-10).

Three parts:

* :class:`AstroWorker` — background thread keeping the astronomical state
  fresh (≈ 0.3 s per computation, D-045), so that frames never wait for it;
* :class:`CelestiaGui` — builds the widgets once, then :meth:`CelestiaGui.update`
  refreshes them from one clock reading (called at 30 Hz, D-044);
* :func:`main` — viewport and render loop.

Every displayed string comes from :mod:`celestia.app.gui_view`. The only
settings offered are the coordinates and the display offset (D-006).
"""

import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

import dearpygui.dearpygui as dpg

from celestia.app.console import SyncWorker, server_lines
from celestia.app.display import AstroState, astro_is_stale, compute_astro, hemisphere_of
from celestia.app.gui_view import (
    ACCENT,
    BORDER,
    ERROR,
    GROUND,
    MASKED,
    MOON_DARK,
    MUTED,
    PANEL,
    TEXT,
    TIME,
    WARNING,
    MainView,
    build_main_view,
    moon_segments,
    offset_choices,
    parse_angle,
)
from celestia.astro.seasons import Hemisphere
from celestia.astro.timescales import tai_ns_to_tt_ns
from celestia.timesource.clock import ReferenceClock
from celestia.timesource.ntp import MAX_SYNC_DURATION_S, synchronise
from celestia.timesource.state import Settings, StateError, load, save, state_path

FONTS_DIR: Final = Path(__file__).parent / "fonts"
FRAME_PERIOD_S: Final = 1 / 30
"""Refresh period of the displayed values (D-044)."""
VIEWPORT_SIZE: Final = (1120, 760)
WINDOW_TITLE: Final = "CELESTIA - Horloge astronomique"
"""ASCII only: Windows showed the em dash as « â€" » in the title bar (Dear PyGui 2.3.1)."""
MOON_RADIUS: Final = 24.0
_ICON: Final = 56


class AstroWorker:
    """Recompute the astronomical state in the background when it is stale (D-045)."""

    def __init__(
        self,
        clock: ReferenceClock,
        hemisphere: Callable[[], Hemisphere],
        compute: Callable[[int, Hemisphere], AstroState] = compute_astro,
        period_s: float = 0.5,
    ) -> None:
        """Prepare the worker; :meth:`start` launches it."""
        self._clock = clock
        self._hemisphere = hemisphere
        self._compute = compute
        self._period_s = period_s
        self.astro: AstroState | None = None
        self._stop = threading.Event()

    def run_once(self) -> None:
        """Recompute the state if the clock is set and the cached state is stale."""
        reading = self._clock.read()
        if reading.tai_ns is None:
            return
        tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
        hemisphere = self._hemisphere()
        if astro_is_stale(self.astro, tt_ns, hemisphere):
            self.astro = self._compute(tt_ns, hemisphere)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.run_once()
            self._stop.wait(self._period_s)

    def start(self) -> None:
        """Start the background thread."""
        threading.Thread(target=self._loop, name="celestia-astro", daemon=True).start()

    def stop(self) -> None:
        """Ask the background thread to stop."""
        self._stop.set()


def _rgba(colour: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return (*colour, alpha)


class CelestiaGui:
    """Widgets of the main window and of the settings dialog."""

    def __init__(  # noqa: PLR0913, PLR0917 - injected collaborators
        self,
        clock: ReferenceClock,
        sync: SyncWorker,
        astro: AstroWorker,
        settings: Settings,
        path: Path,
        problem: str | None = None,
        monotonic_ns: Callable[[], int] = time.perf_counter_ns,
    ) -> None:
        """Keep the collaborators; :meth:`build` creates the widgets."""
        self.clock = clock
        self.sync = sync
        self.astro = astro
        self.settings = settings
        self.path = path
        self.problem = problem
        self._monotonic_ns = monotonic_ns
        self._started_ns = monotonic_ns()
        self._moon_key: tuple[str, bool, bool] | None = None
        self._offsets = offset_choices()
        self.fonts: dict[str, int | str] = {}

    # Construction ---------------------------------------------------------

    def load_fonts(self) -> None:
        """Register the embedded fonts (SIL OFL 1.1, THIRD_PARTY_NOTICES.md).

        Dear PyGui 2 loads the glyphs each text needs (no character ranges).
        """
        specs = {
            "body": ("IBMPlexSans-Regular.ttf", 16),
            "small": ("IBMPlexSans-Regular.ttf", 14),
            "label": ("IBMPlexSans-SemiBold.ttf", 14),
            "brand": ("IBMPlexSans-SemiBold.ttf", 16),
            "title": ("IBMPlexSans-Regular.ttf", 27),
            "value": ("IBMPlexSans-Regular.ttf", 29),
            "mono": ("JetBrainsMono-Regular.ttf", 15),
            "offset": ("JetBrainsMono-Regular.ttf", 21),
            "millis": ("JetBrainsMono-Medium.ttf", 56),
            "clock": ("JetBrainsMono-Medium.ttf", 96),
        }
        with dpg.font_registry():
            for name, (file, size) in specs.items():
                self.fonts[name] = dpg.add_font(str(FONTS_DIR / file), size)
        dpg.bind_font(self.fonts["body"])

    def _theme(self) -> None:
        with dpg.theme() as theme, dpg.theme_component(dpg.mvAll):
            colours = {
                dpg.mvThemeCol_WindowBg: GROUND,
                dpg.mvThemeCol_ChildBg: PANEL,
                dpg.mvThemeCol_PopupBg: GROUND,
                dpg.mvThemeCol_Border: BORDER,
                dpg.mvThemeCol_Text: TEXT,
                dpg.mvThemeCol_FrameBg: PANEL,
                dpg.mvThemeCol_FrameBgHovered: (31, 38, 48),
                dpg.mvThemeCol_Button: PANEL,
                dpg.mvThemeCol_ButtonHovered: (31, 38, 48),
                dpg.mvThemeCol_ButtonActive: BORDER,
                dpg.mvThemeCol_Header: PANEL,
                dpg.mvThemeCol_HeaderHovered: (31, 38, 48),
                dpg.mvThemeCol_PlotHistogram: ACCENT,
                dpg.mvThemeCol_TitleBg: PANEL,
                dpg.mvThemeCol_TitleBgActive: PANEL,
                dpg.mvThemeCol_ScrollbarBg: GROUND,
                dpg.mvThemeCol_ModalWindowDimBg: (0, 0, 0),
            }
            for target, colour in colours.items():
                alpha = 150 if target == dpg.mvThemeCol_ModalWindowDimBg else 255
                dpg.add_theme_color(target, _rgba(colour, alpha))
            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 32, 22)
            dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 12, 8)
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 12, 6)
            dpg.add_theme_style(dpg.mvStyleVar_CellPadding, 6, 3)
            dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 10)
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 6)
            dpg.add_theme_style(dpg.mvStyleVar_ChildBorderSize, 1)
        dpg.bind_theme(theme)
        with dpg.theme(tag="panel"), dpg.theme_component(dpg.mvChildWindow):
            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 22, 14)
        with dpg.theme(tag="primary_button"), dpg.theme_component(dpg.mvButton):
            dpg.add_theme_color(dpg.mvThemeCol_Button, _rgba(ACCENT))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (243, 200, 115, 255))
            dpg.add_theme_color(dpg.mvThemeCol_Text, (20, 17, 10, 255))

    def _key_value(self, rows: list[tuple[str, str]]) -> None:
        with dpg.table(header_row=False, borders_innerV=False, policy=dpg.mvTable_SizingFixedFit):
            dpg.add_table_column()
            dpg.add_table_column(width_stretch=True)
            for label, tag in rows:
                with dpg.table_row():
                    dpg.add_text(label, color=MUTED)
                    dpg.add_text("", tag=tag)
                    dpg.bind_item_font(tag, self.fonts["mono"])

    def build(self) -> None:
        """Create every widget (once)."""
        self._theme()
        with dpg.window(tag="main", no_scrollbar=False):
            with dpg.table(header_row=False, policy=dpg.mvTable_SizingStretchProp):
                dpg.add_table_column(width_stretch=True)
                dpg.add_table_column(width_fixed=True)
                with dpg.table_row():
                    with dpg.group(horizontal=True):
                        dpg.add_text("C E L E S T I A", tag="brand")
                        dpg.add_text("HORLOGE ASTRONOMIQUE", color=MUTED)
                    dpg.add_button(label="Réglages", callback=self.open_settings, height=44)
            self._build_clock()
            self._build_sync()
            self._build_date()
            self._build_panels()
            dpg.add_text("", tag="notes", color=WARNING, wrap=1040, show=False)
            dpg.add_separator()
            dpg.add_text("", tag="place", color=MUTED)
            with dpg.collapsing_header(label="Détail des serveurs NTP", tag="servers_header"):
                dpg.add_text("", tag="servers")
                dpg.bind_item_font("servers", self.fonts["mono"])
        dpg.bind_item_font("brand", self.fonts["brand"])
        self._build_settings()
        dpg.set_primary_window("main", True)

    def _build_clock(self) -> None:
        with dpg.child_window(height=186, border=True, tag="clock_panel", no_scrollbar=True):
            with dpg.group(horizontal=True):
                dpg.add_text("--:--:--", tag="time", color=TIME)
                with dpg.group():
                    dpg.add_spacer(height=30)
                    dpg.add_text(".---", tag="millis", color=MUTED)
                with dpg.group():
                    dpg.add_spacer(height=58)
                    dpg.add_text("", tag="offset", color=MUTED)
            with dpg.group(horizontal=True):
                with dpg.drawlist(width=14, height=20):
                    dpg.draw_circle((7, 13), 5, tag="badge_dot", fill=_rgba(WARNING))
                dpg.add_text("", tag="status")
                dpg.add_spacer(width=8)
                dpg.add_text("", tag="uncertainty")
                dpg.add_spacer(width=8)
                dpg.add_text("", tag="source", color=MUTED)
        for tag, font in (
            ("time", "clock"),
            ("millis", "millis"),
            ("offset", "offset"),
            ("status", "label"),
            ("uncertainty", "mono"),
            ("source", "small"),
        ):
            dpg.bind_item_font(tag, self.fonts[font])

    def _build_sync(self) -> None:
        with dpg.group(tag="sync_group"):
            dpg.add_text("", tag="sync_text")
            dpg.add_progress_bar(tag="sync_bar", width=-1, height=8, default_value=0.0)

    def _build_date(self) -> None:
        with dpg.group(tag="date_group"):
            with dpg.group(horizontal=True):
                dpg.add_text("", tag="date")
                dpg.add_spacer(width=24)
                dpg.add_text("", tag="day_line", color=MUTED)
            with dpg.group(horizontal=True):
                with dpg.group():
                    dpg.add_spacer(height=4)
                    dpg.add_progress_bar(tag="year_bar", width=-96, height=8, default_value=0.0)
                dpg.add_text("", tag="year_text")
        dpg.bind_item_theme("clock_panel", "panel")
        dpg.bind_item_font("date", self.fonts["title"])
        dpg.bind_item_font("day_line", self.fonts["small"])
        dpg.bind_item_font("year_text", self.fonts["mono"])

    def _build_panels(self) -> None:
        with dpg.table(header_row=False, tag="astro_panels", policy=dpg.mvTable_SizingStretchSame):
            dpg.add_table_column()
            dpg.add_table_column()
            with dpg.table_row():
                with dpg.child_window(height=236, border=True, no_scrollbar=True, tag="sun_panel"):
                    dpg.add_text("SOLEIL", tag="sun_title", color=MUTED)
                    with dpg.group(horizontal=True):
                        with dpg.drawlist(width=_ICON, height=_ICON):
                            dpg.draw_circle((28, 28), 12, color=_rgba(ACCENT), fill=_rgba(ACCENT))
                            for x1, y1, x2, y2 in (
                                (28, 4, 28, 11),
                                (28, 45, 28, 52),
                                (4, 28, 11, 28),
                                (45, 28, 52, 28),
                                (11, 11, 16, 16),
                                (40, 40, 45, 45),
                                (11, 45, 16, 40),
                                (40, 16, 45, 11),
                            ):
                                dpg.draw_line(
                                    (x1, y1), (x2, y2), color=_rgba(ACCENT), thickness=2.4
                                )
                        with dpg.group():
                            dpg.add_text("", tag="season_title", color=MUTED)
                            dpg.add_text("", tag="season")
                    self._key_value(
                        [
                            ("Prochain événement", "next_event"),
                            ("Instant", "event_instant"),
                            ("Dans", "event_in"),
                        ]
                    )
                with dpg.child_window(height=236, border=True, no_scrollbar=True, tag="moon_panel"):
                    dpg.add_text("LUNE", tag="moon_title", color=MUTED)
                    with dpg.group(horizontal=True):
                        dpg.add_drawlist(width=_ICON, height=_ICON, tag="moon")
                        with dpg.group():
                            dpg.add_text("Phase · fraction éclairée", color=MUTED)
                            with dpg.group(horizontal=True):
                                dpg.add_text("", tag="moon_phase")
                                dpg.add_text("", tag="moon_fraction")
                    self._key_value(
                        [
                            ("Âge", "moon_age"),
                            ("Nouvelle Lune", "new_moon"),
                            ("Pleine Lune", "full_moon"),
                        ]
                    )
        for tag, font in (
            ("sun_title", "label"),
            ("moon_title", "label"),
            ("season_title", "small"),
            ("season", "value"),
            ("moon_phase", "value"),
            ("moon_fraction", "value"),
        ):
            dpg.bind_item_font(tag, self.fonts[font])
        dpg.bind_item_theme("sun_panel", "panel")
        dpg.bind_item_theme("moon_panel", "panel")
        dpg.configure_item("next_event", wrap=330)
        dpg.bind_item_font("next_event", self.fonts["body"])

    def _build_settings(self) -> None:
        with dpg.window(
            label="Réglages",
            tag="settings",
            modal=True,
            show=False,
            width=560,
            height=660,
            pos=(280, 40),
            no_resize=True,
            no_collapse=True,
            no_move=True,
        ):
            dpg.add_text(
                "Lieu d'observation et décalage d'affichage. "
                "L'heure et la date ne sont pas réglables.",
                color=MUTED,
                wrap=480,
            )
            dpg.add_text("COORDONNÉES (WGS 84)", tag="coords_title", color=MUTED)
            dpg.add_text("Latitude")
            dpg.add_input_text(tag="latitude", width=-1, callback=self._preview_hemisphere)
            dpg.add_text("−90 à 90 · degrés décimaux ou DMS (16°50′00″ S)", color=MUTED)
            dpg.add_text("Longitude")
            dpg.add_input_text(tag="longitude", width=-1)
            dpg.add_text("−180 à 180 · E ou O/W", color=MUTED)
            dpg.add_text("", tag="hemisphere_preview", color=MUTED)
            dpg.add_spacer(height=6)
            dpg.add_text("DÉCALAGE D'AFFICHAGE", tag="offset_title", color=MUTED)
            dpg.add_text("Décalage fixe par rapport à UTC")
            dpg.add_combo([label for _, label in self._offsets], tag="offset_choice", width=-1)
            dpg.add_text(
                "−12:00 à +14:00 par pas de 15 min · sans heure d'été · la référence reste UTC",
                color=MUTED,
                wrap=480,
            )
            dpg.add_text("", tag="settings_error", color=ERROR, wrap=480)
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=250)
                dpg.add_button(label="Annuler", width=110, height=44, callback=self.close_settings)
                dpg.add_button(
                    label="Enregistrer",
                    tag="save_button",
                    width=130,
                    height=44,
                    callback=self.save_settings,
                )
        dpg.bind_item_font("coords_title", self.fonts["label"])
        dpg.bind_item_font("offset_title", self.fonts["label"])
        for tag in ("latitude", "longitude", "offset_choice"):
            dpg.bind_item_font(tag, self.fonts["mono"])
        dpg.bind_item_theme("save_button", "primary_button")

    # Settings -------------------------------------------------------------

    def open_settings(self) -> None:
        """Show the settings dialog filled with the current values."""
        latitude, longitude = self.settings.latitude_deg, self.settings.longitude_deg
        dpg.set_value("latitude", "" if latitude is None else f"{latitude:g}")
        dpg.set_value("longitude", "" if longitude is None else f"{longitude:g}")
        labels = dict(self._offsets)
        dpg.set_value("offset_choice", labels[self.settings.utc_offset_minutes])
        dpg.set_value("settings_error", "")
        self._preview_hemisphere()
        dpg.configure_item("settings", show=True)

    def close_settings(self) -> None:
        """Hide the settings dialog without saving."""
        dpg.configure_item("settings", show=False)

    def _preview_hemisphere(self) -> None:
        try:
            latitude = parse_angle(dpg.get_value("latitude"), "Latitude", 90.0, "NS", "S")
        except ValueError:
            dpg.set_value("hemisphere_preview", "")
            return
        south = latitude < 0
        dpg.set_value(
            "hemisphere_preview",
            "Hémisphère déduit : Sud — libellés des saisons inversés"
            if south
            else "Hémisphère déduit : Nord",
        )

    def read_form(self) -> Settings:
        """Return the settings entered in the dialog.

        Raises:
            ValueError: With a French message if an entry is invalid.
        """
        latitude_text = dpg.get_value("latitude").strip()
        longitude_text = dpg.get_value("longitude").strip()
        offset = {label: minutes for minutes, label in self._offsets}[
            dpg.get_value("offset_choice")
        ]
        if not latitude_text and not longitude_text:
            return Settings(None, None, offset)
        if not latitude_text or not longitude_text:
            raise ValueError("Saisir la latitude et la longitude, ou laisser les deux vides.")
        return Settings(
            parse_angle(latitude_text, "Latitude", 90.0, "NS", "S"),
            parse_angle(longitude_text, "Longitude", 180.0, "EWO", "WO"),
            offset,
        )

    def save_settings(self) -> None:
        """Validate, write the signed state file, apply; show the error otherwise."""
        try:
            settings = self.read_form()
            save(self.path, settings)
        except (ValueError, OSError) as error:
            failed = isinstance(error, StateError | OSError)
            message = f"Enregistrement impossible : {error}" if failed else str(error)
            dpg.set_value("settings_error", message)
            return
        self.settings = settings
        self.problem = None
        self.close_settings()

    # Refresh --------------------------------------------------------------

    def hemisphere(self) -> Hemisphere:
        """Return the hemisphere of the current settings (read by :class:`AstroWorker`)."""
        return hemisphere_of(self.settings)

    def view(self) -> MainView:
        """Return the view of the current instant."""
        reading = self.clock.read()
        hemisphere = self.hemisphere()
        astro = self.astro.astro
        if astro is not None and astro.hemisphere is not hemisphere:
            astro = None
        last = self.clock.last_synchronisation_mono_ns()
        age = None if last is None else self._monotonic_ns() - last
        return build_main_view(
            reading, astro, self.settings, hemisphere, self.sync.servers, self.problem, age
        )

    def update(self) -> MainView:
        """Refresh every widget from one clock reading; return the view shown."""
        view = self.view()
        values = {
            "time": view.time_main,
            "millis": view.time_ms,
            "offset": view.offset,
            "status": view.status,
            "uncertainty": view.uncertainty,
            "source": view.source,
            "date": view.date,
            "day_line": view.day_line,
            "year_text": view.progress_text,
            "year_bar": view.progress,
            "season_title": view.season_title,
            "season": view.season,
            "next_event": view.next_event,
            "event_instant": view.event_instant,
            "event_in": view.event_in,
            "moon_phase": f"{view.moon_phase} · ",
            "moon_fraction": view.moon_fraction_text,
            "moon_age": view.moon_age,
            "new_moon": view.new_moon,
            "full_moon": view.full_moon,
            "place": view.place,
            "notes": "\n".join(view.notes),
            "servers": "\n".join(line.strip() for line in server_lines(self.sync.reports)[1:]),
        }
        for tag, value in values.items():
            dpg.set_value(tag, value)
        dpg.configure_item("time", color=MASKED if view.masked else TIME)
        dpg.configure_item("millis", color=MASKED if view.masked else MUTED)
        dpg.configure_item("status", color=view.status_colour)
        dpg.configure_item(
            "badge_dot", fill=_rgba(view.status_colour), color=_rgba(view.status_colour)
        )
        dpg.configure_item("notes", show=bool(view.notes))
        dpg.configure_item("date_group", show=not view.masked)
        dpg.configure_item("astro_panels", show=not view.masked and bool(view.season))
        self._update_sync(view)
        self._draw_moon(view)
        return view

    def _update_sync(self, view: MainView) -> None:
        dpg.configure_item("sync_group", show=view.masked)
        if not view.masked:
            return
        if self.sync.first_done.is_set():
            dpg.set_value(
                "sync_text",
                "Synchronisation impossible pour l'instant ; nouvelle "
                "tentative automatique. Voir le détail des serveurs ci-dessous.",
            )
            dpg.set_value("sync_bar", 0.0)
            dpg.set_value("servers_header", True)
            return
        elapsed = (self._monotonic_ns() - self._started_ns) / 1e9
        dpg.set_value(
            "sync_text",
            f"Synchronisation NTP en cours…  ({elapsed:.0f} s / {MAX_SYNC_DURATION_S:.0f} s max.)",
        )
        dpg.set_value("sync_bar", min(1.0, elapsed / MAX_SYNC_DURATION_S))

    def _draw_moon(self, view: MainView) -> None:
        key = (view.moon_fraction_text, view.moon_waxing, view.south)
        if key == self._moon_key or not view.moon_fraction_text:
            return
        self._moon_key = key
        dpg.delete_item("moon", children_only=True)
        centre = _ICON / 2
        dpg.draw_circle(
            (centre, centre),
            MOON_RADIUS,
            parent="moon",
            color=_rgba(MUTED, 90),
            fill=_rgba(MOON_DARK),
        )
        for x1, y1, x2, y2 in moon_segments(
            view.moon_fraction, view.moon_waxing, view.south, centre, MOON_RADIUS
        ):
            dpg.draw_line((x1, y1), (x2, y2), parent="moon", color=_rgba(TEXT), thickness=1.2)


def _report_failure(message: str) -> None:  # pragma: no cover - needs a display
    """Show ``message`` in a Windows message box (no console in the .exe), else print it."""
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415 - Windows only

        ctypes.windll.user32.MessageBoxW(None, message, "CELESTIA", 0x10)
        return
    print(f"CELESTIA : {message}. Utiliser « python -m celestia --console ».")


def main() -> int:  # pragma: no cover - needs a display; logic tested through CelestiaGui
    """Open the window and run the render loop; return the exit status."""
    loaded = load(state_path())
    clock = ReferenceClock()
    sync = SyncWorker(clock, synchronise)
    # Late binding: the worker asks the interface, created on the same line.
    gui = CelestiaGui(
        clock,
        sync,
        AstroWorker(clock, lambda: gui.hemisphere()),  # noqa: PLW0108
        loaded.settings,
        loaded.path,
        loaded.problem,
    )
    dpg.create_context()
    try:
        gui.load_fonts()
        gui.build()
        dpg.create_viewport(
            title=WINDOW_TITLE,
            width=VIEWPORT_SIZE[0],
            height=VIEWPORT_SIZE[1],
            min_width=760,
            min_height=560,
        )
        dpg.setup_dearpygui()
        dpg.show_viewport()
    except Exception as error:
        _report_failure(f"Interface graphique indisponible : {error}")
        dpg.destroy_context()
        return 1
    sync.start()
    gui.astro.start()
    last = 0.0
    try:
        while dpg.is_dearpygui_running():
            now = time.perf_counter()
            if now - last >= FRAME_PERIOD_S:
                gui.update()
                last = now
            dpg.render_dearpygui_frame()
    finally:
        sync.stop()
        gui.astro.stop()
        dpg.destroy_context()
    return 0
