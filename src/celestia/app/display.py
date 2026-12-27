"""Display model: every value of the specification mock-up (cahier des charges §4).

Two steps, so that an interface refreshing at 30 Hz (Q-009) stays fluid:

* :func:`compute_astro` — heavy (about 0.3 s): next equinox or solstice,
  previous and next lunar phases, illuminated fraction. To be run in a
  background worker about once a minute and whenever an event has passed.
* :func:`build_snapshot` — light: formats the clock reading and the cached
  astronomical state into French display strings.

Labels are written in French (CONVENTIONS.md §7) and shown in the interface
language through :func:`celestia.app.i18n.tr` (D-061).
"""

from typing import Final, NamedTuple

from celestia.app.i18n import decimal, month, tr, weekday
from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.lunar_phases import (
    PRINCIPAL_PHASE_WINDOW_NS,
    LunarPhase,
    PhaseName,
    illuminated_fraction,
    next_lunar_phase,
    previous_lunar_phase,
)
from celestia.astro.seasons import (
    Hemisphere,
    Season,
    SolarEvent,
    hemisphere_from_latitude,
    next_solar_event,
    season_starting_at,
)
from celestia.astro.timescales import tai_ns_to_tt_ns, tt_ns_to_utc
from celestia.calendar.year import format_offset, local_time, year_progress
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings

SEASONS: Final = {
    Season.SPRING: "Printemps",
    Season.SUMMER: "Été",
    Season.AUTUMN: "Automne",
    Season.WINTER: "Hiver",
}
SOLAR_EVENTS: Final = {
    SolarEvent.MARCH_EQUINOX: "Équinoxe de mars",
    SolarEvent.JUNE_SOLSTICE: "Solstice de juin",
    SolarEvent.SEPTEMBER_EQUINOX: "Équinoxe de septembre",
    SolarEvent.DECEMBER_SOLSTICE: "Solstice de décembre",
}
PHASES: Final = {
    PhaseName.NEW_MOON: "Nouvelle Lune",
    PhaseName.WAXING_CRESCENT: "Premier croissant",
    PhaseName.FIRST_QUARTER: "Premier quartier",
    PhaseName.WAXING_GIBBOUS: "Gibbeuse croissante",
    PhaseName.FULL_MOON: "Pleine Lune",
    PhaseName.WANING_GIBBOUS: "Gibbeuse décroissante",
    PhaseName.LAST_QUARTER: "Dernier quartier",
    PhaseName.WANING_CRESCENT: "Dernier croissant",
}
STATUSES: Final = {
    ClockStatus.SYNCHRONISED: "SYNCHRONISÉ",
    ClockStatus.UNVERIFIED: "NON VÉRIFIÉ",
    ClockStatus.SYNC_REQUIRED: "SYNCHRONISATION REQUISE",
    ClockStatus.FROZEN: "FIGÉ · DERNIÈRE SYNCHRO",
    ClockStatus.RTC_CALIBRATED: "RTC CALIBRÉE",
    ClockStatus.RTC_UNCALIBRATED: "RTC NON CALIBRÉE",
}
FROZEN_NOTICE: Final = (
    "Affichage figé à la dernière synchronisation : aucune source de temps depuis le "
    "redémarrage du PC, temps écoulé inconnu. L'heure réelle est postérieure. "
    "Reconnecter Internet ou brancher le récepteur GPS USB."
)
"""Shown with the frozen display (D-059)."""
DOUBTFUL_NOTICE: Final = (
    "Heure du module RTC non vérifiée : son horloge s'est arrêtée pendant une durée inconnue "
    "(pile de sauvegarde). L'heure affichée retarde d'une durée inconnue. Remise à l'heure : "
    "placer le cavalier et connecter Internet."
)
"""Shown when the only time left is that of a module whose oscillator stopped (D-078)."""
_PRINCIPAL: Final = {
    LunarPhase.NEW_MOON: PhaseName.NEW_MOON,
    LunarPhase.FIRST_QUARTER: PhaseName.FIRST_QUARTER,
    LunarPhase.FULL_MOON: PhaseName.FULL_MOON,
    LunarPhase.LAST_QUARTER: PhaseName.LAST_QUARTER,
}
_INTERMEDIATE: Final = {
    LunarPhase.NEW_MOON: PhaseName.WAXING_CRESCENT,
    LunarPhase.FIRST_QUARTER: PhaseName.WAXING_GIBBOUS,
    LunarPhase.FULL_MOON: PhaseName.WANING_GIBBOUS,
    LunarPhase.LAST_QUARTER: PhaseName.WANING_CRESCENT,
}
ASTRO_REFRESH_NS: Final = 60 * NS_PER_S
"""Maximum age of the cached astronomical state."""
TIME_DIGIT_UNITS_NS: Final = (
    36_000 * NS_PER_S, 3_600 * NS_PER_S, None, 600 * NS_PER_S, 60 * NS_PER_S, None,
    10 * NS_PER_S, NS_PER_S, None, 100_000_000, 10_000_000, 1_000_000,
)  # fmt: skip
"""Weight of each character of ``HH:MM:SS.mmm`` (None: separator)."""
_DIM: Final = "\x1b[2m"
_NOT_DIM: Final = "\x1b[22m"


