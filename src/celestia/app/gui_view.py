"""View model of the Dear PyGui interface (maquette validée le 2026-10-10).

Pure functions only (no Dear PyGui import), so that every displayed value is
tested: strings of the main screen, colours of the state badge, geometry of
the Moon disc, parsing of the settings form.

The time and its uncertainty come from ``timesource.clock`` only; the system
clock is never read (AGENTS.md §4).
"""

import math
import re
from typing import Final, NamedTuple

from celestia.app.display import (
    DOUBTFUL_NOTICE,
    PHASES,
    SEASONS,
    SOLAR_EVENTS,
    STATUSES,
    TIME_DIGIT_UNITS_NS,
    AstroState,
    certain_characters,
    format_uncertainty,
    phase_name,
)
from celestia.app.i18n import compass, decimal, month, month_short, tr, weekday
from celestia.astro.constants import NS_PER_DAY, NS_PER_S
from celestia.astro.horizon import SolarEstimate, SunPosition, estimate_from_shadow
from celestia.astro.lunar_phases import LunarPhase
from celestia.astro.seasons import Hemisphere, season_starting_at
from celestia.astro.timescales import tai_ns_to_tt_ns, tt_ns_to_utc
from celestia.calendar.gregorian import days_from_civil
from celestia.calendar.year import (
    MAX_OFFSET_MINUTES,
    MIN_OFFSET_MINUTES,
    OFFSET_STEP_MINUTES,
    format_offset,
    local_time,
    year_progress,
)
from celestia.timesource.clock import ClockReading, ClockStatus
from celestia.timesource.state import Settings

Colour = tuple[int, int, int]

GROUND: Final[Colour] = (14, 17, 22)
PANEL: Final[Colour] = (22, 27, 34)
BORDER: Final[Colour] = (34, 41, 52)
TEXT: Final[Colour] = (230, 232, 235)
TIME: Final[Colour] = (242, 244, 247)
MUTED: Final[Colour] = (154, 164, 178)
MASKED: Final[Colour] = (58, 66, 78)
UNCERTAIN: Final[Colour] = (92, 102, 117)
"""Digits of the time finer than the uncertainty (D-062): between MUTED and MASKED."""
ACCENT: Final[Colour] = (232, 176, 75)
GOOD: Final[Colour] = (95, 211, 160)
WARNING: Final[Colour] = (240, 163, 94)
ERROR: Final[Colour] = (255, 138, 128)
MOON_DARK: Final[Colour] = (42, 49, 59)

STATUS_COLOURS: Final = {
    ClockStatus.SYNCHRONISED: GOOD,
    ClockStatus.UNVERIFIED: WARNING,
    ClockStatus.SYNC_REQUIRED: WARNING,
    ClockStatus.FROZEN: WARNING,
    ClockStatus.RTC_CALIBRATED: GOOD,
    ClockStatus.RTC_UNCALIBRATED: WARNING,
}
FROZEN_BANNER: Final = (
    "AFFICHAGE FIGÉ À LA DERNIÈRE SYNCHRONISATION — aucune source de temps depuis le "
    "redémarrage du PC : temps écoulé inconnu, l'heure réelle est postérieure. Toutes les "
    "valeurs ci-dessous sont celles de cet instant ; les instants des prochains événements "
    "restent exacts. Reconnecter Internet ou brancher le récepteur GPS USB."
)
"""Banner of the frozen display (D-059)."""
HEMISPHERES: Final = {Hemisphere.NORTH: "Nord", Hemisphere.SOUTH: "Sud"}
_WAXING: Final = (LunarPhase.NEW_MOON, LunarPhase.FIRST_QUARTER)


Circle = tuple[float, float, float]
LOGO_OUTER: Final[Circle] = (33.0, 32.0, 21.0)
LOGO_INNER_RADIUS: Final = 26.0
LOGO_DOT: Final[Circle] = (41.0, 32.0, 4.2)
"""Logo C « Croissant et instant » (D-052), 64-unit square; same as tools/gen_icon.py."""


