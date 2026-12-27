"""Build the executable of CELESTIA with PyInstaller (C-01, C-02; D-060).

Usage, from the repository root with the virtual environment active::

    pip install -e .[dev]
    python tools/build_exe.py            # single file: dist/CELESTIA.exe (Windows), dist/CELESTIA
    python tools/build_exe.py --folder   # folder variant: dist/CELESTIA-folder/

The single file is the reference deliverable (C-01). The folder variant holds
the same program unpacked: it starts without extracting itself to a temporary
directory, which some antivirus heuristics dislike (R-05).

The script prints the size of the result, checks the single file against C-02
(< 20 Mo) and prints its SHA-256, to be published with it. Embedded data: the
fonts (SIL OFL 1.1) with their licences, and the licence files that must
accompany any binary distribution (THIRD_PARTY_NOTICES.md). On Windows the
executable carries a version resource (product name, version, licence): an
executable without any is one more signal for antivirus heuristics.
"""

import hashlib
import os
import re
import struct
import subprocess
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


SYSTEM_LIBRARIES: Final = ("libstdc++.so", "libgcc_s.so")
"""Linux libraries left to the user's system instead of being bundled.

The graphics drivers of the user's system (Mesa) need a C++ runtime at least
as recent as the one they were built with. A bundled copy from the (older)
build machine takes precedence over the system's and the drivers then fail
to load: no window can be created (measured: built on Ubuntu 22.04, run on
Ubuntu 24.04). The system's own copy is always recent enough for the bundled
libraries, which were built on the older system.
"""
_SPEC_MARK: Final = "pyz = PYZ("


def split_arguments(arguments: list[str]) -> tuple[list[str], list[str]]:
    """Split a PyInstaller command line into (spec-file options, build-only options)."""
    spec: list[str] = []
    build: list[str] = []
    values = iter(arguments)
    for value in values:
        if value in {"--noconfirm", "--clean"}:
            build.append(value)
        elif value in {"--distpath", "--workpath"}:
            build += [value, next(values)]
        else:
            spec.append(value)
    return spec, build


def without_system_libraries(spec_text: str) -> str:
    """Return a PyInstaller spec that leaves SYSTEM_LIBRARIES out of the bundle.

    Raises:
        ValueError: If the spec does not have the expected shape.
    """
    if spec_text.count(_SPEC_MARK) != 1:
        raise ValueError("unexpected PyInstaller spec file")
    line = (
        "a.binaries = [b for b in a.binaries "
        f"if not b[0].rsplit('/', 1)[-1].startswith({SYSTEM_LIBRARIES!r})]\n"
    )
    return spec_text.replace(_SPEC_MARK, line + _SPEC_MARK)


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


def version(root: Path = ROOT) -> str:
    """Return the version declared in ``pyproject.toml``."""
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version = "(\d+\.\d+\.\d+)"$', text, re.MULTILINE)
    if match is None:
        raise ValueError("version not found in pyproject.toml")
    return match.group(1)


def version_resource(number: str) -> str:
    """Return the text of a PyInstaller version file (Windows version resource)."""
    major, minor, patch = (int(part) for part in number.split("."))
    strings = {
        "CompanyName": "CELESTIA (logiciel libre, licence MIT)",
        "FileDescription": "CELESTIA - Horloge astronomique",
        "FileVersion": number,
        "InternalName": NAME,
        "LegalCopyright": "MIT License",
        "OriginalFilename": f"{NAME}.exe",
        "ProductName": NAME,
        "ProductVersion": number,
    }
    table = ", ".join(f"StringStruct({key!r}, {value!r})" for key, value in strings.items())
    return (
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers=({major}, {minor}, {patch}, 0), "
        f"prodvers=({major}, {minor}, {patch}, 0), mask=0x3F, flags=0x0, OS=0x40004, "
        "fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        f"  kids=[StringFileInfo([StringTable('040C04B0', [{table}])]), "
        "VarFileInfo([VarStruct('Translation', [0x040C, 1200])])]\n"
        ")\n"
    )


def pyinstaller_arguments(
    root: Path = ROOT,
    separator: str = os.pathsep,
    folder: bool = False,
    version_file: Path | None = None,
    strip: bool = False,
) -> list[str]:
    """Return the PyInstaller command line (no console window, never UPX-compressed).

    ``folder``: unpacked variant in ``dist/CELESTIA-folder`` instead of the single file.
    ``version_file``: PyInstaller version file (Windows only).
    ``strip``: remove the debugging symbols of the bundled libraries (Linux). The
    interpreter library of some Python distributions carries them (about 20 Mo more),
    which takes the single file over C-02.
    """
    arguments = [
        str(root / "tools" / "celestia_exe.py"),
        "--name", f"{NAME}-folder" if folder else NAME,
        "--onedir" if folder else "--onefile",
        "--windowed",
        "--noupx",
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
    if version_file is not None:
        arguments += ["--version-file", str(version_file)]
    if strip:
        arguments.append("--strip")
    return arguments


def executable(root: Path = ROOT, folder: bool = False, platform: str = sys.platform) -> Path:
    """Return the path of the built executable."""
    suffix = ".exe" if platform == "win32" else ""
    if folder:
        return root / "dist" / f"{NAME}-folder" / f"{NAME}-folder{suffix}"
    return root / "dist" / f"{NAME}{suffix}"


def sha256(path: Path) -> str:
    """Return the SHA-256 of a file, in hexadecimal."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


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


def main(argv: list[str] | None = None) -> int:
    """Build, then report size (C-02 for the single file) and SHA-256; return 0 if conforming."""
    folder = "--folder" in (sys.argv[1:] if argv is None else argv)
    missing = [str(source) for source, _ in data_files() if not source.exists()]
    if missing:
        print("Fichiers absents : " + ", ".join(missing))
        return 2
    import PyInstaller.__main__  # noqa: PLC0415 - development dependency only

    version_file = None
    if sys.platform == "win32":
        version_file = ROOT / "build" / "version_info.txt"
        version_file.parent.mkdir(parents=True, exist_ok=True)
        version_file.write_text(version_resource(version()), encoding="utf-8")
    linux = sys.platform.startswith("linux")
    arguments = pyinstaller_arguments(folder=folder, version_file=version_file, strip=linux)
    if linux:
        # Through a spec file, the only way to leave libraries out of the bundle.
        spec_options, build_options = split_arguments(arguments)
        subprocess.run(
            [sys.executable, "-m", "PyInstaller.utils.cliutils.makespec", *spec_options],
            check=True,
        )
        spec = ROOT / "build" / f"{NAME}-folder.spec" if folder else ROOT / "build" / f"{NAME}.spec"
        spec.write_text(without_system_libraries(spec.read_text(encoding="utf-8")), "utf-8")
        PyInstaller.__main__.run([str(spec), *build_options])
    else:
        PyInstaller.__main__.run(arguments)
    path = executable(folder=folder)
    if folder:
        files = [item for item in path.parent.rglob("*") if item.is_file()]
        size = sum(item.stat().st_size for item in files)
        megabytes = size / 1024 / 1024
        print(f"\n{path.parent} : {megabytes:.2f} Mo ({len(files)} fichiers), variante dossier")
        return 0
    size = path.stat().st_size
    verdict = "conforme" if size < MAX_SIZE_BYTES else "NON CONFORME"
    print(f"\n{path} : {size / 1024 / 1024:.2f} Mo ({size} octets) — C-02 < 20 Mo : {verdict}")
    print(f"SHA-256 : {sha256(path)}")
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