def certain_characters(uncertainty_ns: int) -> int:
    """Return how many leading characters of ``HH:MM:SS.mmm`` are certain (D-062).

    A digit is certain when the uncertainty is smaller than its weight: with
    ±170 ms the tenths of a second are not, so ``HH:MM:SS.`` (9 characters) is
    certain and the three millisecond digits are shown dimmed. The resolution
    stays the millisecond; only the rendering tells exactness from resolution
    (CONTEXT.md §4.6).
    """
    for index, unit_ns in enumerate(TIME_DIGIT_UNITS_NS):
        if unit_ns is not None and uncertainty_ns >= unit_ns:
            return index
    return len(TIME_DIGIT_UNITS_NS)


class AstroState(NamedTuple):
    """Cached astronomical state, all instants in TT (ns since J2000.0)."""

    computed_tt_ns: int
    hemisphere: Hemisphere
    current_season: Season
    next_event: SolarEvent
    next_event_tt_ns: int
    previous_phase: LunarPhase
    previous_phase_tt_ns: int
    next_phase: LunarPhase
    next_phase_tt_ns: int
    previous_new_moon_tt_ns: int
    next_new_moon_tt_ns: int
    next_full_moon_tt_ns: int
    illuminated_fraction: float


class Snapshot(NamedTuple):
    """Strings to display; ``time`` is None when the time must be hidden (D-021).

    ``frozen`` marks the display of the last synchronisation instant (D-059):
    every value is at that instant, not now. ``time_certain`` is the number of
    leading characters of ``time`` that are certain (D-062).
    """

    status: str
    time: str | None
    offset: str
    date: str | None
    day_of_year: str | None
    leap_year: str | None
    season: str | None
    next_event: str | None
    next_event_in: str | None
    moon_phase: str | None
    moon_age: str | None
    next_full_moon: str | None
    next_new_moon: str | None
    source: str
    notes: tuple[str, ...]
    frozen: bool = False
    time_certain: int = len(TIME_DIGIT_UNITS_NS)


def hemisphere_of(settings: Settings) -> Hemisphere:
    """Return the hemisphere of the settings; North while no latitude is entered (D-043)."""
    if settings.latitude_deg is None:
        return Hemisphere.NORTH
    return hemisphere_from_latitude(settings.latitude_deg)


def compute_astro(tt_ns: int, hemisphere: Hemisphere) -> AstroState:
    """Compute the astronomical state at ``tt_ns`` (heavy, see module docstring)."""
    solar = next_solar_event(tt_ns)
    previous = previous_lunar_phase(tt_ns)
    following = next_lunar_phase(tt_ns)
    new_moon = previous_lunar_phase(tt_ns, LunarPhase.NEW_MOON)
    next_new = next_lunar_phase(tt_ns, LunarPhase.NEW_MOON)
    next_full = next_lunar_phase(tt_ns, LunarPhase.FULL_MOON)
    return AstroState(
        tt_ns,
        hemisphere,
        season_starting_at(SolarEvent((solar.event - 1) % 4), hemisphere),
        solar.event,
        solar.tt_ns,
        previous.phase,
        previous.tt_ns,
        following.phase,
        following.tt_ns,
        new_moon.tt_ns,
        next_new.tt_ns,
        next_full.tt_ns,
        illuminated_fraction(tt_ns),
    )


