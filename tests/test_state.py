"""Tests of celestia.timesource.state (signed settings file, Q-007)."""

import json
import math
from pathlib import Path

import pytest

from celestia.timesource import state
from celestia.timesource.state import (
    STATE_FILE_NAME,
    Settings,
    StateError,
    deserialise,
    load,
    save,
    serialise,
    state_path,
    validate,
)

SAINTE_MARIE = Settings(-17.1, 49.85, 180)


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILE_NAME
    save(path, SAINTE_MARIE)
    result = load(path)
    assert result.settings == SAINTE_MARIE
    assert result.problem is None
    assert json.loads(path.read_text())["content"]["latitude_deg"] == -17.1  # readable JSON


def test_missing_file_gives_defaults(tmp_path: Path) -> None:
    result = load(tmp_path / STATE_FILE_NAME)
    assert result.settings == Settings()
    assert result.problem is None


def test_modified_file_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILE_NAME
    save(path, SAINTE_MARIE)
    path.write_text(path.read_text().replace("180", "240"))
    result = load(path)
    assert result.settings == Settings()
    assert result.problem is not None
    assert "signature mismatch" in result.problem


@pytest.mark.parametrize("text", ["", "{", "[]", '{"content": 1, "hmac": "x"}', '{"hmac": "x"}'])
def test_unreadable(text: str) -> None:
    with pytest.raises(StateError, match="unreadable"):
        deserialise(text)


def _signed(content: dict[str, object]) -> str:
    return json.dumps({"content": content, "hmac": state._signature(content)})


def _content(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {
        "version": 1,
        "latitude_deg": 1,
        "longitude_deg": 2,
        "utc_offset_minutes": 0,
    }
    return {**base, **changes}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ({"version": 3}, "unknown state version"),
        ({"version": 1, "latitude_deg": None}, "missing field"),
        (_content(utc_offset_minutes="x"), "integer"),
        (_content(latitude_deg=True), "numbers"),
        (_content(latitude_deg=91), "latitude"),
        (_content(longitude_deg=181), "longitude"),
        (_content(utc_offset_minutes=7), "offset"),
        (_content(version=2, language="de"), "unknown language"),
        (_content(version=2, language=3), "language must be a string"),
    ],
)
def test_invalid_signed_content(content: dict[str, object], message: str) -> None:
    with pytest.raises(StateError, match=message):
        deserialise(_signed(content))


@pytest.mark.parametrize(
    "settings",
    [
        Settings(1.0, None, 0),
        Settings(math.nan, 0.0, 0),
        Settings(0.0, -180.1, 0),
        Settings(utc_offset_minutes=-735),
        Settings(language="de"),
    ],
)
def test_validate_rejects(settings: Settings) -> None:
    with pytest.raises(StateError):
        validate(settings)
    with pytest.raises(StateError):
        serialise(settings)


def test_location_portable_then_fallback(tmp_path: Path) -> None:
    portable, fallback = tmp_path / "exe", tmp_path / "local"
    assert state_path((portable, fallback)) == portable / STATE_FILE_NAME
    blocked = tmp_path / "file-not-dir"
    blocked.write_text("")
    assert state_path((blocked, fallback)) == fallback / STATE_FILE_NAME


def test_no_time_stored() -> None:
    content = json.loads(serialise(SAINTE_MARIE))["content"]
    assert set(content) == {
        "version",
        "latitude_deg",
        "longitude_deg",
        "utc_offset_minutes",
        "language",
    }


def test_version_1_file_still_read() -> None:
    assert deserialise(_signed(_content())) == Settings(1, 2, 0, None)


def test_language_round_trip() -> None:
    settings = SAINTE_MARIE._replace(language="en")
    assert deserialise(serialise(settings)) == settings


def test_fallback_directory_follows_the_platform(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData"))
    assert state.default_directories()[1] == tmp_path / "AppData" / "CELESTIA"
    monkeypatch.delenv("LOCALAPPDATA")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert state.default_directories()[1] == tmp_path / "xdg" / "celestia"
    monkeypatch.delenv("XDG_DATA_HOME")
    assert state.default_directories()[1] == Path.home() / ".local" / "share" / "celestia"


def test_default_directories(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(tmp_path / "dist" / "celestia.exe"))
    portable, fallback = state.default_directories()
    assert portable == (tmp_path / "dist").resolve()
    assert fallback == tmp_path / "CELESTIA"
    monkeypatch.delenv("LOCALAPPDATA")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr("sys.frozen", False)
    portable, fallback = state.default_directories()
    assert portable == Path.cwd()
    assert fallback.parts[-3:] == (".local", "share", "celestia")
