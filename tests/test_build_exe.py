"""Tests of tools/build_exe.py (PyInstaller command line; the build itself runs on Windows)."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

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
    assert "--noupx" in arguments  # never compressed: UPX raises antivirus false positives
    assert "--version-file" not in arguments
    assert "--strip" not in arguments
    # Linux: debugging symbols removed, or an unstripped interpreter library breaks C-02.
    assert build.pyinstaller_arguments(ROOT, ":", strip=True)[-1] == "--strip"


def test_folder_variant_and_version_file(tmp_path: Path) -> None:
    build = _module()
    arguments = build.pyinstaller_arguments(ROOT, ":", folder=True, version_file=tmp_path / "v.txt")
    assert "--onedir" in arguments
    assert "--onefile" not in arguments
    assert arguments[arguments.index("--name") + 1] == "CELESTIA-folder"
    assert arguments[arguments.index("--version-file") + 1] == str(tmp_path / "v.txt")
    assert build.executable(ROOT, folder=True, platform="win32") == (
        ROOT / "dist" / "CELESTIA-folder" / "CELESTIA-folder.exe"
    )
    assert build.executable(ROOT, platform="linux") == ROOT / "dist" / "CELESTIA"
    assert build.executable(ROOT, platform="win32") == ROOT / "dist" / "CELESTIA.exe"


def test_version_is_the_same_everywhere() -> None:
    import celestia  # noqa: PLC0415

    build = _module()
    number = build.version(ROOT)
    assert number == celestia.__version__
    assert f"## [{number}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    resource = build.version_resource("1.2.3")
    assert "filevers=(1, 2, 3, 0)" in resource
    assert "StringStruct('ProductVersion', '1.2.3')" in resource
    assert "StringStruct('OriginalFilename', 'CELESTIA.exe')" in resource
    compile(resource, "version_info", "eval")  # PyInstaller evaluates this text


def test_version_missing(tmp_path: Path) -> None:
    build = _module()
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="version not found"):
        build.version(tmp_path)


def test_sha256(tmp_path: Path) -> None:
    build = _module()
    sample = tmp_path / "abc"
    sample.write_bytes(b"abc")
    # FIPS 180-2, appendix B.1.
    assert build.sha256(sample) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_icon_sizes_of_non_executable(tmp_path: Path) -> None:
    build = _module()
    text = tmp_path / "a.txt"
    text.write_bytes(b"hello")
    assert build.icon_sizes(text) == []
    fake = tmp_path / "b.exe"
    fake.write_bytes(b"MZ" + bytes(0x3A) + (0x40).to_bytes(4, "little") + b"XX\0\0" + bytes(64))
    assert build.icon_sizes(fake) == []


def test_linux_build_leaves_the_c_runtime_to_the_system() -> None:
    build = _module()
    arguments = build.pyinstaller_arguments(ROOT, ":", strip=True)
    spec, only_build = build.split_arguments(arguments)
    assert only_build[:2] == ["--noconfirm", "--clean"]
    assert only_build[2::2] == ["--distpath", "--workpath"]
    assert len(only_build) == 6
    assert spec[0].endswith("celestia_exe.py")
    assert "--specpath" in spec
    assert "--distpath" not in spec
    assert len(spec) + len(only_build) == len(arguments)

    text = "a = Analysis([])\npyz = PYZ(a.pure)\nexe = EXE(pyz, a.binaries)\n"
    patched = build.without_system_libraries(text)
    assert patched.index("a.binaries = [") < patched.index("pyz = PYZ(")
    names = ["libstdc++.so.6", "sub/libgcc_s.so.1", "libX11.so.6", "libpython3.11.so.1.0"]
    scope = {"a": type("A", (), {"binaries": [(name, "/src", "BINARY") for name in names]})()}
    exec(patched.splitlines()[1], scope)
    assert [entry[0] for entry in scope["a"].binaries] == ["libX11.so.6", "libpython3.11.so.1.0"]
    with pytest.raises(ValueError, match="spec"):
        build.without_system_libraries("nothing")
