# CELESTIA — Horloge Astronomique Indéréglable (HAI)

[English](README.md)

Horloge de référence **hors ligne**, **indépendante de l'horloge du système**, qui affiche toujours **l'incertitude de l'heure qu'elle donne**. Heure à la milliseconde, date, saisons astronomiques, phases de la Lune, ombre du gnomon. Logiciel libre et gratuit (MIT).

![Logo](docs/brand/celestia-logo.svg)

| Élément | Valeur |
|---|---|
| Version | 0.31.1 — développement initial (`CHANGELOG.md`) |
| Licence | MIT |
| Systèmes | Windows 10 / 11 (64 bits), Linux x86-64 |
| Langues | Français, anglais : suit la langue du système, modifiable dans « Réglages » |
| Livrable | Un seul fichier exécutable, sans installation, < 20 Mo ; module RTC USB facultatif |

## Ce qui la distingue

- **Elle ne lit jamais l'horloge du PC.** L'heure vient de serveurs NTP, d'un récepteur GPS USB ou du module RTC ; entre deux, d'un compteur que l'utilisateur ne peut pas régler. Aucun réglage manuel de l'heure n'existe.
- **Elle dit ce qu'elle sait.** Chaque heure affichée porte son état et sa borne d'erreur (« ±171 ms »). Les chiffres plus fins que cette borne sont affichés en gris : la milliseconde est une résolution, pas une promesse.
- **Sans source, pas d'heure inventée.** Après un redémarrage hors ligne et sans module, l'écran montre la dernière synchronisation, figée et signalée comme telle.
- **Module RTC à construire** (Raspberry Pi Pico + DS3231) : l'heure survit à l'extinction du PC ; sa dérive est mesurée contre NTP et affichée ; un cavalier matériel interdit toute écriture en usage courant.
- **Astronomie vérifiée** : VSOP87D et ELP2000-82B complètes ; équinoxes, solstices et phases de la Lune à moins d'une seconde de JPL Horizons sur 1976-2026 (écarts mesurés, `CONTEXT.md §6`).
- **L'heure par le soleil** : direction et longueur de l'ombre d'un poteau, et estimation de l'heure à partir d'une ombre mesurée quand tout le reste manque.

## Téléchargement

Page des versions (« Releases ») du dépôt : <https://github.com/Chibrokare/celestia/releases>

| Fichier | Usage |
|---|---|
| `CELESTIA-windows-x64.exe` | Windows : un fichier, à lancer |
| `CELESTIA-linux-x86_64` | Linux : `chmod +x`, puis lancer |
| `…-dossier.zip` / `.tar.gz` | Même programme en dossier, si un antivirus bloque le fichier unique |
| `celestia-fw.uf2` | Firmware du module RTC |
| `SHA256SUMS.txt` | Empreintes |

Vérification des fichiers et antivirus : [`docs/VERIFICATION.md`](docs/VERIFICATION.md). Les exécutables ne sont pas encore signés (Windows affiche « éditeur inconnu »). Politique de signature de code (code signing policy) : [`CODE_SIGNING_POLICY.md`](CODE_SIGNING_POLICY.md).

Le fichier de réglages `celestia-state.json` est créé à côté de l'exécutable. Réseau utilisé : UDP 123 sortant vers les serveurs NTP, rien d'autre. Aucune télémétrie, aucun service de localisation : la position est saisie, ou lue sur votre propre récepteur GPS USB.

## Ce qui est affiché

**Temps** — heure 24 h `HH:MM:SS.mmm` en UTC + décalage fixe (`UTC±hh:mm` toujours visible), date, jour de l'année, année bissextile, progression de l'année, état de la source et incertitude.

**Soleil** — saison selon l'hémisphère, prochain équinoxe ou solstice (date, heure, jours restants).

**Lune** — phase, fraction éclairée, âge, prochaines Nouvelle et Pleine Lune.

**Ombre du gnomon** — direction et longueur de l'ombre d'un poteau vertical, azimut et hauteur du Soleil.