def logo_circles(size: float) -> tuple[Circle, Circle, Circle]:
    """Return (crescent outer disc, disc cut out of it, dot), scaled to ``size`` px.

    The cut-out disc passes through both horns of the outer one, its centre to
    the right; painting it in the background colour over the outer disc leaves
    the crescent.
    """
    scale = size / 64
    x, y, r = LOGO_OUTER
    inner_x = x + math.sqrt(LOGO_INNER_RADIUS**2 - r**2)
    dot_x, dot_y, dot_r = LOGO_DOT
    return (
        (x * scale, y * scale, r * scale),
        (inner_x * scale, y * scale, LOGO_INNER_RADIUS * scale),
        (dot_x * scale, dot_y * scale, dot_r * scale),
    )


class MainView(NamedTuple):
    """Every string and value of the main screen; ``masked`` hides time and astronomy.

    ``frozen`` (D-059): the values are those of the last synchronisation
    instant, shown frozen; the gnomon shadow, which needs the present, is hidden.
    ``time_certain`` (D-062): number of leading characters of
    ``time_main + time_ms`` that are certain; the others are shown dimmed.
    """

    masked: bool
    status: str
    status_colour: Colour
    time_main: str
    time_ms: str
    offset: str
    uncertainty: str
    source: str
    date: str
    day_line: str
    progress: float
    progress_text: str
    season_title: str
    season: str
    next_event: str
    event_instant: str
    event_in: str
    moon_phase: str
    moon_fraction_text: str
    moon_fraction: float
    moon_waxing: bool
    moon_age: str
    new_moon: str
    full_moon: str
    south: bool
    place: str
    notes: tuple[str, ...]
    frozen: bool = False
    time_certain: int = len(TIME_DIGIT_UNITS_NS)


def split_time(view: MainView) -> tuple[str, str, str, str]:
    """Return (certain HH:MM:SS, dimmed rest of it, certain .mmm, dimmed rest of it)."""
    main = min(view.time_certain, len(view.time_main))
    millis = max(0, view.time_certain - len(view.time_main))
    return (
        view.time_main[:main],
        view.time_main[main:],
        view.time_ms[:millis],
        view.time_ms[millis:],
    )


def short_datetime(tt_ns: int, offset_minutes: int) -> str:
    """Return ``21 déc. 2026 · 23:50:16`` in the display offset."""
    local = local_time(tt_ns_to_utc(tt_ns), offset_minutes)
    return (
        f"{local.day} {month_short(local.month - 1)} {local.year} · "
        f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}"
    )


