# Avis de tiers

CELESTIA est distribué sous licence MIT (`LICENSE`). Il incorpore des données issues des sources suivantes.

| Élément | Origine | Licence / statut | Copie |
|---|---|---|---|
| Série de nutation IAU 1980 (106 termes) et arguments fondamentaux, `src/celestia/astro/nutation.py` | ERFA `eraNut80`, dérivé de IAU SOFA | BSD-3-Clause, © 2013-2021 NumFOCUS Foundation | `docs/references/erfa/` |
| Corrections IAU 2000 de précession et biais de repère, `src/celestia/astro/constants.py` | ERFA `eraPr00`, `eraBi00` | BSD-3-Clause, idem | `docs/references/erfa/` |
| Séries VSOP87D de la Terre, `src/celestia/astro/vsop87_earth.py` | P. Bretagnon, G. Francou (1988), IMCCE / CDS VI/81 | Données scientifiques publiées | `docs/references/VSOP87D.ear` |
| Table des secondes intercalaires, `src/celestia/astro/constants.py` | IERS, Bulletin C | Données publiques | `docs/references/Leap_Second.dat` |

Le texte complet de la licence ERFA figure dans `docs/references/erfa/ERFA_LICENSE`. Il doit accompagner toute distribution binaire (`.exe`).
