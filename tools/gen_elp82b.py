"""Generate src/celestia/astro/elp82b_data.py from docs/references/elp82b/ELP1..ELP36.

Usage (from the repository root): ``python tools/gen_elp82b.py``.

Port of the data handling of the official IMCCE routine ELP82B_1 (Bureau des
Longitudes, MCJCGF.9601; copy in docs/references/elp82b/elp82b_1.f):

* fixed-width reading of the 36 files (Fortran formats 1001, 1002, 1003);
* corrections of the constants fitted to DE200/LE200 (delnu, dele, delg,
  delnp, delep), applied to the main-problem amplitudes;
* each term's argument reduced to a polynomial in T (Julian centuries from
  J2000.0): constant and T for the perturbations, up to T**4 for the main
  problem; the distance main problem (cosine) gets a +pi/2 phase.

No truncation: every term of the files is kept. The generated module is
checked against the official routine by tests/test_moon.py.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "references" / "elp82b"
TARGET = ROOT / "src" / "celestia" / "astro" / "elp82b_data.py"

# --- Constants of ELP82B_1, transcribed from the Fortran routine. -----------
CPI = 3.141592653589793
RAD = 648000.0 / CPI
DEG = CPI / 180.0
C1 = 60.0
C2 = 3600.0
AM = 0.074801329518
ALFA = 0.002571881335
DTASM = 2.0 * ALFA / (3.0 * AM)

W = [
    [(218 + 18 / C1 + 59.95571 / C2) * DEG, 1732559343.73604 / RAD, -5.8883 / RAD,
     0.6604e-2 / RAD, -0.3169e-4 / RAD],
    [(83 + 21 / C1 + 11.67475 / C2) * DEG, 14643420.2632 / RAD, -38.2776 / RAD,
     -0.45047e-1 / RAD, 0.21301e-3 / RAD],
    [(125 + 2 / C1 + 40.39816 / C2) * DEG, -6967919.3622 / RAD, 6.3622 / RAD,
     0.7625e-2 / RAD, -0.3586e-4 / RAD],
]  # fmt: skip
EART = [(100 + 27 / C1 + 59.22059 / C2) * DEG, 129597742.2758 / RAD, -0.0202 / RAD,
        0.9e-5 / RAD, 0.15e-6 / RAD]  # fmt: skip
PERI = [(102 + 56 / C1 + 14.42753 / C2) * DEG, 1161.2283 / RAD, 0.5327 / RAD,
        -0.138e-3 / RAD, 0.0]  # fmt: skip
PRECES = 5029.0966 / RAD
P = [
    [(252 + 15 / C1 + 3.25986 / C2) * DEG, 538101628.68898 / RAD],
    [(181 + 58 / C1 + 47.28305 / C2) * DEG, 210664136.43355 / RAD],
    [EART[0], EART[1]],
    [(355 + 25 / C1 + 59.78866 / C2) * DEG, 68905077.59284 / RAD],
    [(34 + 21 / C1 + 5.34212 / C2) * DEG, 10925660.42861 / RAD],
    [(50 + 4 / C1 + 38.89694 / C2) * DEG, 4399609.65932 / RAD],
    [(314 + 3 / C1 + 18.01841 / C2) * DEG, 1542481.19393 / RAD],
    [(304 + 20 / C1 + 55.19575 / C2) * DEG, 786550.32074 / RAD],
]
DELNU = +0.55604 / RAD / W[0][1]
DELE = +0.01789 / RAD
DELG = -0.08066 / RAD
DELNP = -0.06424 / RAD / W[0][1]
DELEP = -0.12879 / RAD

# Delaunay arguments D, l', l, F (Fortran del(1..4,k)), k = 0..4 (powers of T).
DEL = [[0.0] * 5 for _ in range(4)]
for k in range(5):
    DEL[0][k] = W[0][k] - EART[k]
    DEL[3][k] = W[0][k] - W[2][k]
    DEL[2][k] = W[0][k] - W[1][k]
    DEL[1][k] = EART[k] - PERI[k]
DEL[0][0] += CPI
ZETA = [W[0][0], W[0][1] + PRECES]


def _ints(text: str, count: int) -> list[int]:
    return [int(text[3 * i : 3 * i + 3]) for i in range(count)]


def main_problem(index: int) -> list[tuple[float, ...]]:
    """Files 1-3, format (4i3,2x,f13.5,6(2x,f10.2)): (A, c0..c4)."""
    terms = []
    lines = (SOURCE / f"ELP{index}").read_text(encoding="ascii").splitlines()[1:]
    for line in lines:
        if not line.strip():
            continue
        ilu = _ints(line, 4)
        coef = [float(line[14:27])] + [float(line[29 + 12 * j : 39 + 12 * j]) for j in range(6)]
        tgv = coef[1] + DTASM * coef[5]
        if index == 3:
            coef[0] = coef[0] - 2.0 * coef[0] * DELNU / 3.0
        amplitude = (
            coef[0] + tgv * (DELNP - AM * DELNU) + coef[2] * DELG + coef[3] * DELE + coef[4] * DELEP
        )
        argument = [sum(ilu[i] * DEL[i][k] for i in range(4)) for k in range(5)]
        if index == 3:
            argument[0] += CPI / 2.0
        terms.append((amplitude, *argument))
    return terms


def figure_tides(index: int) -> list[tuple[float, ...]]:
    """Files 4-9 and 22-36, format (5i3,1x,f9.5,1x,f9.5): (A, c0, c1)."""
    terms = []
    lines = (SOURCE / f"ELP{index}").read_text(encoding="ascii").splitlines()[1:]
    for line in lines:
        if not line.strip():
            continue
        iz, *ilu = _ints(line, 5)
        phase = float(line[16:25])
        amplitude = float(line[26:35])
        argument = [
            (phase * DEG if k == 0 else 0.0)
            + iz * ZETA[k]
            + sum(ilu[i] * DEL[i][k] for i in range(4))
            for k in range(2)
        ]
        terms.append((amplitude, *argument))
    return terms


def planetary(index: int) -> list[tuple[float, ...]]:
    """Files 10-21, format (11i3,1x,f9.5,1x,f9.5): (A, c0, c1)."""
    terms = []
    lines = (SOURCE / f"ELP{index}").read_text(encoding="ascii").splitlines()[1:]
    for line in lines:
        if not line.strip():
            continue
        ipla = _ints(line, 11)
        phase = float(line[34:43])
        amplitude = float(line[44:53])
        argument = []
        for k in range(2):
            value = phase * DEG if k == 0 else 0.0
            if index < 16:
                value += ipla[8] * DEL[0][k] + ipla[9] * DEL[2][k] + ipla[10] * DEL[3][k]
                value += sum(ipla[i] * P[i][k] for i in range(8))
            else:
                value += sum(ipla[i + 7] * DEL[i][k] for i in range(4))
                value += sum(ipla[i] * P[i][k] for i in range(7))
            argument.append(value)
        terms.append((amplitude, *argument))
    return terms


# Power of T multiplying each file (Fortran: files 7-9, 13-15, 19-21, 25-27 * T;
# files 34-36 * T**2).
POWER = {**dict.fromkeys((7, 8, 9, 13, 14, 15, 19, 20, 21, 25, 26, 27), 1),
         **dict.fromkeys((34, 35, 36), 2)}  # fmt: skip


def collect() -> dict[str, dict[int, list[tuple[float, ...]]]]:
    """Return series per coordinate (V, U, R) and power of T."""
    series: dict[str, dict[int, list[tuple[float, ...]]]] = {
        name: {0: [], 1: [], 2: []} for name in ("V", "U", "R")
    }
    for index in range(1, 37):
        name = "VUR"[(index - 1) % 3]
        if index <= 3:
            terms = main_problem(index)
        elif 10 <= index <= 21:
            terms = planetary(index)
        else:
            terms = figure_tides(index)
        series[name][POWER.get(index, 0)].extend(terms)
    return series


HEADER = '''"""ELP2000-82B lunar series (generated, do not edit).

