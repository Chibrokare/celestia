# Avis de tiers

CELESTIA est distribué sous licence MIT (`LICENSE`). Il incorpore des données issues des sources suivantes.

| Élément | Origine | Licence / statut | Copie |
|---|---|---|---|
| Série de nutation IAU 1980 (106 termes) et arguments fondamentaux, `src/celestia/astro/nutation.py` | ERFA `eraNut80`, dérivé de IAU SOFA | BSD-3-Clause, © 2013-2021 NumFOCUS Foundation | `docs/references/erfa/` |
| Corrections IAU 2000 de précession et biais de repère, `src/celestia/astro/constants.py` | ERFA `eraPr00`, `eraBi00` | BSD-3-Clause, idem | `docs/references/erfa/` |
| Séries VSOP87D de la Terre, `src/celestia/astro/vsop87_earth.py` | P. Bretagnon, G. Francou (1988), IMCCE / CDS VI/81 | Données scientifiques publiées | `docs/references/VSOP87D.ear` |
| Précession générale en longitude IAU 2006, `src/celestia/astro/constants.py` | ERFA `eraP06e` | BSD-3-Clause, idem | `docs/references/erfa/` |
| Séries lunaires ELP2000-82B et constantes de la routine ELP82B_1, `src/celestia/astro/elp82b_data.py`, `src/celestia/astro/moon.py` | M. Chapront-Touzé, J. Chapront (1983, 1988), IMCCE / CDS VI/79 | Données scientifiques publiées | `docs/references/elp82b/` |
| Polices IBM Plex Sans (Regular, SemiBold), `src/celestia/app/fonts/` | IBM Corp. (github.com/IBM/plex, v3.005) | SIL Open Font License 1.1 | `src/celestia/app/fonts/OFL-IBMPlexSans.txt` |
| Polices JetBrains Mono (Regular, Medium), `src/celestia/app/fonts/` | The JetBrains Mono Project Authors (github.com/JetBrains/JetBrainsMono) | SIL Open Font License 1.1 | `src/celestia/app/fonts/OFL-JetBrainsMono.txt` |
| Table des secondes intercalaires, `src/celestia/astro/constants.py` | IERS, Bulletin C | Données publiques | `docs/references/Leap_Second.dat` |

## Composants inclus dans les fichiers publiés

| Fichier publié | Composant | Licence |
|---|---|---|
| Exécutables | Interpréteur Python et bibliothèque standard | Python Software Foundation License |
| Exécutables | Dear PyGui | MIT |
| Exécutables | pyserial | BSD-3-Clause |
| Exécutables | Chargeur PyInstaller | GPL-2.0-or-later avec exception autorisant la distribution des programmes empaquetés sous toute licence |
| `celestia-fw.uf2` | Raspberry Pi Pico SDK | BSD-3-Clause, © Raspberry Pi (Trading) Ltd. |
| `celestia-fw.uf2` | TinyUSB (pile USB du Pico SDK) | MIT, © Ha Thach (tinyusb.org) |

## Outils de test (non distribués)

| Outil | Usage | Licence |
|---|---|---|
| `rp2040js` 1.4.4 (github.com/wokwi/rp2040js) | Émulation du RP2040 pour les tests du firmware (`firmware/emulation/`) ; installé par `npm ci`, absent du dépôt et des fichiers publiés | MIT, © Uri Shaked |

La ROM de démarrage du RP2040 n'est ni incluse ni utilisée : `firmware/emulation/rom.S` est écrit pour CELESTIA (licence MIT).

Le texte complet de la licence ERFA figure dans `docs/references/erfa/ERFA_LICENSE`. Il doit accompagner toute distribution binaire (`.exe`), comme les deux licences OFL des polices.
