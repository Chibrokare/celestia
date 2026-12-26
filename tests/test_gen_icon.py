"""The committed icon and logo master are exactly what tools/gen_icon.py produces."""

import importlib.util
import struct
import zlib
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


def _images(icon: bytes) -> list[tuple[bytes, bytes]]:
    """Return (directory entry without size and offset, image) for each image of an ICO.

    PNG images are returned decompressed (header chunk + pixel rows): two zlib
    implementations compress the same pixels into different bytes.
    """
    count = struct.unpack_from("<H", icon, 4)[0]
    images = []
    for index in range(count):
        entry = icon[6 + 16 * index : 6 + 16 * (index + 1)]
        size, offset = struct.unpack_from("<II", entry, 8)
        data = icon[offset : offset + size]
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            position, header, compressed = 8, b"", b""
            while position < len(data):
                length, kind = struct.unpack_from(">I4s", data, position)
                body = data[position + 8 : position + 8 + length]
                header += body if kind == b"IHDR" else b""
                compressed += body if kind == b"IDAT" else b""
                position += 12 + length
            data = header + zlib.decompress(compressed)
        images.append((entry[:8], data))
    return images


def test_committed_files_are_generated() -> None:
    generator = _module()
    icon, vector = generator.build()
    assert _images(generator.ICO_PATH.read_bytes()) == _images(icon)
    assert generator.SVG_PATH.read_text(encoding="utf-8") == vector


def test_icon_directory() -> None:
    generator = _module()
    data = generator.ICO_PATH.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data)
    assert (reserved, kind, count) == (0, 1, len(generator.SIZES))
    sides = [data[6 + 16 * i] or 256 for i in range(count)]
    assert sides == list(generator.SIZES)
    offsets = [struct.unpack_from("<I", data, 6 + 16 * i + 12)[0] for i in range(count)]
    # Classic bitmaps below 256 px (40-byte header, height doubled, 32 bits), PNG at 256.
    for side, offset in zip(sides[:-1], offsets[:-1], strict=True):
        size, width, height, _, bits = struct.unpack_from("<IiiHH", data, offset)
        assert (size, width, height, bits) == (40, side, 2 * side, 32)
    assert data[offsets[-1] : offsets[-1] + 8] == b"\x89PNG\r\n\x1a\n"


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