Source: M. Chapront-Touze, J. Chapront, ELP 2000-82B, IMCCE (files ELP1 to
ELP36, identical to CDS catalogue VI/79), copies in docs/references/elp82b/.
Constants fitted to DE200/LE200 applied as in the IMCCE routine ELP82B_1.
Complete series, not truncated. Generated by tools/gen_elp82b.py.

V and U are in arcseconds (mean ecliptic and equinox of date), R in km.
Each coordinate maps a power of T (Julian centuries from J2000.0, TDB) to two
term lists: MAIN terms (A, c0, c1, c2, c3, c4) and OTHER terms (A, c0, c1),
each contributing A * sin(c0 + c1 T + c2 T**2 + c3 T**3 + c4 T**4).
"""

from typing import Final

MainTerm = tuple[float, float, float, float, float, float]
Term = tuple[float, float, float]
'''


def main() -> None:
    """Write the generated module."""
    out = [HEADER]
    total = 0
    for name, powers in collect().items():
        for power, terms in powers.items():
            main_terms = [t for t in terms if len(t) == 6]
            other_terms = [t for t in terms if len(t) == 3]
            total += len(terms)
            out.append(f"\n{name}{power}_MAIN: Final[tuple[MainTerm, ...]] = (")
            out.extend("    (" + ", ".join(repr(v) for v in t) + ")," for t in main_terms)
            out.append(")")
            out.append(f"\n{name}{power}_OTHER: Final[tuple[Term, ...]] = (")
            out.extend("    (" + ", ".join(repr(v) for v in t) + ")," for t in other_terms)
            out.append(")")
    out.append(f"\nTERM_COUNT: Final = {total}")
    TARGET.write_text("\n".join(out) + "\n", encoding="ascii")


if __name__ == "__main__":
    main()