def astro_is_stale(astro: AstroState | None, tt_ns: int, hemisphere: Hemisphere) -> bool:
    """Return True when the cached state must be recomputed."""
    return (
        astro is None
        or astro.hemisphere is not hemisphere
        or tt_ns - astro.computed_tt_ns >= ASTRO_REFRESH_NS
        or tt_ns < astro.computed_tt_ns
        or tt_ns >= min(astro.next_event_tt_ns, astro.next_phase_tt_ns)
    )


def _local_datetime(tt_ns: int, offset_minutes: int) -> str:
    local = local_time(tt_ns_to_utc(tt_ns), offset_minutes)
    return (
        f"{local.day} {month(local.month - 1)} {local.year} – "
        f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}"
    )


def phase_name(astro: AstroState, tt_ns: int) -> PhaseName:
    """Return the name of the lunar phase at ``tt_ns`` (principal within ±12 h, D-033)."""
    if tt_ns - astro.previous_phase_tt_ns <= PRINCIPAL_PHASE_WINDOW_NS:
        return _PRINCIPAL[astro.previous_phase]
    if astro.next_phase_tt_ns - tt_ns <= PRINCIPAL_PHASE_WINDOW_NS:
        return _PRINCIPAL[astro.next_phase]
    return _INTERMEDIATE[astro.previous_phase]


def format_uncertainty(uncertainty_ns: int) -> str:
    """Return ``±12 ms``, ``±1,4 s`` style text."""
    if uncertainty_ns < NS_PER_S:
        return f"±{max(1, round(uncertainty_ns / 1_000_000))} ms"
    return f"±{decimal(uncertainty_ns / NS_PER_S)} s"


