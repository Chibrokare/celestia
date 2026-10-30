# CELESTIA — Horloge Astronomique Indéréglable (HAI)

Horloge de référence **offline**, **indépendante de l'horloge système Windows**, conçue pour l'exactitude maximale sur le long terme. Elle affiche l'heure à la milliseconde, la date complète, les saisons astronomiques et les phases de la Lune.

| Élément | Valeur |
|---|---|
| Statut | Développement initial — calculs astronomiques, source de temps NTP, réglages et prototype console implémentés et testés ; interface graphique, module RTC et `.exe` à faire |
| Version | 0.0.0 (non publiée) |
| Licence | MIT |
| Plateforme | Windows 10 / 11 — 64 bits |
| Langage | Python 3.11+ (application), C (firmware) |
| Livrable | Un seul `.exe` portable, < 20 Mo + module RTC USB |

## Fonctionnalités (v1.0)

**Temps**
- Heure 24 h : HH:MM:SS.mmm, en UTC + décalage fixe (étiquette `UTC±hh:mm` visible)
- Jour de la semaine, jour, mois, année
- Indicateur année bissextile
- Jour de l'année (1 → 365/366)
- Progression de l'année (%)
- État de la source et incertitude estimée

**Cycles solaires**
- Saison en cours (Printemps / Été / Automne / Hiver), selon l'hémisphère
- Date et heure du prochain équinoxe ou solstice (méthode itérative ; écart mesuré ≤ 0,8 s contre JPL Horizons)
- Jours restants avant cet événement

