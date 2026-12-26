"""Shared fixtures."""

from collections.abc import Iterator

import pytest

from celestia.app import i18n
from celestia.app.i18n import Language, set_language


@pytest.fixture(autouse=True)
def _french_interface(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Every test starts in French (the source language), whatever the machine's locale."""
    monkeypatch.setattr(i18n, "system_language", lambda: Language.FR)
    set_language(Language.FR)
    yield
    set_language(Language.FR)
