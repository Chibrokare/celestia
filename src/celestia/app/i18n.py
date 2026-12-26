"""Interface language: French (source) and English (D-061).

Every display string is written in French in the code and passed through
:func:`tr`; the English text comes from :data:`celestia.app.i18n_en.ENGLISH`.
Tables whose French entries collide between contexts (``mars`` is both the
full and the short month name) have their own accessors.

The language is a process-wide setting (like ``gettext``): it is chosen once
at start-up from the signed state file, or from the language of the operating
system when the user has not chosen, and changed only by the settings dialog.
It never affects the time reference.
"""

import locale
from enum import Enum
from typing import Final

from celestia.app.i18n_en import ENGLISH


class Language(Enum):
    """Interface languages; the value is stored in the state file."""

    FR = "fr"
    EN = "en"


_WEEKDAYS: Final = {
    Language.FR: ("Dimanche", "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi"),
    Language.EN: ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"),
}
_MONTHS: Final = {
    Language.FR: ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                  "septembre", "octobre", "novembre", "décembre"),
    Language.EN: ("January", "February", "March", "April", "May", "June", "July", "August",
                  "September", "October", "November", "December"),
}  # fmt: skip
_MONTHS_SHORT: Final = {
    Language.FR: ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
                  "sept.", "oct.", "nov.", "déc."),
    Language.EN: ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug",
                  "Sep", "Oct", "Nov", "Dec"),
}  # fmt: skip
_COMPASS: Final = {
    Language.FR: ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"),
    Language.EN: ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"),
}  # fmt: skip

_current: Language = Language.FR


def set_language(language: Language) -> None:
    """Choose the interface language for the whole process."""
    global _current  # noqa: PLW0603 - process-wide setting, see module docstring
    _current = language


def current_language() -> Language:
    """Return the interface language."""
    return _current


def tr(text: str) -> str:
    """Return ``text`` (French source) in the interface language.

    A French string without English entry is returned unchanged; the test
    suite checks that none is missing.
    """
    if _current is Language.FR:
        return text
    return ENGLISH.get(text, text)


def decimal(value: float, digits: int = 1) -> str:
    """Format a number with the decimal separator of the language (comma in French)."""
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if _current is Language.FR else text


def weekday(index: int) -> str:
    """Return the name of a weekday, 0 = Sunday."""
    return _WEEKDAYS[_current][index]


def month(index: int) -> str:
    """Return the full name of a month, 0 = January."""
    return _MONTHS[_current][index]


def month_short(index: int) -> str:
    """Return the abbreviated name of a month, 0 = January."""
    return _MONTHS_SHORT[_current][index]


def compass(index: int) -> str:
    """Return a point of the 16-point compass rose, 0 = north, clockwise."""
    return _COMPASS[_current][index]


def language_from_code(code: str | None) -> Language | None:
    """Return the language of a stored code (``fr``, ``en``), or None if unknown."""
    for language in Language:
        if language.value == code:
            return language
    return None


def language_from_locale(locale_name: str | None) -> Language:
    """Return French for a French system locale (``fr_FR``, ``French_France``), else English."""
    name = (locale_name or "").lower()
    return Language.FR if name.startswith(("fr", "french")) else Language.EN


def system_language() -> Language:
    """Return the language of the operating system (French, else English).

    Reads only the locale name of the C runtime; never a clock or a time zone.
    """
    return language_from_locale(locale.getlocale()[0])


def apply_language(code: str | None) -> Language:
    """Set the interface language from a stored code, or from the system when unset."""
    language = language_from_code(code) or system_language()
    set_language(language)
    return language


LANGUAGE_NAMES: Final = {Language.FR: "Français", Language.EN: "English"}
"""Names shown in the settings dialog, each in its own language."""