**Réglages** — coordonnées (WGS 84, décimales ou degrés-minutes-secondes ; un bouton peut les lire sur un récepteur GPS USB, hors ligne), décalage horaire fixe (−12:00 à +14:00, pas de 15 min, sans heure d'été), langue. Jamais l'heure ni la date.

## Sources de temps et états

| Source | Rôle | Exactitude |
|---|---|---|
| NTP (9 serveurs, règle de majorité) | Étalon | Selon la liaison : la borne vaut au moins la moitié de l'aller-retour (±120 à 180 ms mesurés depuis Sainte-Marie, Madagascar) |
| Récepteur GPS USB (NMEA) | Repli quand NTP est injoignable | ±0,26 s (latence supposée, à mesurer avec `--gps-test`) |
| Module RTC (DS3231) | Garde l'heure hors ligne et PC éteint ; recalé par NTP ou GPS | Dérive bornée à 7 ppm avant mesure (0,6 s par jour), puis mesurée |
| Compteur du PC | Interpolation entre deux synchronisations | 100 ppm supposés avant mesure |

| État affiché | Signification |
|---|---|
| SYNCHRONISÉ | Synchronisation de moins de 30 min |
| RTC CALIBRÉE / RTC NON CALIBRÉE | Heure du module, dérive mesurée ou non |
| NON VÉRIFIÉ | Sans module, dernière synchronisation de plus de 30 min ; ou module dont la pile s'est vidée (retard inconnu) |
| FIGÉ · DERNIÈRE SYNCHRO | Redémarrage sans source : dernier instant connu, immobile |
| SYNCHRONISATION REQUISE | Aucune source : heure masquée |

Module RTC : [`docs/MODULE-RTC.md`](docs/MODULE-RTC.md) (pièces, câblage, mise en service). **Le module n'a pas encore été essayé sur matériel réel** : logiciel et firmware sont testés contre un module simulé, et le firmware compilé est exécuté sur un Raspberry Pi Pico émulé (`firmware/emulation/`).

## Limites connues

- Sans module RTC ni réseau ni GPS après un redémarrage, aucune heure courante n'est possible.
- L'exactitude NTP dépend du réseau ; elle est affichée, pas améliorable par le logiciel.
- Les bornes du module RTC avant mesure viennent de la fiche technique, pas d'une mesure.
- Table des secondes intercalaires embarquée : valide jusqu'au 2027-06-28 ; au-delà, l'écran le signale et une mise à jour est nécessaire.

## Depuis les sources

Windows (PowerShell) :

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -e .
python -m celestia
```

Linux :

```sh
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e .
python -m celestia
```

| Commande | Effet |
|---|---|
| `python -m celestia` | Interface graphique |
| `python -m celestia --lang en` | Interface en anglais pour ce lancement |
| `python -m celestia --console` | Affichage console, rafraîchi chaque seconde |
| `python -m celestia --once` | Un seul affichage console |
| `python -m celestia --ntp-test` | Test de chaque adresse des serveurs NTP |
| `python -m celestia --gps-test` | Latence d'un récepteur GPS USB contre NTP |
| `python -m celestia --rtc-test` | État du module RTC |

Linux : pour le GPS et le module RTC, l'utilisateur doit pouvoir ouvrir les ports série (Debian/Ubuntu : groupe `dialout`).

## Fabrication et vérification

```sh
pip install -r requirements.txt
ruff check . && ruff format --check . && mypy && pytest
python tools/build_exe.py            # dist/CELESTIA(.exe), taille contrôlée (< 20 Mo), SHA-256
python tools/build_exe.py --folder   # variante dossier
```

Firmware : [`firmware/README.md`](firmware/README.md).

## Structure

```
celestia/
├── .github/workflows/   # tests (Windows et Linux, Python 3.11 et 3.13, firmware) ; publication
├── src/celestia/
│   ├── __main__.py      # point d'entrée
│   ├── timesource/      # counter, sntp, ntp, gps, rtc, rtc_protocol, rtc_calibration, clock, anchor, state
│   ├── astro/           # timescales, julian, vsop87, nutation, sun, seasons, elp82b, moon, lunar_phases, horizon
│   ├── calendar/        # gregorian, year
│   └── app/             # display, console, gui_view, gui, i18n (français, anglais), fonts/
├── firmware/            # module RTC : RP2040, C, Pico SDK ; PROTOCOL.md ; tests sur l'hôte
├── tests/
├── tools/               # générateurs VSOP87 / ELP2000-82B, icône, fabrication de l'exécutable
├── docs/                # MODULE-RTC.md, RTC-MODULE.en.md, VERIFICATION.md, brand/, references/
├── CODE_SIGNING_POLICY.md  THIRD_PARTY_NOTICES.md  LICENSE
├── AGENTS.md  CLAUDE.md  CONTEXT.md  MEMORY.md  CONVENTIONS.md
└── JOURNAL.md  CHANGELOG.md  README.md (anglais)  README.fr.md
```

## Documentation

| Fichier | Contenu |
|---|---|
| `CONTEXT.md` | Périmètre, modèle temporel, architecture, glossaire, références |
| `MEMORY.md` | Décisions, questions ouvertes, risques |
| `CONVENTIONS.md` | Normes de code, versionnage, commits, documentation |
| `JOURNAL.md` / `CHANGELOG.md` | Journal de bord / historique des versions |
| `AGENTS.md`, `CLAUDE.md` | Instructions pour agents IA |

## Contribution

Respecter `CONVENTIONS.md`. Toute modification fonctionnelle : tests, entrée `CHANGELOG.md`, entrée `JOURNAL.md`. Les essais du module RTC sur matériel réel sont particulièrement utiles.

## Licence

MIT — voir `LICENSE`. Composants tiers : `THIRD_PARTY_NOTICES.md`.