def sync_age(age_ns: int | None) -> str:
    """Return `` · dernière synchro il y a 2 min`` (empty without synchronisation)."""
    if age_ns is None:
        return ""
    seconds = max(0, age_ns // NS_PER_S)
    if seconds < 60:
        age = f"{seconds} s"
    elif seconds < 7200:
        age = f"{seconds // 60} min"
    elif seconds < 172_800:
        age = f"{seconds // 3600} h"
    else:
        age = tr("{count} j").format(count=seconds // 86_400)
    return tr(" · dernière synchro il y a {age}").format(age=age)


def _degrees(value: float) -> str:
    return decimal(value, 3).replace("-", "−") + "°"


def place_line(settings: Settings) -> str:
    """Return the footer line naming the place and the display offset."""
    offset = format_offset(settings.utc_offset_minutes)
    if settings.latitude_deg is None or settings.longitude_deg is None:
        return tr(
            "Lieu : non renseigné (hémisphère Nord par défaut) · instants en {offset}"
        ).format(offset=offset)
    return tr("Lieu : {latitude} ; {longitude} · instants affichés en {offset}").format(
        latitude=_degrees(settings.latitude_deg),
        longitude=_degrees(settings.longitude_deg),
        offset=offset,
    )


def _notes(reading: ClockReading, settings: Settings, problem: str | None) -> tuple[str, ...]:
    notes: list[str] = []
    if settings.latitude_deg is None:
        notes.append(tr("Coordonnées non renseignées : hémisphère Nord par défaut (Réglages)."))
    if problem is not None:
        notes.append(tr("Réglages ignorés ({problem}).").format(problem=problem))
    if not reading.leap_table_valid:
        notes.append(
            tr("Table des secondes intercalaires expirée : mise à jour du logiciel requise.")
        )
    return tuple(notes)


def build_main_view(  # noqa: PLR0913, PLR0917 - one argument per independent source
    reading: ClockReading,
    astro: AstroState | None,
    settings: Settings,
    hemisphere: Hemisphere,
    servers: int = 0,
    problem: str | None = None,
    sync_age_ns: int | None = None,
    gps_port: str | None = None,
    extra_notes: tuple[str, ...] = (),
) -> MainView:
    """Build the main screen from one clock reading and the cached astronomical state.

    ``extra_notes`` are warnings from outside the clock (RTC module), shown first.
    """
    offset = settings.utc_offset_minutes
    status = tr(STATUSES[reading.status])
    colour = STATUS_COLOURS[reading.status]
    notes = extra_notes + _notes(reading, settings, problem)
    south = hemisphere is Hemisphere.SOUTH
    blank = MainView(
        True, status, colour, "--:--:--", ".---", format_offset(offset), "",
        tr("Aucune heure n'est affichée sans source vérifiée."),
        "", "", 0.0, "", "", "", "", "", "", "", "", 0.0, True, "", "", "", south,
        place_line(settings), notes,
    )  # fmt: skip
    if reading.utc is None or reading.tai_ns is None or reading.uncertainty_ns is None:
        return blank
    local = local_time(reading.utc, offset)
    progress = year_progress(reading.utc, offset)
    drift = tr("dérive mesurée") if reading.drift_measured else tr("dérive estimée")
    leap = tr("Année bissextile") if local.is_leap_year else tr("Année non bissextile")
    bound = format_uncertainty(reading.uncertainty_ns)
    if reading.doubtful:
        uncertainty = tr("Incertitude inconnue · l'heure retarde d'une durée inconnue")
        source = tr("Module RTC, arrêté pendant une durée inconnue (pile)")
        blank = blank._replace(notes=(tr(DOUBTFUL_NOTICE), *blank.notes))
    elif reading.frozen:
        uncertainty = tr("Instant figé {uncertainty} · temps écoulé : inconnu").format(
            uncertainty=bound
        )
        source = tr(
            "Dernière synchro : {instant} · aucune source de temps depuis le redémarrage du PC"
        ).format(instant=short_datetime(tai_ns_to_tt_ns(reading.tai_ns), offset))
    else:
        uncertainty = tr("Incertitude {uncertainty} ({drift})").format(
            uncertainty=bound, drift=drift
        )
        source = (
            tr("Module RTC + compteur monotone")
            if reading.rtc
            else tr("Dernière synchro conservée (lancement précédent)")
            if reading.restored
            else tr("GPS USB ({port}) + compteur monotone").format(port=gps_port)
            if gps_port is not None
            else tr("NTP ({count} sources) + compteur monotone").format(count=servers)
            if servers > 1
            else tr("NTP ({count} source) + compteur monotone").format(count=servers)
        ) + sync_age(sync_age_ns)
    view = blank._replace(
        masked=False,
        frozen=reading.frozen,
        time_certain=0 if reading.doubtful else certain_characters(reading.uncertainty_ns),
        time_main=f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}",
        time_ms=f".{local.nanosecond // 1_000_000:03d}",
        uncertainty=uncertainty,
        source=source,
        date=f"{weekday(local.weekday)} {local.day} {month(local.month - 1)} {local.year}",
        day_line=tr("Jour {day} / {total} · {leap}").format(
            day=local.day_of_year, total=local.days_in_year, leap=leap
        ),
        progress=progress,
        progress_text=f"{decimal(progress * 100)} %",
    )
    if astro is None:
        return view
    tt_ns = tai_ns_to_tt_ns(reading.tai_ns)
    event_season = tr(SEASONS[season_starting_at(astro.next_event, astro.hemisphere)]).lower()
    season_title = (
        tr("Saison à l'instant figé (hémisphère {hemisphere})")
        if reading.frozen
        else tr("Saison actuelle (hémisphère {hemisphere})")
    )
    at_frozen = tr(" à l'instant figé") if reading.frozen else ""
    days = tr("{count} jours")
    return view._replace(
        season_title=season_title.format(hemisphere=tr(HEMISPHERES[astro.hemisphere])),
        season=tr(SEASONS[astro.current_season]),
        next_event=tr("{event} (début : {season})").format(
            event=tr(SOLAR_EVENTS[astro.next_event]), season=event_season
        ),
        event_instant=short_datetime(astro.next_event_tt_ns, offset),
        event_in=days.format(count=decimal((astro.next_event_tt_ns - tt_ns) / NS_PER_DAY))
        + at_frozen,
        moon_phase=tr(PHASES[phase_name(astro, tt_ns)]),
        moon_fraction_text=f"{decimal(astro.illuminated_fraction * 100)} %",
        moon_fraction=astro.illuminated_fraction,
        moon_waxing=astro.previous_phase in _WAXING,
        moon_age=days.format(count=decimal((tt_ns - astro.previous_new_moon_tt_ns) / NS_PER_DAY))
        + at_frozen,
        new_moon=short_datetime(astro.next_new_moon_tt_ns, offset),
        full_moon=short_datetime(astro.next_full_moon_tt_ns, offset),
    )


def moon_segments(
    fraction: float, waxing: bool, south: bool, centre: float, radius: float
) -> list[tuple[float, float, float, float]]:
    """Return horizontal segments (x1, y, x2, y) filling the lit part of the Moon disc.

    The lit limb is a half circle; the terminator is a half ellipse of
    semi-axis ``radius * (1 - 2 * fraction)``, so the lit area is exactly
    ``fraction`` of the disc. Seen from the northern hemisphere a waxing Moon
    is lit on the right; the image is mirrored in the southern hemisphere.
    """
    side = 1.0 if waxing != south else -1.0
    fraction = min(1.0, max(0.0, fraction))
    segments = []
    rows = max(1, math.ceil(2 * radius))
    for row in range(rows):
        y = -radius + (row + 0.5) * 2 * radius / rows
        half = math.sqrt(max(0.0, radius * radius - y * y))
        limb = centre + side * half
        terminator = centre + side * half * (1 - 2 * fraction)
        if abs(limb - terminator) >= 0.05:
            segments.append((terminator, centre + y, limb, centre + y))
    return segments


def offset_choices() -> list[tuple[int, str]]:
    """Return every allowed offset (−12:00 to +14:00 by 15 min) with its label."""
    return [
        (minutes, format_offset(minutes))
        for minutes in range(MIN_OFFSET_MINUTES, MAX_OFFSET_MINUTES + 1, OFFSET_STEP_MINUTES)
    ]


_DMS = re.compile(
    r"^\s*([NSEWO])?\s*(\d+(?:[.,]\d+)?)\s*(?:°|\s)\s*(?:(\d+(?:[.,]\d+)?)\s*(?:['′]|\s)\s*)?"
    r"(?:(\d+(?:[.,]\d+)?)\s*(?:[\"″]|'')?\s*)?([NSEWO])?\s*$",
    re.IGNORECASE,
)


def parse_angle(text: str, label: str, limit: float, letters: str, negative: str) -> float:
    """Parse decimal degrees or DMS (``16°50′00″ S``); return decimal degrees.

    Args:
        text: User entry. Decimal comma and the minus sign ``−`` are accepted.
        label: Field name for error messages (``Latitude``).
        limit: Absolute bound (90 or 180).
        letters: Hemisphere letters allowed (``NS`` or ``EWO``; O = ouest).
        negative: Letters meaning a negative value (``S`` or ``WO``).

    Raises:
        ValueError: With a message in the interface language if the entry is invalid
            or out of bounds.
    """
    cleaned = text.strip().replace("−", "-").replace(",", ".")
    label = tr(label)
    if not cleaned:
        raise ValueError(tr("{label} : valeur requise.").format(label=label))
    try:
        value = float(cleaned)
    except ValueError:
        value = _parse_dms(cleaned, label, letters, negative)
    if not math.isfinite(value) or abs(value) > limit:
        raise ValueError(
            tr("{label} : hors bornes (−{bound} à {bound}).").format(
                label=label, bound=f"{limit:g}"
            )
        )
    return value


def _parse_dms(text: str, label: str, letters: str, negative: str) -> float:
    match = _DMS.match(text)
    if match is None or (match.group(1) and match.group(5)):
        raise ValueError(
            tr("{label} : format non reconnu (ex. -16.83333 ou 16°50′00″ S).").format(label=label)
        )
    degrees, minutes, seconds = (float(part) if part else 0.0 for part in match.group(2, 3, 4))
    if minutes >= 60 or seconds >= 60:
        raise ValueError(
            tr("{label} : minutes et secondes doivent être inférieures à 60.").format(label=label)
        )
    letter = (match.group(1) or match.group(5) or "").upper()
    if letter and letter not in letters:
        raise ValueError(
            tr("{label} : lettre {letter} invalide (attendu : {expected}).").format(
                label=label, letter=letter, expected="/".join(letters)
            )
        )
    sign = -1.0 if letter and letter in negative else 1.0
    return sign * (degrees + minutes / 60 + seconds / 3600)


def details_viewport_height(
    base: int, opened: bool, content_bottom: float, frame: float, limit: int
) -> int:
    """Return the window height that shows the whole content without scrolling.

    Args:
        base: Height the window must keep at least (the one the user or the previous
            call gave it).
        opened: False restores ``base`` (details closed again).
        content_bottom: Bottom of the last item shown, in client coordinates.
        frame: Title bar and borders plus the bottom margin, px.
        limit: Height of the screen work area, px.
    """
    if not opened:
        return base
    return min(limit, max(base, math.ceil(content_bottom + frame)))


def centred_position(area: tuple[int, int, int, int], size: tuple[int, int]) -> tuple[int, int]:
    """Return the top-left corner that centres a window of ``size`` in the work area.

    Args:
        area: Work area of the screen (left, top, width, height), px.
        size: Outer size of the window (width, height), px.

    A window larger than the area is aligned on its top-left corner, so that the title bar
    stays reachable.
    """
    left, top, width, height = area
    return left + max(0, (width - size[0]) // 2), top + max(0, (height - size[1]) // 2)


def kept_on_screen(top: int, height: int, area_top: int, area_height: int) -> int:
    """Return the vertical position that keeps a window of ``height`` inside the work area."""
    return max(area_top, min(top, area_top + area_height - height))


# Gnomon shadow (panel A, D-056) -----------------------------------------------------------------

ROSE_SIZE: Final = 240
ROSE_UNIT: Final = 64.0
"""Pixels for a shadow as long as the stick (ring ×1)."""
ROSE_RINGS: Final = (0.5, 1.0, 1.5)
ROSE_SUN_RADIUS: Final = 104.0
"""Distance of the Sun marker from the stick (outside the rings)."""


class ShadowView(NamedTuple):
    """Strings and geometry of the « Ombre du gnomon » panel.

    ``shadow_end`` is None when there is no shadow (no place, Sun down);
    ``sun_point`` is None without a place.
    """

    message: str
    direction: str
    compass: str
    length: str
    example: str
    sun: str
    shadow_end: tuple[float, float] | None
    sun_point: tuple[float, float] | None


def compass_point(azimuth_deg: float) -> str:
    """Return the 16-point name of an azimuth counted from north, clockwise."""
    return compass(round((azimuth_deg % 360.0) / 22.5) % 16)


def rose_point(azimuth_deg: float, distance: float, centre: float) -> tuple[float, float]:
    """Return the drawing point at ``distance`` px from the centre towards ``azimuth_deg``.

    North is up, east to the right (map seen from above).
    """
    angle = math.radians(azimuth_deg)
    return centre + distance * math.sin(angle), centre - distance * math.cos(angle)


def _length(ratio: float) -> str:
    centimetres = ratio * 100
    if centimetres < 1000:
        return f"{centimetres:.0f} cm"
    return f"{decimal(centimetres / 100)} m"


def shadow_view(position: SunPosition | None) -> ShadowView:
    """Build the panel from the Sun seen from the place (None: coordinates missing)."""
    centre = ROSE_SIZE / 2
    if position is None:
        return ShadowView(
            tr("Renseigner les coordonnées (Réglages) pour calculer l'ombre."),
            "", "", "", "", "", None, None,
        )  # fmt: skip
    sun = tr("azimut {azimuth}° · hauteur {altitude}°").format(
        azimuth=decimal(position.azimuth_deg),
        altitude=decimal(position.altitude_deg).replace("-", "−"),
    )
    sun_point = rose_point(position.azimuth_deg, ROSE_SUN_RADIUS, centre)
    ratio = position.shadow_ratio
    if ratio is None:
        return ShadowView(
            tr("Soleil sous l'horizon : pas d'ombre."), "", "", "", "", sun, None, sun_point
        )
    limit = ROSE_RINGS[-1]
    drawn = min(ratio, limit) * ROSE_UNIT
    beyond = tr(" (hors échelle)") if ratio > limit else ""
    return ShadowView(
        "",
        f"{decimal(position.shadow_azimuth_deg)}°",
        compass_point(position.shadow_azimuth_deg),
        tr("{ratio} × hauteur").format(ratio=decimal(ratio, 2)) + beyond,
        tr("{length} pour un poteau de 1 m").format(length=_length(ratio)),
        sun,
        rose_point(position.shadow_azimuth_deg, drawn, centre),
        sun_point,
    )


# Solar estimate (dialog B, D-056) ---------------------------------------------------------------

_LENGTH = re.compile(r"^([0-9]+(?:[.,][0-9]*)?)\s*(mm|cm|m)?$", re.IGNORECASE)
_UNIT_CM: Final = {"mm": 0.1, "cm": 1.0, "m": 100.0}
_DATE_DMY = re.compile(r"^([0-9]{1,2})[/.-]([0-9]{1,2})[/.-]([0-9]{4})$")
_DATE_ISO = re.compile(r"^([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})$")
ESTIMATE_YEARS: Final = (1972, 2100)
WIDE_ESTIMATE_NS: Final = 10 * 60 * NS_PER_S
"""Above this uncertainty, advise measuring farther from solar noon."""


class EstimateView(NamedTuple):
    """Result lines of the solar estimate dialog."""

    time: str
    margin: str
    detail: str


def parse_length(text: str, label: str, allow_zero: bool = False) -> float:
    """Parse ``76``, ``76 cm``, ``0,76 m`` or ``760 mm``; return centimetres.

    Raises:
        ValueError: With a message in the interface language if the entry is invalid.
    """
    match = _LENGTH.match(text.strip())
    label = tr(label)
    if match is None:
        raise ValueError(
            tr("{label} : format non reconnu (ex. 76 cm ou 0,76 m).").format(label=label)
        )
    value = float(match.group(1).replace(",", ".")) * _UNIT_CM[(match.group(2) or "cm").lower()]
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(tr("{label} : doit être supérieure à 0.").format(label=label))
    return value


def parse_local_date(text: str) -> int:
    """Parse ``10/10/2026`` (or ``2026-10-10``); return the day number.

    Raises:
        ValueError: With a message in the interface language if the date is invalid
            or out of range.
    """
    cleaned = text.strip()
    dmy, iso = _DATE_DMY.match(cleaned), _DATE_ISO.match(cleaned)
    if dmy is not None:
        day, month_number, year = (int(part) for part in dmy.groups())
    elif iso is not None:
        year, month_number, day = (int(part) for part in iso.groups())
    else:
        raise ValueError(tr("Date : format non reconnu (JJ/MM/AAAA)."))
    if not ESTIMATE_YEARS[0] <= year <= ESTIMATE_YEARS[1]:
        raise ValueError(
            tr("Date : année hors bornes ({first} à {last}).").format(
                first=ESTIMATE_YEARS[0], last=ESTIMATE_YEARS[1]
            )
        )
    if not 1 <= month_number <= 12:
        raise ValueError(tr("Date : mois invalide."))
    try:
        return days_from_civil(year, month_number, day)
    except ValueError:
        raise ValueError(tr("Date : jour invalide.")) from None


def _hour_minute(tt_ns: int, offset_minutes: int) -> str:
    local = local_time(tt_ns_to_utc(tt_ns + 30 * NS_PER_S), offset_minutes)
    return f"{local.hour:02d}:{local.minute:02d}"


def estimate_view(estimate: SolarEstimate, ratio: float, offset_minutes: int) -> EstimateView:
    """Format an estimate: time to the minute, margin rounded up, solar noon."""
    minutes = max(1, math.ceil(estimate.uncertainty_ns / (60 * NS_PER_S)))
    altitude = math.degrees(math.atan(1.0 / ratio))
    detail = tr("Hauteur du Soleil {altitude}° · midi solaire {noon}").format(
        altitude=decimal(altitude),
        noon=_hour_minute(estimate.solar_noon_tt_ns, offset_minutes),
    )
    if estimate.uncertainty_ns > WIDE_ESTIMATE_NS:
        detail += tr(" · près de midi l'ombre change peu : mesurer plus loin de midi.")
    return EstimateView(
        f"≈ {_hour_minute(estimate.tt_ns, offset_minutes)}",
        f"± {minutes} min · {format_offset(offset_minutes)}",
        detail
        + "\n"
        + tr("Marge due à la mesure seule (poteau vertical et sol horizontal supposés)."),
    )


def solar_estimate(  # noqa: PLR0913, PLR0917 - one argument per form field
    date_text: str,
    height_text: str,
    shadow_text: str,
    precision_text: str,
    morning: bool,
    settings: Settings,
) -> EstimateView:
    """Run the estimate from the dialog entries; never touches the clock (D-006).

    Raises:
        ValueError: With a message in the interface language if an entry is invalid or
            no such shadow exists.
    """
    if settings.latitude_deg is None or settings.longitude_deg is None:
        raise ValueError(tr("Renseigner d'abord les coordonnées du lieu (Réglages)."))
    days = parse_local_date(date_text)
    height = parse_length(height_text, "Hauteur du poteau")
    shadow = parse_length(shadow_text, "Longueur de l'ombre")
    precision = parse_length(precision_text, "Précision", allow_zero=True)
    ratio = shadow / height
    ratio_uncertainty = precision / height * (1.0 + ratio)
    estimate = estimate_from_shadow(
        days,
        settings.utc_offset_minutes,
        settings.latitude_deg,
        settings.longitude_deg,
        ratio,
        ratio_uncertainty,
        morning,
    )
    if estimate is None:
        raise ValueError(
            tr(
                "Aucune ombre de cette longueur le matin à cette date : vérifier le côté, "
                "la date et les mesures."
            )
            if morning
            else tr(
                "Aucune ombre de cette longueur l'après-midi à cette date : vérifier le côté, "
                "la date et les mesures."
            )
        )
    return estimate_view(estimate, ratio, settings.utc_offset_minutes)
