"""Build the single-file executable ``dist/CELESTIA.exe`` (C-01, C-02; PyInstaller).

Usage, from the repository root with the virtual environment active::

    pip install -e .[dev]
    python tools/build_exe.py

The script prints the size of the result and checks it against C-02 (< 20 Mo).
Embedded data: the fonts (SIL OFL 1.1) with their licences, and the licence
files that must accompany any binary distribution (THIRD_PARTY_NOTICES.md).
"""

import os
import struct
import sys
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
NAME: Final = "CELESTIA"
MAX_SIZE_BYTES: Final = 20 * 1024 * 1024
"""C-02: executable smaller than 20 Mo (MiB)."""
EXCLUDED: Final = (
    "tkinter", "unittest", "pydoc", "doctest", "lib2to3", "xmlrpc", "sqlite3",
    "pytest", "_pytest", "mypy", "ruff",
)  # fmt: skip
"""Standard or development modules never used by the application (size, R-04)."""


def data_files(root: Path = ROOT) -> list[tuple[Path, str]]:
    """Return (source, destination folder inside the bundle) for every embedded file."""
    fonts = root / "src" / "celestia" / "app" / "fonts"
    assets = root / "src" / "celestia" / "app" / "assets"
    licences = [
        root / "LICENSE",
        root / "THIRD_PARTY_NOTICES.md",
        root / "docs" / "references" / "erfa" / "ERFA_LICENSE",
    ]
    return [(fonts, "celestia/app/fonts"), (assets, "celestia/app/assets")] + [
        (path, "licences") for path in licences
    ]


def pyinstaller_arguments(root: Path = ROOT, separator: str = os.pathsep) -> list[str]:
    """Return the PyInstaller command line (single file, no console window)."""
    arguments = [
        str(root / "tools" / "celestia_exe.py"),
        "--name", NAME,
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--paths", str(root / "src"),
        "--distpath", str(root / "dist"),
        "--workpath", str(root / "build"),
        "--specpath", str(root / "build"),
        "--collect-binaries", "dearpygui",
        "--icon", str(root / "src" / "celestia" / "app" / "assets" / "celestia.ico"),
    ]  # fmt: skip
    for source, destination in data_files(root):
        arguments += ["--add-data", f"{source}{separator}{destination}"]
    for module in EXCLUDED:
        arguments += ["--exclude-module", module]
    return arguments


def executable(root: Path = ROOT) -> Path:
    """Return the path of the built executable."""
    suffix = ".exe" if sys.platform == "win32" else ""
    return root / "dist" / f"{NAME}{suffix}"


def icon_sizes(path: Path) -> list[int]:
    """Return the sizes (px) of the icon group embedded in a Windows executable.

    Reads the PE resource directory (RT_GROUP_ICON); returns [] if the file is
    not a Windows executable or carries no icon. Used to tell an icon missing
    from the file apart from Explorer's icon cache showing an old image.
    """
    data = path.read_bytes()
    if data[:2] != b"MZ":
        return []
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe : pe + 4] != b"PE\0\0":
        return []
    sections = struct.unpack_from("<H", data, pe + 6)[0]
    optional = struct.unpack_from("<H", data, pe + 20)[0]
    magic = struct.unpack_from("<H", data, pe + 24)[0]
    directories = pe + 24 + (112 if magic == 0x20B else 96)
    resource_rva = struct.unpack_from("<I", data, directories + 2 * 8)[0]
    table = pe + 24 + optional

    def offset(rva: int) -> int:
        for index in range(sections):
            size, address = struct.unpack_from("<II", data, table + 40 * index + 8)
            raw = struct.unpack_from("<I", data, table + 40 * index + 20)[0]
            if address <= rva < address + max(size, 1):
                return rva - address + raw
        raise ValueError("address outside the sections")

    def entries(position: int) -> list[tuple[int, int]]:
        count = sum(struct.unpack_from("<HH", data, position + 12))
        return [struct.unpack_from("<II", data, position + 16 + 8 * i) for i in range(count)]

    if resource_rva == 0:
        return []
    base = offset(resource_rva)
    for kind, pointer in entries(base):
        if kind != 14:
            continue
        names = entries(base + (pointer & 0x7FFFFFFF))
        languages = entries(base + (names[0][1] & 0x7FFFFFFF))
        rva = struct.unpack_from("<I", data, base + languages[0][1])[0]
        group = offset(rva)
        count = struct.unpack_from("<H", data, group + 4)[0]
        return [data[group + 6 + 14 * i] or 256 for i in range(count)]
    return []


def main() -> int:
    """Build, then report the size against C-02; return 0 if within the limit."""
    missing = [str(source) for source, _ in data_files() if not source.exists()]
    if missing:
        print("Fichiers absents : " + ", ".join(missing))
        return 2
    import PyInstaller.__main__  # noqa: PLC0415 - development dependency only

    PyInstaller.__main__.run(pyinstaller_arguments())
    path = executable()
    size = path.stat().st_size
    verdict = "conforme" if size < MAX_SIZE_BYTES else "NON CONFORME"
    print(f"\n{path} : {size / 1024 / 1024:.2f} Mo ({size} octets) — C-02 < 20 Mo : {verdict}")
    if sys.platform == "win32":
        sizes = icon_sizes(path)
        found = ", ".join(f"{s}" for s in sizes) if sizes else "AUCUNE"
        print(
            f"Icône intégrée : {found} px "
            "(si l'Explorateur montre une autre image : cache d'icônes)"
        )
    return 0 if size < MAX_SIZE_BYTES else 1


if __name__ == "__main__":
    sys.exit(main())
