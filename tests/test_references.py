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
    "erfa/t_p06e.c": "d6e29c87ad7082655b2cbbe1ca95239eb51fe4df33d8e10794fc2cf15c4fcc6f",
    "erfa/p06e.c": "2a3ecd1cfe25906ac3080a434f683c1099e37d86f3bfb5ec5f19ba8f76bb376b",
    "elp82b/README": "5f33e4d27afddda2d9c6c260e0467f68ff789381521ceab7464fe446e28d83f6",
    "elp82b/elp82b_1.f": "edd0f96d7baa4344497584eeec6e8abf615d7d9f9e8d397a341b4eb5e16872c9",
    "elp82b/driver.f": "2eb4a13369272be03636ff3b9dbabcdaef10e51be26e0cbe506e569eadce9233",
    "elp82b/driver_input.txt": "e6d877413e08f4d3979cec123a0f85a1e0de15b3221100c6bde4a8e60bb1cf99",
    "elp82b/driver_output.txt": "dcbef45a9a33c4498ca834b1f626575a178a248ff07bc1b0e7d694acc535d1f9",
    "horizons_moon_apparent.txt": (
        "75a4925b0ec09147572ea6ec917f7f3f28cd101af55995dd91fab391e171b4ae"
    ),
    "horizons_moon_vectors.txt": "66ebd6556350de0edb34dae5112f950d9883387890259e6f6d82f77080ed5896",
    "horizons_phase_moon.txt": "3bf0acea39b168b9a32a52c6abc25965ac168cad5d85898d9af44f2a5bcfd654",
    "horizons_phase_sun.txt": "c922ede0dc22422b917ced1e1d0784569073d3ff243fa0897fbb69efc22a6650",
    "usno_moon_phases_2000_2030.json": (
        "c57c40d39adcfc237dcdeaf3f2266d4806e45755535df8a951042db8a1a453f4"
    ),
    "horizons_sun_azel_stemarie.txt": (
        "57b6b1ca7452481f56e89433db3923c605012973b2443504ab0142726b5a8ffa"
    ),
    "horizons_sun_azel_paris.txt": (
        "76907c2d4addd2618c9db9d253823ffafd005325f460bdd05fe8a92d1f3396d7"
    ),
    "usno_seasons_2000_2030.json": (
        "da86a40beca631496116e3483bbfc6697c38de035c817b6efae2327191d40f76"
    ),
}


@pytest.mark.parametrize(("name", "digest"), SHA256.items())
def test_reference_unchanged(name: str, digest: str) -> None:
    assert hashlib.sha256((REFERENCES / name).read_bytes()).hexdigest() == digest


def test_elp82b_files_unchanged() -> None:
    digest = hashlib.sha256()
    for index in range(1, 37):
        digest.update((REFERENCES / "elp82b" / f"ELP{index}").read_bytes())
    assert digest.hexdigest() == "bbe480d483e27b56b2151497e7283740b1bcbf2aae65bfaf989f2e7c8253adf5"
