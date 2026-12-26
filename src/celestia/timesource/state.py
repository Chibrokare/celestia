r"""Persisted settings: coordinates, UTC offset and language, signed with HMAC (Q-007, D-042).

* Location: next to the executable (portable); fallback to
  ``%LOCALAPPDATA%\CELESTIA`` (Windows) or ``$XDG_DATA_HOME/celestia``
  (Linux, default ``~/.local/share/celestia``) when that folder is not writable.
* Format: UTF-8 JSON, readable, with an HMAC-SHA256 signature over the
  canonical serialisation of the content. A file whose signature does not
  match, or whose content is invalid, is ignored and reported: the
  protection detects modifications, it is not a secret (the key ships with
  the free software).
* No time is ever stored: a stored time could be edited (D-006).
"""

import hashlib
import hmac
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Final, NamedTuple

from celestia.calendar.year import validate_offset

STATE_FILE_NAME: Final = "celestia-state.json"
STATE_VERSION: Final = 2
"""Version written. Version 1 files (no ``language`` field) are still read."""
_READABLE_VERSIONS: Final = (1, 2)
LANGUAGES: Final = ("fr", "en")
"""Interface languages that can be stored (D-061)."""
_HMAC_KEY: Final = hashlib.sha256(b"CELESTIA state file v1").digest()
_MIN_LATITUDE: Final = -90.0
_MAX_LATITUDE: Final = 90.0
_MIN_LONGITUDE: Final = -180.0
_MAX_LONGITUDE: Final = 180.0


class StateError(ValueError):
    """Raised for an invalid setting."""


class Settings(NamedTuple):
    """User settings (CONTEXT.md §5). Coordinates are None until entered.

    ``language`` is None until the user chooses one: the interface then follows
    the language of the operating system (D-061).
    """

    latitude_deg: float | None = None
    longitude_deg: float | None = None
    utc_offset_minutes: int = 0
    language: str | None = None


class LoadResult(NamedTuple):
    """Settings read from disk; ``problem`` explains why defaults were used."""

    settings: Settings
    path: Path
    problem: str | None


def validate(settings: Settings) -> Settings:
    """Return ``settings`` if every field is valid (CONTEXT.md §5.1, §5.2).

    Raises:
        StateError: If a coordinate is missing alone, not finite or out of range,
            or if the offset is invalid.
    """
    latitude, longitude = settings.latitude_deg, settings.longitude_deg
    if (latitude is None) != (longitude is None):
        raise StateError("latitude and longitude must be given together")
    if latitude is not None and not _MIN_LATITUDE <= latitude <= _MAX_LATITUDE:
        raise StateError(f"latitude out of range: {latitude}")
    if longitude is not None and not _MIN_LONGITUDE <= longitude <= _MAX_LONGITUDE:
        raise StateError(f"longitude out of range: {longitude}")
    if settings.language is not None and settings.language not in LANGUAGES:
        raise StateError(f"unknown language: {settings.language!r}")
    try:
        validate_offset(settings.utc_offset_minutes)
    except ValueError as error:
        raise StateError(str(error)) from error
    return settings


def _canonical(content: dict[str, Any]) -> bytes:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def _signature(content: dict[str, Any]) -> str:
    return hmac.new(_HMAC_KEY, _canonical(content), hashlib.sha256).hexdigest()


def serialise(settings: Settings) -> str:
    """Return the signed JSON text of ``settings``."""
    content: dict[str, Any] = {"version": STATE_VERSION, **validate(settings)._asdict()}
    return json.dumps({"content": content, "hmac": _signature(content)}, indent=2) + "\n"


def deserialise(text: str) -> Settings:
    """Return the settings of a signed JSON text.

    Raises:
        StateError: If the text is not valid JSON, the signature does not
            match, the version is unknown or a value is invalid.
    """
    try:
        document = json.loads(text)
        content = document["content"]
        signature = document["hmac"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise StateError("unreadable state file") from error
    if not isinstance(content, dict) or not isinstance(signature, str):
        raise StateError("unreadable state file")
    if not hmac.compare_digest(_signature(content), signature):
        raise StateError("signature mismatch: state file modified")
    if content.get("version") not in _READABLE_VERSIONS:
        raise StateError(f"unknown state version {content.get('version')!r}")
    try:
        settings = Settings(
            content["latitude_deg"],
            content["longitude_deg"],
            content["utc_offset_minutes"],
            content.get("language"),
        )
    except KeyError as error:
        raise StateError(f"missing field {error}") from error
    if settings.language is not None and not isinstance(settings.language, str):
        raise StateError("language must be a string")
    if isinstance(settings.utc_offset_minutes, bool) or not isinstance(
        settings.utc_offset_minutes, int
    ):
        raise StateError("utc_offset_minutes must be an integer")
    for value in (settings.latitude_deg, settings.longitude_deg):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int | float)):
            raise StateError("coordinates must be numbers")
    return validate(settings)


def _is_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory):
            pass
    except OSError:
        return False
    return True


def default_directories() -> tuple[Path, Path]:
    """Return (portable directory, fallback directory) for the state file (Q-007)."""
    portable = (
        Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
    )
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return portable, Path(local) / "CELESTIA"
    data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return portable, base / "celestia"


def state_path(directories: tuple[Path, Path] | None = None) -> Path:
    """Return the state file path: portable directory if writable, else the fallback."""
    portable, fallback = default_directories() if directories is None else directories
    if (portable / STATE_FILE_NAME).exists() or _is_writable(portable):
        return portable / STATE_FILE_NAME
    return fallback / STATE_FILE_NAME


def load(path: Path) -> LoadResult:
    """Read settings from ``path``; defaults are returned with the reason on any problem."""
    if not path.exists():
        return LoadResult(Settings(), path, None)
    try:
        return LoadResult(deserialise(path.read_text(encoding="utf-8")), path, None)
    except (OSError, UnicodeDecodeError, StateError) as error:
        return LoadResult(Settings(), path, str(error))


def save(path: Path, settings: Settings) -> None:
    """Write ``settings`` atomically (temporary file, then replace).

    Raises:
        StateError: If a value is invalid.
        OSError: If the file cannot be written.
    """
    text = serialise(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(text)
        temporary = Path(handle.name)
    temporary.replace(path)