def build_snapshot(  # noqa: PLR0913, PLR0917 - one argument per independent source
    reading: ClockReading,
    astro: AstroState | None,
    settings: Settings,
    servers: int = 0,
    settings_problem: str | None = None,
    gps_port: str | None = None,
) -> Snapshot:
    """Format the display strings (light, see module docstring)."""
    offset = settings.utc_offset_minutes
    notes: list[str] = []
    if settings.latitude_deg is None:
        notes.append(tr("Coordonnées non renseignées : hémisphère Nord par défaut."))
    if settings_problem is not None:
        notes.append(tr("Réglages ignorés ({problem}).").format(problem=settings_problem))
    if not reading.leap_table_valid:
        notes.append(
            tr("Table des secondes intercalaires expirée : mise à jour du logiciel requise.")
        )
    status = tr(STATUSES[reading.status])
    if reading.utc is None or reading.tai_ns is None or reading.uncertainty_ns is None:
        source = tr(
            "Source : aucune — connexion Internet ou récepteur GPS USB requis "
            "pour la première synchronisation"
        )
        return Snapshot(status, None, format_offset(offset), None, None, None, None, None, None,
                        None, None, None, None, source, tuple(notes))  # fmt: skip
    local = local_time(reading.utc, offset)
    millisecond = local.nanosecond // 1_000_000
    time = f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}.{millisecond:03d}"
    date = f"{weekday(local.weekday)} {local.day} {month(local.month - 1)} {local.year}"
    progress = year_progress(reading.utc, offset) * 100
    day_line = tr("Jour {day} / {total} • {progress} %").format(
        day=local.day_of_year, total=local.days_in_year, progress=decimal(progress)
    )
    leap = tr("Année bissextile") if local.is_leap_year else tr("Année non bissextile")
    drift = tr("dérive mesurée") if reading.drift_measured else tr("dérive estimée")
    origin = (
        tr("module RTC")
        if reading.rtc
        else tr("dernière synchro conservée (lancement précédent)")
        if reading.restored
        else tr("GPS USB ({port})").format(port=gps_port)
        if gps_port is not None
        else tr("NTP ({count} serveurs)").format(count=servers)
        if servers > 1
        else tr("NTP ({count} serveur)").format(count=servers)
    )
    if reading.doubtful:
        notes.insert(0, tr(DOUBTFUL_NOTICE))
        source = tr(
            "Source : module RTC, arrêté pendant une durée inconnue • Incertitude : inconnue"
        )
    elif reading.frozen:
        notes.insert(0, tr(FROZEN_NOTICE))
        source = tr(
            "Source : dernière synchro conservée, figée • Instant figé "
            "{uncertainty} • temps écoulé inconnu"
        ).format(uncertainty=format_uncertainty(reading.uncertainty_ns))
    else:
        source = tr(
            "Source : {origin} + compteur monotone • Incertitude : {uncertainty} ({drift})"
        ).format(origin=origin, uncertainty=format_uncertainty(reading.uncertainty_ns), drift=drift)
    certain = 0 if reading.doubtful else certain_characters(reading.uncertainty_ns)
    if astro is None:
        return Snapshot(status, time, format_offset(offset), date, day_line, leap, None, None,
                        None, None, None, None, None, source, tuple(notes),
                        reading.frozen, certain)  # fmt: skip
    tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
    event_season = tr(SEASONS[season_starting_at(astro.next_event, astro.hemisphere)])
    remaining_days = (astro.next_event_tt_ns - tt_ns) / NS_PER_DAY
    age_days = (tt_ns - astro.previous_new_moon_tt_ns) / NS_PER_DAY
    phase = tr(PHASES[phase_name(astro, tt_ns)])
    at_frozen = tr(" à l'instant figé") if reading.frozen else ""
    days = tr("{count} jours")
    return Snapshot(
        status,
        time,
        format_offset(offset),
        date,
        day_line,
        leap,
        tr(SEASONS[astro.current_season]),
        tr("{event} (début : {season})").format(
            event=tr(SOLAR_EVENTS[astro.next_event]), season=event_season.lower()
        ),
        f"{days.format(count=decimal(remaining_days))}{at_frozen} "
        f"({_local_datetime(astro.next_event_tt_ns, offset)})",
        f"{phase} • {decimal(astro.illuminated_fraction * 100)} %",
        f"{days.format(count=decimal(age_days))}{at_frozen}",
        _local_datetime(astro.next_full_moon_tt_ns, offset),
        _local_datetime(astro.next_new_moon_tt_ns, offset),
        source,
        tuple(notes),
        reading.frozen,
        certain,
    )


def render_text(snapshot: Snapshot, title: str | None = None, dim: bool = False) -> str:
    """Return the snapshot as text, laid out like the specification mock-up.

    With ``dim`` (terminal interpreting ANSI sequences), the digits of the
    time finer than its uncertainty are rendered faint (D-062).
    """
    lines = [tr("CELESTIA — HORLOGE ASTRONOMIQUE") if title is None else title, ""]
    if snapshot.time is None:
        lines += [f"  {snapshot.status}", "", f"  {snapshot.source}"]
    else:
        shown = snapshot.time
        if dim and snapshot.time_certain < len(shown):
            certain = snapshot.time_certain
            shown = f"{shown[:certain]}{_DIM}{shown[certain:]}{_NOT_DIM}"
        lines += [
            f"  {shown}  {snapshot.offset}   [{snapshot.status}]",
            "",
            f"  {snapshot.date}",
            f"  {snapshot.day_of_year} • {snapshot.leap_year}",
            "",
        ]
        rows = (
            (tr("Saison actuelle"), snapshot.season),
            (tr("Prochain événement"), snapshot.next_event),
            (tr("Dans"), snapshot.next_event_in),
            (tr("Lune"), snapshot.moon_phase),
            (tr("Âge de la Lune"), snapshot.moon_age),
            (tr("Prochaine Pleine"), snapshot.next_full_moon),
            (tr("Prochaine Nouvelle"), snapshot.next_new_moon),
        )
        lines += [f"  {label:<20}: {value}" for label, value in rows if value is not None]
        lines += ["", f"  {snapshot.source}"]
    lines += [f"  ! {note}" for note in snapshot.notes]
    return "\n".join(lines)
