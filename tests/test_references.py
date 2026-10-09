"""Integrity of the reference files of docs/references/ (CONVENTIONS.md §6)."""

import hashlib

import pytest

from tests.references import REFERENCES

SHA256 = {
    "VSOP87D.ear": "8b160c859136d467f2be7fc29efa8a9652e95516dfbde00e4c739d7ddc90ca91",
    "vsop87.chk": "f8fa52449262be05a22a96840c1acbad0b35c8999e00b5c0477ba8a91a67a51a",
    "erfa/ERFA_LICENSE": "b1858f9a263f22c438a455a32945da51a31a0ae25a21055da13bb7ed57cc3b51",
    "erfa/nut80.c": "08c6fda7949eaa04c64c38e52e62183f32bbbe89c1ab2ece564c545c01532ae7",
    "erfa/t_nut80.c": "adea24fa070c9fea73e7404a552ab8fd0393b3023491883416d64f3ddce0097b",
    "erfa/pr00.c": "4b5a5ad183f69d7b62b2adbfefe742dea52e2a244bb22a4314af35c3c5a0d511",
    "erfa/bi00.c": "f68324a80058be4dac8beb9b185ac7280b03e2a46abe8490f0ef5a8287da5a0a",
    "horizons_sun_apparent.txt": "e1def509965a2e93dce30604e93de26728cab8ab53a1ef0e6e4c81294c45a2fc",
    "horizons_sun_events.txt": "15fc2b369f5266324b7866222a8f0dc0261a6b041198bcd568f45794e7e3e634",
    "usno_seasons_2000_2030.json": (
        "da86a40beca631496116e3483bbfc6697c38de035c817b6efae2327191d40f76"
    ),
}


@pytest.mark.parametrize(("name", "digest"), SHA256.items())
def test_reference_unchanged(name: str, digest: str) -> None:
    assert hashlib.sha256((REFERENCES / name).read_bytes()).hexdigest() == digest
