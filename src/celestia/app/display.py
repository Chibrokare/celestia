"""Display model: every value of the specification mock-up (cahier des charges §4).

Two steps, so that an interface refreshing at 30 Hz (Q-009) stays fluid:

* :func:`compute_astro` — heavy (about 0.3 s): next equinox or solstice,
  previous and next lunar phases, illuminated fraction. To be run in a
  background worker about once a minute and whenever an event has passed.
* :func:`build_snapshot` — light: formats the clock reading and the cached
  astronomical state into French display strings.

Labels are in French (CONVENTIONS.md §7).
"""

from typing import Final, NamedTuple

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

WEEKDAYS: Final = ("Dimanche", "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi")
MONTHS: Final = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                 "septembre", "octobre", "novembre", "décembre")  # fmt: skip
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
}
FROZEN_NOTICE: Final = (
    "Affichage figé à la dernière synchronisation : aucune source de temps depuis le "
    "redémarrage du PC, temps écoulé inconnu. L'heure réelle est postérieure. "
    "Reconnecter Internet ou brancher le récepteur GPS USB."
)
"""Shown with the frozen display (D-059)."""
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
    every value is at that instant, not now.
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


def _decimal(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _local_datetime(tt_ns: int, offset_minutes: int) -> str:
    local = local_time(tt_ns_to_utc(tt_ns), offset_minutes)
    return (
        f"{local.day} {MONTHS[local.month - 1]} {local.year} – "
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
    return f"±{_decimal(uncertainty_ns / NS_PER_S)} s"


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
        notes.append("Coordonnées non renseignées : hémisphère Nord par défaut.")
    if settings_problem is not None:
        notes.append(f"Réglages ignorés ({settings_problem}).")
    if not reading.leap_table_valid:
        notes.append("Table des secondes intercalaires expirée : mise à jour du logiciel requise.")
    status = STATUSES[reading.status]
    if reading.utc is None or reading.tai_ns is None or reading.uncertainty_ns is None:
        source = (
            "Source : aucune — connexion Internet ou récepteur GPS USB requis "
            "pour la première synchronisation"
        )
        return Snapshot(status, None, format_offset(offset), None, None, None, None, None, None,
                        None, None, None, None, source, tuple(notes))  # fmt: skip
    local = local_time(reading.utc, offset)
    millisecond = local.nanosecond // 1_000_000
    time = f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}.{millisecond:03d}"
    date = f"{WEEKDAYS[local.weekday]} {local.day} {MONTHS[local.month - 1]} {local.year}"
    progress = year_progress(reading.utc, offset) * 100
    day_line = f"Jour {local.day_of_year} / {local.days_in_year} • {_decimal(progress)} %"
    leap = "Année bissextile" if local.is_leap_year else "Année non bissextile"
    drift = "dérive mesurée" if reading.drift_measured else "dérive estimée"
    origin = (
        "dernière synchro conservée (lancement précédent)"
        if reading.restored
        else f"GPS USB ({gps_port})"
        if gps_port is not None
        else f"NTP ({servers} serveur{'s' if servers > 1 else ''})"
    )
    if reading.frozen:
        notes.insert(0, FROZEN_NOTICE)
        source = (
            f"Source : dernière synchro conservée, figée • Instant figé "
            f"{format_uncertainty(reading.uncertainty_ns)} • temps écoulé inconnu"
        )
    else:
        source = (
            f"Source : {origin} + compteur monotone • "
            f"Incertitude : {format_uncertainty(reading.uncertainty_ns)} ({drift})"
        )
    if astro is None:
        return Snapshot(status, time, format_offset(offset), date, day_line, leap, None, None,
                        None, None, None, None, None, source, tuple(notes),
                        reading.frozen)  # fmt: skip
    tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
    event_season = SEASONS[season_starting_at(astro.next_event, astro.hemisphere)]
    remaining_days = (astro.next_event_tt_ns - tt_ns) / NS_PER_DAY
    age_days = (tt_ns - astro.previous_new_moon_tt_ns) / NS_PER_DAY
    phase = PHASES[phase_name(astro, tt_ns)]
    at_frozen = " à l'instant figé" if reading.frozen else ""
    return Snapshot(
        status,
        time,
        format_offset(offset),
        date,
        day_line,
        leap,
        SEASONS[astro.current_season],
        f"{SOLAR_EVENTS[astro.next_event]} (début : {event_season.lower()})",
        f"{_decimal(remaining_days)} jours{at_frozen} "
        f"({_local_datetime(astro.next_event_tt_ns, offset)})",
        f"{phase} • {_decimal(astro.illuminated_fraction * 100)} %",
        f"{_decimal(age_days)} jours{at_frozen}",
        _local_datetime(astro.next_full_moon_tt_ns, offset),
        _local_datetime(astro.next_new_moon_tt_ns, offset),
        source,
        tuple(notes),
        reading.frozen,
    )


def render_text(snapshot: Snapshot, title: str = "CELESTIA — HORLOGE ASTRONOMIQUE") -> str:
    """Return the snapshot as text, laid out like the specification mock-up."""
    lines = [title, ""]
    if snapshot.time is None:
        lines += [f"  {snapshot.status}", "", f"  {snapshot.source}"]
    else:
        lines += [
            f"  {snapshot.time}  {snapshot.offset}   [{snapshot.status}]",
            "",
            f"  {snapshot.date}",
            f"  {snapshot.day_of_year} • {snapshot.leap_year}",
            "",
        ]
        rows = (
            ("Saison actuelle", snapshot.season),
            ("Prochain événement", snapshot.next_event),
            ("Dans", snapshot.next_event_in),
            ("Lune", snapshot.moon_phase),
            ("Âge de la Lune", snapshot.moon_age),
            ("Prochaine Pleine", snapshot.next_full_moon),
            ("Prochaine Nouvelle", snapshot.next_new_moon),
        )
        lines += [f"  {label:<20}: {value}" for label, value in rows if value is not None]
        lines += ["", f"  {snapshot.source}"]
    lines += [f"  ! {note}" for note in snapshot.notes]
    return "\n".join(lines)
