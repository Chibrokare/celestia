# Changelog

Toutes les modifications notables de ce projet sont consignées dans ce fichier.

Format : [Keep a Changelog 1.1.0](https://keepachangelog.com/fr/1.1.0/).
Versionnage : [Semantic Versioning 2.0.0](https://semver.org/lang/fr/).

## [Unreleased]

## [0.31.1] - 2026-12-27

### Fixed
- Fenêtre à l'ouverture : elle n'était pas centrée (placée à 100 px du coin de l'écran, elle dépassait en bas sur un écran de 1080 lignes) et sa hauteur ne tenait pas compte de la barre de titre de Windows, d'où une barre de défilement dès le lancement. Sous Windows, la fenêtre est désormais centrée dans la zone de travail de l'écran (hors barre des tâches) ; sa hauteur contient tout l'écran principal sans défilement, et grandit d'elle-même si un avertissement ajoute une ligne. Une fenêtre réduite par l'utilisateur est laissée telle quelle.

## [0.31.0] - 2026-12-27

### Changed
- Module RTC dont l'oscillateur s'est arrêté (pile de sauvegarde vidée, drapeau OSF) : son heure n'est plus masquée. Quand CELESTIA n'a aucune autre source, elle est affichée avec l'état « NON VÉRIFIÉ », l'incertitude déclarée inconnue, tous les chiffres atténués et un avertissement : elle retarde d'une durée inconnue (D-078, remplace D-067). Toute synchronisation passe avant elle ; une heure antérieure à la dernière calibration du module n'est pas affichée.
- `README` : lien vers la politique de signature de code.

## [0.30.3] - 2026-12-27

### Fixed
- Firmware du module RTC, version 1.0.1. Après une mise à l'heure, la version 1.0.0 pouvait émettre un front de l'ancienne heure daté avec la nouvelle (capté pendant que la commande attendait son instant) ; et, quand le premier front de la nouvelle heure arrivait plus de 1,5 s après le dernier de l'ancienne, une trame « DS3231 absent » (drapeau 8), après laquelle le module restait sans calibration jusqu'à la synchronisation suivante. Le logiciel écartait déjà le premier cas. Défaut trouvé par l'exécution du firmware sur un Raspberry Pi Pico émulé ; aucun module réel n'a été essayé (R-25).

### Added
- Essais du firmware compilé sur un Raspberry Pi Pico émulé (`firmware/emulation/`, `tests/test_firmware_emulated.py`) : le fichier `celestia-fw.uf2` est exécuté tel quel, avec un DS3231 et une EEPROM AT24C32 modélisés d'après leurs fiches techniques, et piloté par `timesource.rtc` de la détection à la lecture de l'heure après trois jours sans alimentation. Portée et limites : `firmware/emulation/README.md`. Aucun chiffre d'exactitude n'en est tiré.

### Changed
- Publication et envois de code : le firmware fabriqué est exécuté sur le module émulé ; la publication n'a pas lieu si ces essais échouent.

## [0.30.2] - 2026-12-27

### Fixed
- Exécutable Linux (fichier unique et variante dossier) : il ne s'ouvrait pas sur un système plus récent que celui de sa fabrication (constaté sur Ubuntu 24.04 avec les fichiers de la version 0.30.1 : « No GLXFBConfigs returned », aucune fenêtre). La bibliothèque C++ de la machine de fabrication, embarquée, empêchait le chargement des pilotes graphiques du système ; elle n'est plus embarquée (`libstdc++`, `libgcc_s`). **Les fichiers Linux de la version 0.30.1 sont à remplacer par ceux-ci.**

### Changed
- Avant toute publication, et à chaque envoi de code, l'exécutable Linux fabriqué est lancé sur Ubuntu 22.04 et 24.04 ; la publication n'a pas lieu s'il ne reste pas ouvert.

## [0.30.1] - 2026-12-27

### Fixed
- Exécutable Linux : symboles de débogage retirés des bibliothèques embarquées. Sur les machines de publication, la bibliothèque de l'interpréteur Python les contenait et l'exécutable atteignait 22,31 Mo, au-dessus de la limite de 20 Mo (C-02) ; la publication de la version 0.30.0 a échoué pour cette raison et n'a produit aucun fichier.

### Changed
- La fabrication des exécutables Windows et Linux est contrôlée à chaque envoi de code (taille comprise), plus seulement le jour d'une publication.

## [0.30.0] - 2026-12-27

### Added
- Réglages : bouton « Position du récepteur GPS ». Il lit la latitude et la longitude sur un récepteur GPS USB (trame RMC, port en lecture seule, médiane de trois positions concordantes) et remplit les zones de saisie ; rien n'est enregistré avant « Enregistrer », rien n'est envoyé sur le réseau (D-072). Sans récepteur, la saisie manuelle reste inchangée.
- `README.md` : section « What is displayed », logo.

### Changed
- Page du dépôt en anglais par défaut : `README.md` est la version anglaise, `README.fr.md` la version française (D-071).
- La boîte Réglages reste dans la fenêtre sur un écran bas (son contenu défile).
- Dépôt public : <https://github.com/Chibrokare/celestia> (D-070).

### Fixed
- Typage sous Windows du compteur `CLOCK_BOOTTIME` (`timesource.counter.boottime_ns`) ; test de console indépendant de la console de la machine de test. Sans effet sur le fonctionnement.
- Panneau « Ombre du gnomon » : la note sur le nord vrai n'est plus coupée à droite quand la fenêtre est plus étroite ou plus basse que prévu (écran 1080p avec barre des tâches).

## [0.29.0] - 2026-12-26

### Added
- Module RTC, côté logiciel (`timesource.rtc`, `rtc_protocol`, `rtc_calibration`) : détection passive du module (aucune écriture vers un port non reconnu), datation de chaque front 1 Hz par un échange de compteurs, heure donnée dès le lancement hors ligne et après redémarrage du PC ; états « RTC CALIBRÉE » et « RTC NON CALIBRÉE » ; mise à l'heure, registre de vieillissement et EEPROM écrits seulement après une synchronisation NTP et avec le cavalier ; calibration sur le PC (`celestia-rtc.json`, signé) et dans l'EEPROM ; recalage par le récepteur GPS quand NTP est injoignable, sans écriture dans le module (Q-016).
- Firmware du module RTC (`firmware/`, C11, Pico SDK 2.1.1) : protocole série version 1.0 (`firmware/PROTOCOL.md`), refus matériel de toute écriture sans cavalier, compteur de génération ; cœur portable testé sur l'hôte contre un DS3231 et une EEPROM simulés ; `celestia-fw.uf2` compilé sans avertissement.
- Guide du module : pièces, câblage, mise en service (`docs/MODULE-RTC.md`, `docs/RTC-MODULE.en.md`).
- Interface en français et en anglais : choix dans « Réglages », conservé dans le fichier d'état ; par défaut la langue du système ; option `--lang fr|en`.
- Chiffres de l'heure plus fins que l'incertitude affichés atténués (interface) ou en demi-teinte (console).
- Linux x86-64 : exécutable, dossier de repli `$XDG_DATA_HOME/celestia`, compteur monotone insensible à la mise en veille (`CLOCK_BOOTTIME`).
- Diagnostic `--rtc-test` ; panneau « Détail des sources de temps » (serveurs NTP, GPS, module RTC).
- Fabrication : ressource de version Windows, variante « dossier » (`--folder`), empreinte SHA-256 ; flux de publication GitHub Actions (exécutables Windows et Linux, firmware, `SHA256SUMS.txt`, attestation de provenance) ; `docs/VERIFICATION.md`, `CODE_SIGNING_POLICY.md`.
- `README.en.md` ; version déclarée (`celestia.__version__`, `pyproject.toml`).

### Changed
- L'horloge retient, entre le module RTC et la dernière synchronisation interpolée par le compteur du PC, la lecture dont la borne d'erreur est la plus étroite.
- Fichier d'état version 2 (champ `language`) ; les fichiers version 1 restent lus.
- Compteur monotone unique (`timesource.counter`) pour NTP, GPS, RTC et l'interpolation.
- Intégration continue : Windows et Linux, tests et compilation du firmware.
- Exécutable fabriqué sans compression UPX.
- « Détail des serveurs NTP » renommé « Détail des sources de temps ».

### Fixed
- Réglages : rouvrir puis enregistrer arrondissait les coordonnées à 6 chiffres significatifs (−16,83333 devenait −16,8333).
- Test de l'icône indépendant de la bibliothèque de compression de la machine.

## [0.28.0] - 2026-10-30

### Added
- Affichage figé après un redémarrage du PC sans réseau ni GPS : interface complète à l'instant de la dernière synchronisation conservée (statut « FIGÉ · DERNIÈRE SYNCHRO », bandeau, heure atténuée et immobile, durées « à l'instant figé », panneau Ombre masqué) jusqu'à une nouvelle synchronisation (D-059) ; console : mêmes libellés.
- Récepteur GPS USB (NMEA, `timesource.gps`) : synchronisation de repli quand NTP échoue, sans réseau et après redémarrage ; source affichée « GPS USB (COMx) » ; test `--gps-test` (latence mesurée contre NTP).
- Panneau « Ombre du gnomon » : rose des vents (poteau vu de dessus, ombre, Soleil), direction de l'ombre en degrés et point cardinal, longueur relative, azimut et hauteur du Soleil.
- « Estimer l'heure au soleil (sans réseau) » quand l'heure est masquée : date, hauteur du poteau, longueur d'ombre, précision, côté → estimation ± marge, midi solaire ; jamais utilisée par l'horloge.
- `astro.horizon` : position locale du Soleil (azimut, hauteur réfractée), ombre d'un poteau vertical, estimation de l'heure à partir d'une ombre mesurée ; références JPL Horizons (écart ≤ 11″).
- Lancement hors ligne : reprise sur la dernière synchronisation conservée dans la même session de démarrage (`timesource.anchor`, statut NON VÉRIFIÉ) ; nouvelles tentatives NTP toutes les 2 min tant qu'aucune n'a réussi.
- `tools/build_exe.py` affiche les tailles d'icône intégrées à l'exécutable.
- Logo CELESTIA (croissant et instant) : icône de l'exécutable et de la fenêtre, logo de l'en-tête, maître SVG ; générateur `tools/gen_icon.py`.
- `tools/build_exe.py` : fabrication de `CELESTIA.exe` (PyInstaller, fichier unique) avec contrôle de la taille (C-02).
- Interface Dear PyGui (`python -m celestia`) conforme à la maquette validée : heure, état et incertitude, date et progression de l'année, panneaux Soleil et Lune, formulaire « Réglages » (coordonnées décimales ou DMS, décalage), écran de démarrage, détail des serveurs NTP ; polices IBM Plex Sans et JetBrains Mono (OFL 1.1).
- Documentation de cadrage : `README.md`, `CONTEXT.md`, `MEMORY.md`, `AGENTS.md`, `CLAUDE.md`, `CONVENTIONS.md`, `JOURNAL.md`, `CHANGELOG.md`.
- Spécification du module RTC externe : RP2040 en USB-CDC + DS3231, horodatage matériel du front 1 Hz, firmware C (Pico SDK).
- Spécification de la protection en écriture de la RTC et de l'EEPROM : synchro NTP validée et cavalier physique.
- Spécification de la calibration de dérive, de son double stockage (PC + EEPROM du module) et de l'affichage de l'incertitude.
- Spécification du formulaire : coordonnées géographiques, libellés de saisons par hémisphère, décalage horaire fixe.
- Spécification des éphémérides haute précision (itération sur longitudes apparentes, VSOP87 tronquée).
- Spécification du comportement sans module RTC : heure de session, sinon masquée.
- Conventions de code C pour le firmware.
- Structure du dépôt : paquets `timesource`, `astro`, `calendar`, `ui` ; `pyproject.toml` ; dépendances figées ; licence MIT ; CI Windows (Python 3.11 et 3.13).
- `calendar.gregorian` : arithmétique grégorienne exacte sur numéros de jour.
- `astro.constants` : table TAI − UTC de l'IERS (Bulletin C 72, valide jusqu'au 2027-06-28), TT − TAI, époque J2000.0.
- `astro.timescales` : conversions exactes UTC ↔ TAI ↔ TT, seconde intercalaire 23:59:60 représentable, indicateur de validité de la table.
- Copie de référence IERS `docs/references/Leap_Second.dat`, contrôlée par les tests.
- `astro.julian` : jour julien des éphémérides exact, siècles et millénaires juliens.
- `calendar.gregorian` : jour de la semaine, jour de l'année.
- `astro.vsop87_earth` : séries VSOP87D complètes de la Terre, et leur générateur `tools/gen_vsop87_earth.py`.
- `astro.nutation` : nutation IAU 1980 complète et correction d'équinoxe IAU 2000.
- `astro.sun` : position géométrique et apparente du Soleil ; écart mesuré contre JPL Horizons ≤ 0,034" en longitude (1975-2026).
- `THIRD_PARTY_NOTICES.md` : avis de licence des données incorporées (ERFA, BSD-3-Clause).
- `astro.moon` : position apparente de la Lune, théorie ELP2000-82B complète ; écart mesuré contre JPL Horizons ≤ 0,35" (1975-2026), ≤ 1,45" (2100).
- `astro.lunar_phases` : instants des phases principales (≤ 0,72 s jusqu'en 2026, ≤ 3,4 s en 2100), fraction illuminée, âge, nom de la phase.
- `astro.angle_events` : solveur d'instants commun (méthode de la sécante).
- `tools/gen_elp82b.py` et sources ELP2000-82B de l'IMCCE dans `docs/references/elp82b/`.
- `calendar.year` : heure affichée (UTC + décalage fixe, seconde intercalaire « :60 »), progression exacte de l'année.
- `timesource.sntp` : client SNTP (RFC 5905) horodaté par le compteur monotone, sans lecture de l'horloge système.
- `timesource.ntp` : synchronisation sur 5 serveurs sans étalement des secondes intercalaires, rejet des faux-tickers.
- `timesource.clock` : horloge de référence, statuts SYNCHRONISÉ / NON VÉRIFIÉ / SYNCHRONISATION REQUISE, incertitude, dérive mesurée.
- `timesource.state` : réglages (coordonnées, décalage) en JSON signé HMAC, à côté de l'`.exe`.
- `app.display` et prototype console `python -m celestia`.
- Diagnostic NTP par serveur dans la console (aller-retour, borne, écart, raison d'échec).
- `python -m celestia --ntp-test` : test de chaque adresse de chaque serveur NTP ; borne d'erreur décomposée (trajet / serveur), strate, adresse IP.
- `--ntp-test SERVEUR…` : test d'une liste de serveurs ou d'adresses quelconque, 3 requêtes par adresse, délai et dispersion racine séparés.
- `astro.seasons` : instants des équinoxes et solstices (écart mesuré contre JPL Horizons ≤ 0,80 s, 1976-2026), saison courante selon l'hémisphère.

### Changed
- `python -m celestia` ouvre l'interface graphique ; le prototype console passe sous `--console`.
- Borne d'erreur NTP : intervalle de majorité (Marzullo, RFC 5905 §11.2.1, D-049) au lieu de la pire borne.
- Liste NTP révisée (9 serveurs, D-048) ; une seule source comptée par réseau (IPv4 /24, IPv6 /48).
- Modèle temporel : hiérarchie NTP > RTC > monotone ; l'horloge monotone est limitée à l'interpolation infra-seconde.
- Conversion TT ↔ UTC : table des secondes intercalaires IERS embarquée, sans approximation de ΔT.
- Heure affichée : UTC + décalage fixe, sans recours au fuseau Windows.
- Interface : Dear PyGui retenu.
- `astro.seasons` utilise le solveur commun `astro.angle_events` (sécante au lieu de Newton).

### Fixed
- Icône de `CELESTIA.exe` visible dans l'Explorateur (entrées bitmap classiques jusqu'à 128 px).
- La fenêtre s'agrandit pour afficher le détail des serveurs NTP sans défilement.
- Détail des serveurs NTP : retour à la ligne au lieu de lignes tronquées.
- Titre de la fenêtre sous Windows : « CELESTIA - Horloge astronomique » au lieu de caractères mal encodés.
- Prototype console sous Windows : l'écran est effacé au lieu d'afficher `←[2J←[H`.
- Synchronisation NTP : chaque serveur commence par une adresse d'un réseau non encore utilisé (les noms du pool ne convergent plus tous vers Cloudflare).
- Diagnostic et dédoublonnage NTP : l'adresse attribuée à un serveur est celle de la réponse retenue, plus la dernière adresse ayant répondu.
- Client SNTP : chaque adresse résolue est essayée, IPv4 d'abord (la première adresse pouvait être une IPv6 non routée).
- Synchronisation bornée à 13 s ; l'affichage unique annonce l'attente, signale une synchronisation non terminée et détaille chaque serveur même en cas d'échec total.

### Removed
- GPS retiré du périmètre v1.0.
- Dépendance `ntplib` (horodate avec l'horloge système).
- CustomTkinter retiré des options d'interface.
