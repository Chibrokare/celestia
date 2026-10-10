"""Generate the CELESTIA icon (logo C « Croissant et instant », chosen on 2026-10-10).

Usage (from the repository root): ``python tools/gen_icon.py``.

Outputs, standard library only (no imaging dependency):

* ``src/celestia/app/assets/celestia.ico`` — Windows icon, entries of
  16, 24, 32, 48, 64, 128 and 256 px (executable and window icon);
* ``docs/brand/celestia-logo.svg`` — vector master of the mark.

Geometry in a 64-unit square: dark rounded tile, amber crescent (inside
circle C1, outside circle C2) forming a C, light dot in its opening. Small
sizes use thicker variants so the mark stays legible at 16 px.
``tests/test_gen_icon.py`` checks that the committed files match this script.
"""

import math
import struct
import zlib
from pathlib import Path
from typing import Final, NamedTuple

ROOT: Final = Path(__file__).resolve().parents[1]
ICO_PATH: Final = ROOT / "src" / "celestia" / "app" / "assets" / "celestia.ico"
SVG_PATH: Final = ROOT / "docs" / "brand" / "celestia-logo.svg"
SIZES: Final = (16, 24, 32, 48, 64, 128, 256)
SUPERSAMPLING: Final = 6

Rgba = tuple[int, int, int, int]
TRANSPARENT: Final[Rgba] = (0, 0, 0, 0)
TILE: Final[Rgba] = (14, 17, 22, 255)
ACCENT: Final[Rgba] = (232, 176, 75, 255)
LIGHT: Final[Rgba] = (230, 232, 235, 255)


class Mark(NamedTuple):
    """One size variant, in 64-unit coordinates."""

    corner: float  # tile corner radius
    outer: tuple[float, float, float]  # C1: centre x, centre y, radius
    inner_radius: float  # C2 radius; its centre is right of C1, through the horns
    dot: tuple[float, float, float]

    def inner(self) -> tuple[float, float, float]:
        """Return C2 (centre x, centre y, radius): circle through both horns of C1."""
        x, y, r = self.outer
        return x + math.sqrt(self.inner_radius**2 - r**2), y, self.inner_radius


MAIN: Final = Mark(14.0, (33.0, 32.0, 21.0), 26.0, (41.0, 32.0, 4.2))
MEDIUM: Final = Mark(14.0, (33.0, 32.0, 21.0), 28.0, (42.0, 32.0, 5.0))
SMALL: Final = Mark(12.0, (34.0, 32.0, 23.0), 32.0, (44.0, 32.0, 7.0))


def mark_for(size: int) -> Mark:
    """Return the variant drawn at ``size`` pixels."""
    if size <= 24:
        return SMALL
    if size <= 48:
        return MEDIUM
    return MAIN


def _inside_tile(x: float, y: float, corner: float) -> bool:
    cx = min(max(x, corner), 64 - corner)
    cy = min(max(y, corner), 64 - corner)
    return 0 <= x <= 64 and 0 <= y <= 64 and (x - cx) ** 2 + (y - cy) ** 2 <= corner**2


def _inside(x: float, y: float, circle: tuple[float, float, float]) -> bool:
    cx, cy, r = circle
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def colour_at(x: float, y: float, mark: Mark) -> Rgba:
    """Return the colour of the point (x, y) of the 64-unit square."""
    if not _inside_tile(x, y, mark.corner):
        return TRANSPARENT
    if _inside(x, y, mark.dot):
        return LIGHT
    if _inside(x, y, mark.outer) and not _inside(x, y, mark.inner()):
        return ACCENT
    return TILE


def render(size: int) -> list[list[Rgba]]:
    """Rasterise the icon at ``size`` px with SUPERSAMPLING² samples per pixel."""
    mark = mark_for(size)
    n = SUPERSAMPLING
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            totals = [0, 0, 0, 0]
            for sy in range(n):
                for sx in range(n):
                    x = (px + (sx + 0.5) / n) * 64 / size
                    y = (py + (sy + 0.5) / n) * 64 / size
                    r, g, b, a = colour_at(x, y, mark)
                    totals[0] += r * a
                    totals[1] += g * a
                    totals[2] += b * a
                    totals[3] += a
            alpha = totals[3]
            if alpha == 0:
                row.append(TRANSPARENT)
            else:
                row.append((round(totals[0] / alpha), round(totals[1] / alpha),
                            round(totals[2] / alpha), round(alpha / (n * n))))  # fmt: skip
        rows.append(row)
    return rows


def png(pixels: list[list[Rgba]]) -> bytes:
    """Encode RGBA rows as a PNG file (deterministic)."""
    height, width = len(pixels), len(pixels[0])
    raw = b"".join(b"\x00" + bytes(c for pixel in row for c in pixel) for row in pixels)

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))  # fmt: skip


def dib(pixels: list[list[Rgba]]) -> bytes:
    """Encode RGBA rows as an icon bitmap: 32-bit BGRA, bottom-up, empty AND mask.

    Classic icon entries are read by every part of Windows; the 2026-10-10
    build with PNG entries at every size showed no icon in Explorer.
    """
    height, width = len(pixels), len(pixels[0])
    header = struct.pack("<IiiHHIIiiII", 40, width, 2 * height, 1, 32, 0, 0, 0, 0, 0, 0)
    colours = b"".join(bytes((b, g, r, a)) for row in reversed(pixels) for r, g, b, a in row)
    mask_row = ((width + 31) // 32) * 4
    return header + colours + bytes(mask_row * height)


def ico(images: dict[int, bytes]) -> bytes:
    """Pack images (bitmap, or PNG for 256 px) into a Windows .ico file."""
    count = len(images)
    directory = b""
    data = b""
    offset = 6 + 16 * count
    for size, image in images.items():
        side = 0 if size >= 256 else size
        directory += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
        data += image
    return struct.pack("<HHH", 0, 1, count) + directory + data


def svg(mark: Mark = MAIN) -> str:
    """Return the vector master of the mark."""
    x, y, r = mark.outer
    _, _, r2 = mark.inner()
    dx, dy, dr = mark.dot
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="512" height="512">\n'
        "  <title>CELESTIA</title>\n"
        f'  <rect width="64" height="64" rx="{mark.corner:g}" fill="#0E1116"/>\n'
        f'  <path d="M{x:g} {y - r:g} A{r:g} {r:g} 0 0 0 {x:g} {y + r:g} '
        f'A{r2:g} {r2:g} 0 0 1 {x:g} {y - r:g} Z" fill="#E8B04B"/>\n'
        f'  <circle cx="{dx:g}" cy="{dy:g}" r="{dr:g}" fill="#E6E8EB"/>\n'
        "</svg>\n"
    )


def build() -> tuple[bytes, str]:
    """Return the .ico bytes and the SVG text."""
    images = {size: png(render(size)) if size >= 256 else dib(render(size)) for size in SIZES}
    return ico(images), svg()


def main() -> None:
    """Write the generated files."""
    icon, vector = build()
    ICO_PATH.parent.mkdir(parents=True, exist_ok=True)
    SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ICO_PATH.write_bytes(icon)
    SVG_PATH.write_text(vector, encoding="utf-8")
    print(f"{ICO_PATH} ({len(icon)} octets), {SVG_PATH}")


if __name__ == "__main__":
    main()