**Cycles lunaires**
- Phase actuelle et fraction illuminée (%) ; phases exactes à ≤ 0,7 s (écart mesuré contre JPL Horizons jusqu'en 2026)
- Âge de la Lune (jours)
- Prochaine Nouvelle Lune
- Prochaine Pleine Lune

**Configuration**
- Coordonnées géographiques (latitude, longitude WGS 84)
- Décalage horaire fixe (−12:00 à +14:00, pas de 15 min), indépendant de Windows

**Indépendance**
- Étalon : NTP, avec calibration de la dérive
- Référence hors ligne : RTC externe à quartz compensé en température (DS3231), sur pile, en USB
- Calibration conservée sur le PC et dans le module
- Interpolation infra-seconde : horloge monotone
- Calculs astronomiques purement mathématiques (Meeus, VSOP87 tronquée)
- Conversion exacte TT ↔ UTC (table des secondes intercalaires IERS)
- Aucun réglage manuel de l'heure ou de la date

## Matériel requis

| Élément | Rôle |
|---|---|
| Raspberry Pi Pico (RP2040) | Liaison USB-CDC sans pilote, horodatage du front 1 Hz |
| Module DS3231 + pile CR2032 (EEPROM AT24C32 recommandée) | Garde l'heure et la calibration hors ligne et après redémarrage |
| Cavalier d'autorisation | Autorise l'écriture de la RTC et de l'EEPROM ; à retirer en usage courant |

Firmware C (Pico SDK) sous licence MIT dans `firmware/`.

**Sans module** : l'heure n'est affichée qu'après une synchronisation NTP (ou GPS USB) obtenue depuis le démarrage du PC, avec l'état « NON VÉRIFIÉ » passé 30 min. Après un redémarrage sans réseau, l'interface complète est affichée **figée** à la dernière synchronisation (état « FIGÉ · DERNIÈRE SYNCHRO », temps écoulé inconnu) ; sans aucune synchronisation conservée, l'heure est masquée (« Synchronisation requise »).

## Contraintes

- Exécutable unique, sans installation
- 100 % offline après la première synchronisation (réseau : UDP 123 sortant vers les serveurs NTP)
- Logiciel libre (MIT)
- Taille < 20 Mo
- Module RTC sans pilote tiers (USB-CDC)

## Stack technique

| Rôle | Choix |
|---|---|
| Langage | Python 3.11+ |
| Interface | Dear PyGui |
| Packaging | PyInstaller `--onefile` |
| Synchronisation | Client SNTP interne (RFC 5905), sans horloge système |
| Liaison RTC | `pyserial` |
| Firmware | C11, Pico SDK, CMake |
| Astronomie | Meeus + VSOP87D complète (Soleil) + ELP2000-82B complète (Lune) + nutation IAU 1980 + précession IAU 2000/2006, implémentation interne |

## Lancement (interface Dear PyGui disponible)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m celestia              # interface graphique (coordonnées et décalage : bouton « Réglages »)
python -m celestia --console    # prototype console, rafraîchi chaque seconde (Ctrl+C pour quitter)
python -m celestia --once       # un seul affichage console
python -m celestia --ntp-test   # test de chaque adresse des serveurs NTP
python -m celestia --gps-test   # écoute des récepteurs GPS USB, latence mesurée contre NTP
```

## Fabrication de l'exécutable

```powershell
pip install -e .[dev]
python tools/build_exe.py      # produit dist\CELESTIA.exe et vérifie la taille (C-02 : < 20 Mo)
```

`CELESTIA.exe` est un fichier unique sans fenêtre console ; le fichier de réglages `celestia-state.json` est créé à côté de lui. Licences (MIT, ERFA, polices OFL) incluses dans l'exécutable.

Sans accès Internet au premier lancement, l'heure reste masquée (« SYNCHRONISATION REQUISE ») ; après un redémarrage, elle est figée à la dernière synchronisation. Seuls les coordonnées et le décalage horaire sont réglables ; jamais l'heure ni la date.

## Utilisation (cible)

1. Flasher le firmware (`celestia-fw.uf2`) sur le Pico.
2. Brancher le module RTC, cavalier en place.
3. Lancer `celestia.exe` avec accès Internet : synchronisation NTP et mise à l'heure de la RTC.
4. Saisir les coordonnées et le décalage horaire.
5. Retirer le cavalier.
6. Fonctionnement autonome. Chaque nouvelle connexion affine la calibration logicielle ; remettre le cavalier pour une correction matérielle et une sauvegarde dans le module.

## Compilation depuis les sources (cible)

Application :
```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
pyinstaller --onefile --windowed --name celestia src/celestia/__main__.py
```

Firmware (Pico SDK installé, `PICO_SDK_PATH` défini) :
```powershell
cmake -S firmware -B firmware/build
cmake --build firmware/build
```

## Vérification

```powershell
ruff check . ; ruff format --check . ; mypy ; pytest
```

## Structure

Les éléments marqués « prévu » n'existent pas encore.

```
celestia/
├── .github/workflows/   # CI : ruff, mypy, pytest (Windows, Python 3.11 et 3.13)
├── src/celestia/
│   ├── __main__.py      # point d'entrée (interface graphique ; --console pour le prototype)
│   ├── timesource/      # sntp, ntp, clock (incertitude, statuts), state ; rtc (prévu) (prévus)
│   ├── astro/           # constants, timescales, julian, vsop87_earth, nutation, sun, angle_events, seasons, elp82b_data, moon, lunar_phases
│   ├── calendar/        # gregorian (dates, jour de semaine, jour de l'année), year (heure affichée, progression)
│   └── app/             # display (modèle), console (prototype), gui_view (modèle de l'interface), gui (Dear PyGui), fonts/ (OFL)
├── firmware/            # RP2040, C, Pico SDK (sources prévues)
├── tests/
├── tools/               # générateurs VSOP87 / ELP2000-82B, icône (gen_icon.py), fabrication de l'exécutable (build_exe.py)
├── docs/brand/          # logo (maître SVG)
├── docs/references/     # sources de référence (IERS, IMCCE, ERFA, JPL Horizons, USNO)
├── THIRD_PARTY_NOTICES.md
├── AGENTS.md  CLAUDE.md  CONTEXT.md  MEMORY.md
├── CONVENTIONS.md  JOURNAL.md  CHANGELOG.md
├── LICENSE
└── README.md
```

## Documentation

| Fichier | Contenu |
|---|---|
| `CONTEXT.md` | Contexte, périmètre, modèle temporel, architecture, glossaire, références |
| `MEMORY.md` | Décisions actées, questions ouvertes, risques |
| `AGENTS.md` | Instructions pour agents IA |
| `CLAUDE.md` | Instructions spécifiques Claude |
| `CONVENTIONS.md` | Normes de code (Python, C), versionnage, commits, documentation |
| `JOURNAL.md` | Journal de bord des sessions |
| `CHANGELOG.md` | Historique des versions |

## Contribution

Respecter `CONVENTIONS.md`. Toute modification fonctionnelle : tests, entrée `CHANGELOG.md`, entrée `JOURNAL.md`.

## Licence

MIT — voir `LICENSE`.
