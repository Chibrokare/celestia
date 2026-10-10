"""Build the single-file executable ``dist/CELESTIA.exe`` (C-01, C-02; PyInstaller).

Usage, from the repository root with the virtual environment active::

    pip install -e .[dev]
    python tools/build_exe.py

The script prints the size of the result and checks it against C-02 (< 20 Mo).
Embedded data: the fonts (SIL OFL 1.1) with their licences, and the licence
files that must accompany any binary distribution (THIRD_PARTY_NOTICES.md).
"""

import os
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
    return 0 if size < MAX_SIZE_BYTES else 1


if __name__ == "__main__":
    sys.exit(main())
