"""The committed icon and logo master are exactly what tools/gen_icon.py produces."""

import importlib.util
import struct
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gen_icon", ROOT / "tools" / "gen_icon.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_files_are_generated() -> None:
    generator = _module()
    icon, vector = generator.build()
    assert generator.ICO_PATH.read_bytes() == icon
    assert generator.SVG_PATH.read_text(encoding="utf-8") == vector


def test_icon_directory() -> None:
    generator = _module()
    data = generator.ICO_PATH.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind, count) == (0, 1, len(generator.SIZES))
    sides = [data[6 + 16 * i] or 256 for i in range(count)]
    assert sides == list(generator.SIZES)
    first_offset = struct.unpack_from("<I", data, 6 + 12)[0]
    assert data[first_offset : first_offset + 8] == b"\x89PNG\r\n\x1a\n"


def test_variants_and_colours() -> None:
    generator = _module()
    assert generator.mark_for(16) is generator.SMALL
    assert generator.mark_for(32) is generator.MEDIUM
    assert generator.mark_for(256) is generator.MAIN
    mark = generator.MAIN
    assert generator.colour_at(0.2, 0.2, mark) == generator.TRANSPARENT  # rounded corner
    assert generator.colour_at(41, 32, mark) == generator.LIGHT  # dot
    assert generator.colour_at(14, 32, mark) == generator.ACCENT  # crescent, left
    assert generator.colour_at(52, 32, mark) == generator.TILE
