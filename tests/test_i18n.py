"""Tests of celestia.app.i18n: every French display string has its English text (D-061)."""

import ast
import locale
import string
from pathlib import Path

import pytest

from celestia.app import console, display, gui, gui_view, i18n
from celestia.app.i18n import (
    LANGUAGE_NAMES,
    Language,
    apply_language,
    compass,
    current_language,
    decimal,
    language_from_code,
    language_from_locale,
    month,
    month_short,
    set_language,
    tr,
    weekday,
)
from celestia.app.i18n_en import ENGLISH

SRC = Path(__file__).resolve().parents[1] / "src" / "celestia"
FORM_LABELS = ("Latitude", "Longitude", "Hauteur du poteau", "Longueur de l'ombre", "Précision")
"""Field names given to the parsers of gui_view, translated there."""


def _literal_keys() -> set[str]:
    """French strings written as ``tr("...")`` anywhere in the application."""
    keys: set[str] = set()
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "tr"
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                keys.add(node.args[0].value)
    return keys


def _table_keys() -> set[str]:
    """French strings kept in tables and translated where they are used."""
    tables = [
        display.SEASONS.values(),
        display.SOLAR_EVENTS.values(),
        display.PHASES.values(),
        display.STATUSES.values(),
        [display.FROZEN_NOTICE, display.DOUBTFUL_NOTICE, gui_view.FROZEN_BANNER],
        [gui.WINDOW_TITLE],
        gui_view.HEMISPHERES.values(),
        [text for _, text in console._REASONS],
        console._RTC_EVENTS.values(),
        gui._SIDES,
        FORM_LABELS,
    ]
    return {value for table in tables for value in table}


def _placeholders(text: str) -> list[str]:
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


def test_every_string_has_an_english_text() -> None:
    keys = _literal_keys() | _table_keys()
    assert len(keys) > 200
    assert sorted(keys - set(ENGLISH)) == []
    assert sorted(set(ENGLISH) - keys) == []  # no stale entry


def test_placeholders_are_the_same_in_both_languages() -> None:
    different = [key for key, text in ENGLISH.items() if _placeholders(key) != _placeholders(text)]
    assert different == []


def test_tr_and_formats_follow_the_language() -> None:
    assert current_language() is Language.FR
    assert tr("Réglages") == "Réglages"
    assert (decimal(12.345), decimal(0.5, 2), decimal(3.0, 0)) == ("12,3", "0,50", "3")
    assert (weekday(0), weekday(6), month(0), month(11)) == (
        "Dimanche",
        "Samedi",
        "janvier",
        "décembre",
    )
    assert (month_short(2), month_short(11), compass(12), compass(9)) == (
        "mars",
        "déc.",
        "O",
        "SSO",
    )
    set_language(Language.EN)
    assert tr("Réglages") == "Settings"
    assert tr("texte sans traduction") == "texte sans traduction"
    assert (decimal(12.345), decimal(0.5, 2)) == ("12.3", "0.50")
    assert (weekday(0), weekday(6), month(0), month(11)) == (
        "Sunday",
        "Saturday",
        "January",
        "December",
    )
    assert (month_short(2), month_short(11), compass(12), compass(9)) == ("Mar", "Dec", "W", "SSW")


def test_language_codes_and_locales() -> None:
    assert language_from_code("fr") is Language.FR
    assert language_from_code("en") is Language.EN
    assert language_from_code("de") is None
    assert language_from_code(None) is None
    assert language_from_locale("fr_FR") is Language.FR
    assert language_from_locale("French_France") is Language.FR
    assert language_from_locale("fr_CA.UTF-8") is Language.FR
    assert language_from_locale("en_US") is Language.EN
    assert language_from_locale("de_DE") is Language.EN
    assert language_from_locale(None) is Language.EN
    assert set(LANGUAGE_NAMES) == set(Language)


def test_apply_language(monkeypatch: pytest.MonkeyPatch) -> None:
    assert apply_language("en") is Language.EN
    assert current_language() is Language.EN
    assert apply_language(None) is Language.FR  # system language (French in the tests)
    monkeypatch.undo()
    monkeypatch.setattr(locale, "getlocale", lambda: ("en_GB", "UTF-8"))
    assert i18n.system_language() is Language.EN
    assert apply_language(None) is Language.EN
    monkeypatch.setattr(locale, "getlocale", lambda: ("French_France", "1252"))
    assert apply_language("xx") is Language.FR  # unknown code: system language
