"""Tests of tools/build_exe.py (PyInstaller command line; the build itself runs on Windows)."""

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def _module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_exe", ROOT / "tools" / "build_exe.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_embedded_files_exist() -> None:
    build = _module()
    files = build.data_files()
    assert all(source.exists() for source, _ in files)
    assert (files[0][1], len(list(files[0][0].glob("*.ttf")))) == ("celestia/app/fonts", 4)


def test_pyinstaller_arguments() -> None:
    build = _module()
    arguments = build.pyinstaller_arguments(ROOT, ";")
    assert arguments[0].endswith("celestia_exe.py")
    for flag in ("--onefile", "--windowed", "--clean"):
        assert flag in arguments
    assert arguments[arguments.index("--name") + 1] == "CELESTIA"
    assert any(value.endswith(";celestia/app/fonts") for value in arguments)
    assert arguments.count("--exclude-module") == len(build.EXCLUDED)
    assert "serial" not in build.EXCLUDED  # needed by timesource.rtc
    assert build.MAX_SIZE_BYTES == 20 * 1024 * 1024
    assert build.executable(ROOT).parent == ROOT / "dist"


def test_icon_sizes_of_non_executable(tmp_path: Path) -> None:
    build = _module()
    text = tmp_path / "a.txt"
    text.write_bytes(b"hello")
    assert build.icon_sizes(text) == []
    fake = tmp_path / "b.exe"
    fake.write_bytes(b"MZ" + bytes(0x3A) + (0x40).to_bytes(4, "little") + b"XX\0\0" + bytes(64))
    assert build.icon_sizes(fake) == []
