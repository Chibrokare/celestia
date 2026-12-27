# CONVENTIONS — CELESTIA

## 1. Versionnage — SemVer 2.0.0

`MAJEUR.MINEUR.CORRECTIF`
- MAJEUR : changement incompatible (format du fichier d'état, format EEPROM, protocole série RTC, comportement de la source de temps).
- MINEUR : fonctionnalité ajoutée, compatible.
- CORRECTIF : correction sans changement fonctionnel.
- `0.y.z` : développement initial ; `1.0.0` = toutes les fonctionnalités v1.0 livrées et testées.
- Étiquette Git : `vX.Y.Z` (application) et `fw-vX.Y.Z` (firmware). Le firmware déclare sa version dans le protocole.

## 2. Commits — Conventional Commits 1.0.0

```
<type>(<portée>): <résumé à l'impératif, ≤ 72 caractères>

<corps facultatif : pourquoi, pas comment>

Refs: Q-xxx / R-xxx / D-xxx
```

| Type | Usage |
|---|---|
| `feat` | Fonctionnalité |
| `fix` | Correction |
| `docs` | Documentation |
| `test` | Tests |
| `refactor` | Restructuration sans changement de comportement |
| `perf` | Performance |
| `build` | PyInstaller, CMake, dépendances |
| `chore` | Maintenance |

Portées : `timesource`, `rtc`, `astro`, `calendar`, `app`, `ui`, `firmware`, `build`, `docs`.
Changement incompatible : `!` après le type et pied `BREAKING CHANGE:`.

## 3. Branches

- `main` : toujours compilable, tests passants.
- `feat/<sujet>`, `fix/<sujet>`, `docs/<sujet>` ; fusion après revue.

## 4. Code Python

| Règle | Valeur |
|---|---|
| Style | PEP 8, appliqué par `ruff` (lint + format) |
| Longueur de ligne | 100 |
| Typage | Annotations obligatoires, `mypy --strict` |
| Docstrings | Format Google, en anglais |
| Identifiants | Anglais ; `snake_case` (fonctions, variables), `PascalCase` (classes), `UPPER_SNAKE_CASE` (constantes) |
| Imports | Absolus, triés par `ruff` |
| Exceptions | Typées, jamais de `except:` nu |

### Unités et échelles
- Suffixe d'unité obligatoire : `_ns`, `_s`, `_us`, `_days`, `_deg`, `_rad`, `_ppm`, `_celsius`.
- Préfixe d'échelle : `utc_`, `tt_`, `local_`, `mono_`, `rtc_`.
- Exemples : `utc_edge_ns`, `mono_now_ns`, `rtc_drift_ppm`, `jde_tt`.
- Angles internes en radians ; degrés uniquement en entrée/sortie des formules Meeus et du formulaire, nommés `_deg`.
- Flottants interdits pour stocker un instant absolu ; autorisés pour les grandeurs relatives (ppm, angles).

### Constantes physiques
Regroupées dans `astro/constants.py`, chacune avec sa source et sa date de validité (ex. `TAI_MINUS_UTC_S = 37  # IERS, depuis 2017-01-01`). La table des secondes intercalaires porte la date du Bulletin C utilisé.

## 5. Firmware C (RP2040)

| Règle | Valeur |
|---|---|
| Norme | C11 |
| SDK | Pico SDK, version figée dans `firmware/CMakeLists.txt` |
| Build | CMake |
| Avertissements | `-Wall -Wextra -Werror` |
| Format | `clang-format`, configuration versionnée |
| Identifiants | Anglais, `snake_case` ; constantes `UPPER_SNAKE_CASE` ; mêmes suffixes d'unité qu'en Python |
| Types | Entiers à largeur fixe (`uint32_t`, `int64_t`) |
| Mémoire | Aucune allocation dynamique |
| Interruptions | Gestionnaire minimal : horodatage et mise en file uniquement |
| Commentaires | Doxygen, en anglais |

## 6. Tests

- `pytest`, fichiers `tests/test_<module>.py`.
- Valeurs de référence : exemples numériques de Meeus, éphémérides IMCCE / USNO ; source citée dans le test.
- Tolérances explicites (constante nommée par test).
- Lecture du temps et port série injectés (`mono_now_ns`, faux périphérique RTC) pour des tests déterministes.
- Tests obligatoires : aller-retour UTC ↔ TT exact, traversée de seconde intercalaire, bornes du formulaire, libellés de saisons par hémisphère, propagation de l'incertitude, refus d'écriture sans cavalier, arbitrage de calibration PC / EEPROM, affichage masqué sans source.
- Firmware : cœur portable (`firmware/src/core.c`) testé sur l'hôte contre le matériel simulé (`firmware/test/`), par ses propres contrôles et par le pilote Python (`tests/test_firmware.py`, Linux) ; firmware compilé exécuté sur un Raspberry Pi Pico émulé avec DS3231 et EEPROM modélisés (`tests/test_firmware_emulated.py`, `firmware/emulation/README.md`, D-076) ; tests du protocole par banc (module réel) consignés dans `JOURNAL.md`. L'émulation ne fournit aucun chiffre d'exactitude.
- Port série du module injecté (`tests/fake_rtc.py`) ; aucun test n'ouvre un port réel.
- Interface : `tests/test_i18n.py` vérifie que chaque texte a sa traduction anglaise, avec les mêmes champs.
- Modules de données générés (`astro/vsop87_earth.py`, `astro/elp82b_data.py`) : produits par `tools/gen_*.py`, jamais édités à la main ; `elp82b_data.py` est exempté de la longueur de ligne et du formatage ruff (un terme par ligne).
- Sources de référence externes (ex. fichier IERS) versionnées dans `docs/references/`, octet pour octet ; leur empreinte SHA-256 est vérifiée par les tests. Toute mise à jour de table embarquée passe par le remplacement de ce fichier et du test d'empreinte.
- Intégration continue : `.github/workflows/tests.yml` (Windows et Linux, Python 3.11 et 3.13) exécute ruff, mypy et pytest, puis teste et compile le firmware et l'exécute sur le module émulé.

## 7. Documentation

| Règle | Valeur |
|---|---|
| Langue | Français (documentation) ; français et anglais (interface, D-061 ; `README.md` en anglais et `README.fr.md` en français, D-071 ; guide du module) ; anglais (code, docstrings, commentaires) |
| Format | Markdown (CommonMark) |
| Dates | ISO 8601 : `AAAA-MM-JJ`, heures `HH:MM:SS` UTC sauf mention |
| Nombres | Virgule décimale dans les documents français |
| Identifiants | `D-xxx` décision, `Q-xxx` question, `R-xxx` risque, `C-xx` contrainte |

### Fichiers et responsabilités
| Fichier | Mise à jour |
|---|---|
| `CHANGELOG.md` | Keep a Changelog 1.1.0, à chaque modification visible |
| `JOURNAL.md` | Une entrée par session, ajout en tête, jamais réécrite |
| `MEMORY.md` | À chaque décision, question ou risque |
| `CONTEXT.md` | À chaque changement de périmètre ou d'architecture |
| `README.md` | À chaque publication |

## 8. Build

- Application : `python tools/build_exe.py` (PyInstaller, fichier unique, sans console, sans UPX, ressource de version sous Windows) ; `--folder` pour la variante dossier.
- Publication : étiquette `vX.Y.Z` → `.github/workflows/release.yml` (exécutables Windows et Linux, firmware, `SHA256SUMS.txt`, attestation de provenance). Aucun fichier publié n'est fabriqué à la main.
- Version : la même dans `pyproject.toml`, `celestia.__version__` et `CHANGELOG.md` (test).
- Taille mesurée et notée dans `JOURNAL.md` à chaque build ; échec si > 20 Mo.
- Dépendances figées dans `requirements.txt` (versions exactes).
- Firmware : fichier `.uf2` produit par CMake, version et somme SHA-256 notées dans `JOURNAL.md`.
- Mesures d'exactitude (dérive RTC, gigue USB) consignées dans `JOURNAL.md` avec matériel, durée et température.
