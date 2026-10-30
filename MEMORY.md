# MEMORY — CELESTIA

Registre persistant des décisions, questions ouvertes et risques. Toute décision nouvelle ou modifiée est consignée ici avec sa date. Une décision n'est jamais supprimée : elle est marquée « Remplacée par D-xxx ».

Dernière mise à jour : 2026-10-30

## 1. Décisions actées

| ID | Date | Décision | Origine |
|---|---|---|---|
| D-001 | 2026-10-09 | Langage : Python 3.11+ | Spécification |
| D-002 | 2026-10-09 | Licence : MIT | Spécification |
| D-003 | 2026-10-09 | Packaging : PyInstaller, fichier unique | Spécification |
| D-004 | 2026-10-09 | Astronomie : formules de Meeus, implémentation interne, sans bibliothèque externe | Spécification |
| D-005 | 2026-10-09 | Synchronisation : `ntplib` + horloge monotone | Spécification |
| D-006 | 2026-10-09 | Aucun réglage manuel de l'heure ou de la date | Spécification |
| D-007 | 2026-10-09 | Normes documentaires : SemVer 2.0.0, Keep a Changelog 1.1.0, Conventional Commits 1.0.0, PEP 8, fichiers AGENTS.md / CLAUDE.md | Choix utilisateur |
| D-008 | 2026-10-09 | Le projet est en phase de cadrage ; la documentation précède le code | Choix utilisateur |
| D-009 | 2026-10-09 | **Exigence prioritaire : exactitude maximale du temps sur le long terme hors ligne.** Toute décision d'architecture lui est subordonnée | Choix utilisateur |
| D-010 | 2026-10-09 | Référence de temps hors ligne : **RTC externe à quartz compensé en température (TCXO, type DS3231) sur pile, connectée en USB**. Elle est maîtresse hors ligne et survit aux redémarrages | Choix utilisateur (résout R-01) |
| D-011 | 2026-10-09 | Hiérarchie des sources : NTP (étalon) > RTC externe (maîtresse hors ligne) > horloge monotone (interpolation infra-seconde uniquement). L'horloge système Windows n'est jamais une source | Conséquence D-009 / D-010 |
| D-012 | 2026-10-09 | Calibration obligatoire : dérive de la RTC mesurée contre NTP sur plusieurs synchronisations, corrigée (registre de vieillissement + correction logicielle fine) ; incertitude estimée affichée en permanence | Choix utilisateur (résout Q-008) |
| D-013 | 2026-10-09 | Conversion TT ↔ UTC exacte : `TT = UTC + (TAI − UTC) + 32,184 s`, avec table des secondes intercalaires IERS embarquée et datée. Aucune approximation polynomiale de ΔT pour l'époque courante | Choix utilisateur |
| D-014 | 2026-10-09 | Formulaire de coordonnées géographiques (latitude, longitude WGS 84) ; l'hémisphère des saisons est déduit de la latitude | Choix utilisateur (résout Q-004) |
| D-015 | 2026-10-09 | GPS non retenu en v1.0 | Choix utilisateur (résout Q-005) |
| D-016 | 2026-10-09 | Module RTC : microcontrôleur à USB-CDC natif + DS3231. Référence proposée : Raspberry Pi Pico (RP2040). Le microcontrôleur horodate le front 1 Hz. Firmware MIT dans `firmware/` | Choix utilisateur (résout Q-010) |
| D-017 | 2026-10-09 | Écriture de la RTC (heure et registre de vieillissement) autorisée seulement si **deux conditions** sont réunies : synchro NTP validée côté logiciel **et** cavalier physique d'autorisation présent sur le module. Sans cavalier, le firmware refuse toute écriture | Choix utilisateur (résout Q-011) |
| D-018 | 2026-10-09 | Éphémérides haute précision : instants obtenus par itération sur la longitude apparente du Soleil (Meeus ch. 25 + ch. 32 VSOP87) et sur l'élongation Lune − Soleil (ch. 47) ; formules directes ch. 27 / 49 utilisées comme estimation initiale | Choix utilisateur (résout Q-012) |
| D-019 | 2026-10-09 | Heure affichée : UTC + décalage fixe saisi dans le formulaire, indépendant de Windows. Le décalage n'altère jamais la référence UTC et est toujours affiché (ex. « UTC+03:00 ») | Choix utilisateur (résout Q-003) |
| D-020 | 2026-10-09 | Interface : Dear PyGui | Choix utilisateur (résout Q-001) |
| D-021 | 2026-10-09 | Sans RTC et sans réseau : heure affichée seulement si une synchro NTP a eu lieu depuis le lancement du processus (interpolation monotone, état « NON VÉRIFIÉ » et incertitude croissante) ; sinon heure masquée avec le message « Synchronisation requise » | Choix utilisateur (résout Q-002) |
| D-022 | 2026-10-09 | Firmware RP2040 en C (Pico SDK) | Choix utilisateur (résout Q-013) |
| D-023 | 2026-10-09 | Calibration stockée sur le PC (fichier d'état) **et** dans l'EEPROM du module (AT24C32) quand elle est présente. En cas de divergence, la version la plus récente et horodatée en UTC prévaut. Sans EEPROM : PC seul. L'écriture en EEPROM suit la même règle que la RTC (D-017) | Choix utilisateur (résout Q-014) |
| D-024 | 2026-10-09 | Représentations des échelles : UTC = `UtcTime(days, tod_ns)` (jour UTC depuis 1970-01-01, ns dans le jour ; jour de 86 400 s + secondes intercalaires, 23:59:60 représentable) ; TAI = ns depuis 1970-01-01T00:00:00 TAI ; TT = ns depuis J2000.0 TT. Conversions en forme fermée, bijectives, sans itération | Implémentation (application de D-013) |
| D-025 | 2026-10-09 | Domaine de `astro.timescales` : UTC ≥ 1972-01-01 (début du système à secondes intercalaires). Avant : `TimescaleRangeError` | Implémentation (application de D-013) |
| D-026 | 2026-10-09 | JDE représenté par `JulianDay(day, fraction_ns)` (jour julien entier, ns depuis son midi) ; T et τ seuls calculés en `float`. TT utilisé comme argument TDB (\|TT − TDB\| < 2 ms) | Implémentation (application de CONTEXT §4.5) |
| D-027 | 2026-10-09 | Précise D-018 : VSOP87D de la Terre **complète** (2 425 termes, IMCCE) au lieu d'une version tronquée ; nutation IAU 1980 complète (106 termes, ERFA, BSD-3-Clause) au lieu des 63 termes de Meeus | Implémentation (D-009 : exactitude maximale ; coût mesuré 0,41 ms par position) |
| D-028 | 2026-10-09 | Longitudes rapportées à l'équinoxe de la date corrigées par la précession IAU 2000 (−0,29965"/siècle) et le biais de repère (−0,041775"). Écart du Soleil contre JPL Horizons : 0,11" → 0,034" | Choix utilisateur |
| D-029 | 2026-10-09 | Précise D-018 : estimation initiale des équinoxes et solstices par le mouvement moyen du Soleil depuis la longitude courante, au lieu des tables Meeus 27.A-C (non disponibles sous forme vérifiable dans le dépôt). Le résultat ne dépend que de `sun_apparent` ; racine acceptée à moins de 60 jours de l'estimation | Implémentation |
| D-030 | 2026-10-09 | Lune : théorie ELP2000-82B **complète** (37 872 termes, IMCCE) au lieu de la version tronquée de Meeus ch. 47 (≈ 10"). Portage de la routine officielle ELP82B_1, vérifié contre elle (écart 7 × 10⁻⁷ km) | Implémentation (D-009) |
| D-031 | 2026-10-09 | Lune apparente : ELP (origine inertielle J2000 sur l'écliptique de la date) + précession générale en longitude IAU 2006 (ERFA `eraP06e`) + temps de lumière géocentrique + nutation IAU 1980. La correction D-028 ne s'applique pas à la Lune (déjà incluse dans p_A IAU 2006) | Implémentation, mesurée contre JPL Horizons |
| D-032 | 2026-10-09 | Précise D-018 : phases principales obtenues par itération sur l'élongation apparente Lune − Soleil, et non par les séries de phases moyennes de Meeus ch. 49 ; mois synodique moyen (Meeus éq. 49.1) utilisé uniquement pour l'estimation initiale | Implémentation |
| D-033 | 2026-10-09 | Nom de phase affiché : phase principale (Nouvelle, Premier Quartier, Pleine, Dernier Quartier) dans les ±12 h de son instant ; sinon croissant / gibbeuse, croissante / décroissante | Implémentation — à confirmer par l'utilisateur |
| D-034 | 2026-10-09 | Solveur commun `astro.angle_events` (méthode de la sécante, tolérance 0,1 s) pour saisons et phases ; remplace la méthode de Newton à dérivée numérique (2 fois moins d'évaluations) | Implémentation |
| D-035 | 2026-10-09 | Validation 2026 → 2100 (exigée par le cahier des charges) contre JPL Horizons avec tolérances élargies au-delà d'octobre 2026 (orientation de la Terre prédite) ; mesure stricte maintenue sur 1975-2026 | Choix utilisateur |
| D-036 | 2026-10-09 | Dossier de travail Windows de l'utilisateur : dépôt Git dans `02-TRAVAIL/20261009-Celestia.Code` (noms internes exemptés de la convention de nommage du dossier) + archive `YYYYMMDD-Celestia.Depot-vXX-STATUT.zip` à chaque jalon ; règles du dossier (`AGENTS.md` racine) appliquées : arrivée par `00-ENTREE`, journalisation `LOG.md` et `06-DOCUMENTS/LOG-PROJET.md` | Choix utilisateur |
| D-037 | 2026-10-09 | Cahier des charges v1.0 (`00-ENTREE/Cahier des charges - Horloge autonome.docx`) intégré : contraintes C-08 à C-11, exigences d'interface (CONTEXT §2), validation 2026 → 2100 | Source utilisateur |
| D-038 | 2026-10-09 | Nom du logiciel : **CELESTIA** ; règle D-033 (nom de phase ±12 h) confirmée | Choix utilisateur (résout Q-015) |
| D-039 | 2026-10-09 | Client SNTP interne (RFC 5905, mode client) horodaté par le compteur monotone ; `ntplib` retiré car il horodate ses requêtes avec l'horloge système. Remplace la partie « ntplib » de D-005 | Implémentation (AGENTS.md §4) |
| D-040 | 2026-10-09 | Serveurs NTP : liste fixe `0.fr.pool.ntp.org`, `0.europe.pool.ntp.org`, `0.africa.pool.ntp.org`, `time.cloudflare.com`, `ntp.obspm.fr` ; aucun serveur qui étale les secondes intercalaires (Google, Amazon, Meta exclus). 4 requêtes par serveur espacées de 2 s, meilleur échantillon par serveur, médiane, rejet des faux-tickers, borne d'erreur conservatrice | Choix utilisateur (résout Q-006) |
| D-041 | 2026-10-09 | Sans RTC : resynchronisation toutes les 15 min si le réseau est disponible ; statut SYNCHRONISÉ jusqu'à 30 min après la dernière synchronisation, puis NON VÉRIFIÉ. Dérive du compteur monotone bornée à 100 ppm (hypothèse prudente) tant qu'elle n'est pas mesurée entre deux synchronisations distantes d'au moins 15 min | Implémentation |
| D-042 | 2026-10-09 | Fichier d'état `celestia-state.json` à côté de l'`.exe`, repli sur `%LOCALAPPDATA%\CELESTIA` si non inscriptible ; JSON lisible signé HMAC-SHA256 : une modification est détectée et le fichier ignoré. Aucune heure n'est stockée | Choix utilisateur (résout Q-007) |
| D-043 | 2026-10-09 | Tant que les coordonnées ne sont pas saisies : hémisphère Nord par défaut, avec avertissement à l'écran | Implémentation |
| D-044 | 2026-10-09 | Rafraîchissement de l'affichage : 30 Hz | Choix utilisateur (résout Q-009) |
| D-045 | 2026-10-09 | Affichage en deux étages : calculs astronomiques en tâche de fond (≈ 0,3 s, au plus toutes les 60 s ou au passage d'un événement), mise en forme légère à chaque image. Prototype console `python -m celestia` avant l'interface Dear PyGui | Implémentation |
| D-046 | 2026-10-09 | Coordonnées de référence fournies par l'utilisateur pour Sainte-Marie : latitude −16,83333°, longitude 49,91666° (fichier `06-DOCUMENTS/20261008-Coordonnees.Sainte.Marie-v01-FINAL.json` du dossier de travail), décalage UTC+03:00 | Source utilisateur |
| D-047 | 2026-10-09 | Durée de synchronisation bornée : 1,5 s d'attente par adresse, 2 adresses au plus par requête (celle qui a répondu en premier), aucune nouvelle requête après 10 s, soit au plus 13 s ; affichage unique (`--once`) attendant au plus 18 s, avec message explicite | Implémentation (retour d'essai) |
| D-048 | 2026-10-09 | Liste NTP révisée (complète D-040) : `time.cloudflare.com`, `0.mg.pool.ntp.org`, `1.mg.pool.ntp.org`, `2.mg.pool.ntp.org`, `0.pool.ntp.org` (joignables depuis Sainte-Marie), puis `0.fr`, `0.europe`, `0.africa.pool.ntp.org`, `ntp.obspm.fr` (conservés pour d'autres réseaux). `time.apple.com` et `time.windows.com` écartés (gestion des secondes intercalaires non documentée). Les échantillons dont les adresses partagent un réseau (IPv4 /24, IPv6 /48) comptent pour une seule source | Choix utilisateur (essai `--ntp-test` élargi) |
| D-049 | 2026-10-09 | Borne d'erreur NTP : intervalle de majorité (algorithme de Marzullo, principe de RFC 5905 §11.2.1) — du point le plus bas au plus haut couvert par au moins n // 2 + 1 intervalles [décalage ± borne] des serveurs retenus ; valide si la majorité des sources est juste. Repli sur la borne conservatrice (valide si une seule source est juste) quand aucune majorité ne se recouvre. Remplace la borne conservatrice systématique de D-040 | Choix utilisateur (essai v17 : ±298 ms → ±129 ms) |
| D-050 | 2026-10-10 | Interface Dear PyGui conforme à la maquette validée (écran principal, Réglages, démarrage « SYNCHRONISATION REQUISE ») : thème sombre, accent ambre, polices embarquées IBM Plex Sans et JetBrains Mono (OFL 1.1, ≈ 0,94 Mo) ; module `app.gui` (le paquet vide `ui` est retiré) ; `python -m celestia` ouvre l'interface, `--console` le prototype ; disque lunaire éclairé du côté réel selon l'hémisphère ; coordonnées saisies en degrés décimaux ou DMS | Choix utilisateur (maquette validée) |
| D-051 | 2026-10-10 | Fabrication : `tools/build_exe.py` (PyInstaller, fichier unique, sans console, `CELESTIA.exe`) ; polices et licences (MIT, ERFA, OFL) embarquées ; modules inutilisés exclus ; taille vérifiée contre C-02 à chaque build ; échec de l'interface signalé par boîte de message Windows | Implémentation (interface validée par l'utilisateur) |
| D-052 | 2026-10-10 | Logo : piste C « Croissant et instant » — croissant ambre (#E8B04B) formant un C, point clair (#E6E8EB) dans son ouverture, tuile sombre (#0E1116) ; logotype CELESTIA en IBM Plex Sans SemiBold espacé. Icône `.ico` (16 à 256 px, variantes épaissies en 16–48 px) et maître SVG générés par `tools/gen_icon.py` (bibliothèque standard seule) ; icône de l'exécutable, de la fenêtre et logo de l'en-tête | Choix utilisateur (3 pistes proposées) |
| D-053 | 2026-10-10 | Serveurs NTP non modifiables par l'utilisateur : liste fixe (D-040, D-048), toute évolution passe par une nouvelle version du logiciel. Motif : aucun risque d'ajout d'un serveur à étalement des secondes intercalaires ni de retrait des bonnes sources | Choix utilisateur |
| D-054 | 2026-10-10 | Fonctionnement hors ligne au lancement : après chaque synchronisation, l'« ancre » (identifiant de session de démarrage, compteur depuis le démarrage — veille comprise —, TAI, borne d'erreur) est écrite, signée HMAC, dans `celestia-sync.json` à côté du fichier d'état. Au lancement sans réseau, dans la même session de démarrage, l'horloge reprend depuis l'ancre : statut NON VÉRIFIÉ, incertitude croissante (100 ppm) ; nouvelle tentative NTP toutes les 2 min tant qu'aucune n'a réussi. Après un redémarrage du PC : heure masquée (seule l'horloge Windows, exclue, ou le module RTC permettraient de continuer). Assouplit D-006 (« aucune heure stockée ») : l'ancre est une heure stockée, protégée par signature (clé publique : falsifiable par un utilisateur déterminé) et acceptée seulement dans la session de démarrage où elle a été écrite | Demande utilisateur |
| D-055 | 2026-10-10 | Après un redémarrage du PC sans réseau ni module RTC : heure masquée (« SYNCHRONISATION REQUISE »). L'horloge de la carte mère (pile du BIOS) n'est pas utilisée : elle initialise l'horloge Windows et est réécrite par Windows (réglage manuel compris), illisible directement sans pilote noyau, précision ±1 à 9 s/jour. Le module RTC (D-011, D-017) couvre ce cas | Choix utilisateur |
| D-056 | 2026-10-10 | Retenus par l'utilisateur : (A) panneau « Ombre du gnomon » (affichage seul : direction de l'ombre depuis le nord vrai, longueur relative, azimut et hauteur du Soleil) ; (B) estimation solaire quand l'heure est masquée (date, hauteur du poteau, longueur d'ombre, côté est/ouest → « ESTIMATION SOLAIRE ± N min »), jamais enregistrée ni utilisée par l'horloge (D-006 maintenu) ; (C) récepteur GPS, type de matériel à arrêter. Calcul : `astro.horizon` (Meeus ch. 12, 13, 16, 22), écart mesuré contre JPL Horizons ≤ 11" en azimut et en hauteur (2026, Sainte-Marie et Paris) | Choix utilisateur |

| D-057 | 2026-10-10 | Récepteur GPS USB NMEA (type u-blox 7/8, sans PPS) retenu comme source de temps de repli quand NTP échoue ; révise D-015 (GPS non retenu en v1.0). `timesource.gps` : port série en lecture seule, trame RMC seule (UTC direct, statut A, somme de contrôle), horodatage du premier octet de chaque salve par le compteur monotone, intersection des intervalles de 3 salves consécutives, dates antérieures au 2026-10-01 rejetées (retournement de semaine GPS). Borne = latence de sortie supposée ≤ 500 ms + 20 ms de lecture (≈ ±260 ms), à remplacer par une mesure (`--gps-test`, R-23). Effet sur D-009 : heure absolue retrouvée sans réseau, y compris après un redémarrage du PC (cas D-055), sans dérive cumulée | Choix utilisateur |
| D-058 | 2026-10-10 | Maquettes A (panneau « Ombre du gnomon ») et B (estimation solaire) validées en l'état et intégrées à l'interface. Marge de l'estimation propagée sur les deux longueurs mesurées (hauteur et ombre) : ±3 min pour l'exemple de la maquette (±2 min affichés sur la maquette, calculés sur la seule ombre). Fenêtre portée à 1010 px de haut, limitée à la zone de travail de l'écran | Choix utilisateur |
| D-059 | 2026-10-30 | Après un redémarrage du PC sans réseau ni GPS : interface complète **figée à l'instant de la dernière synchronisation** (ancre `celestia-sync.json`, quelle que soit sa session de démarrage), statut « FIGÉ · DERNIÈRE SYNCHRO », bandeau explicite, heure en couleur atténuée et immobile, « temps écoulé : inconnu », incertitude = borne de l'ancre à cet instant ; durées relatives (« dans N jours », âge de la Lune) étiquetées « à l'instant figé », instants absolus (équinoxe/solstice, Nouvelle et Pleine Lune) conservés ; panneau Ombre masqué (il exige l'heure courante) ; estimation solaire et nouvelles tentatives NTP/GPS maintenues ; retour à l'heure vive dès qu'une source est obtenue. Aucune heure courante n'est déduite ni inventée (D-006, D-009 intacts) ; précise D-055 (heure courante masquée, instant figé affiché) et D-021 | Choix utilisateur (3 options proposées) |

## 2. Questions ouvertes

| ID | Question | Options | Impact |
|---|---|---|---|
| Q-016 | Rang du GPS USB par rapport au module RTC quand les deux seront présents | GPS avant RTC (absolu, sans dérive, ±0,26 s) ; RTC avant GPS (continu, µs à court terme, dérive ±2 ppm) ; RTC calibrée par le GPS | Hiérarchie `CONTEXT.md §4.1`, firmware |

### Questions résolues

| ID | Résolution | Date |
|---|---|---|
| Q-001 | Dear PyGui (D-020) | 2026-10-09 |
| Q-002 (formulation initiale) | Continuité après redémarrage assurée par la RTC externe (D-010). Reformulée pour le cas sans RTC | 2026-10-09 |
| Q-002 (reformulée) | Heure de session si synchro dans le processus, sinon masquée (D-021) | 2026-10-09 |
| Q-003 | UTC + décalage fixe (D-019) | 2026-10-09 |
| Q-004 | Formulaire de coordonnées (D-014) | 2026-10-09 |
| Q-005 | GPS non retenu en v1.0 (D-015) | 2026-10-09 |
| Q-008 | Calibration obligatoire (D-012) | 2026-10-09 |
| Q-010 | MCU USB-CDC + DS3231 (D-016) | 2026-10-09 |
| Q-011 | Protection logicielle + cavalier matériel (D-017) | 2026-10-09 |
| Q-012 | Éphémérides haute précision (D-018) | 2026-10-09 |
| Q-013 | Firmware en C, Pico SDK (D-022) | 2026-10-09 |
| Q-014 | Calibration PC + EEPROM du module (D-023) | 2026-10-09 |
| Q-006 | Liste fixe de 5 serveurs sans étalement (D-040) | 2026-10-09 |
| Q-007 | À côté de l'`.exe`, signé HMAC (D-042) | 2026-10-09 |
| Q-009 | 30 Hz (D-044) | 2026-10-09 |
| Q-015 | CELESTIA (D-038) | 2026-10-09 |

## 3. Risques

| ID | Risque | Gravité | Mesure |
|---|---|---|---|
| R-01 | Compteur monotone remis à zéro au redémarrage | Critique → **Maîtrisé si RTC présente** | D-010 ; sans RTC : D-021 |
| R-02 | Dérive de l'oscillateur de référence | Élevée | PC : n'intervient plus qu'à l'échelle d'une seconde (interpolation). RTC : ±2 ppm max non calibrée (0–40 °C), soit ≤ 0,173 s/jour ou ≈ 63 s/an ; réduite par calibration D-012 — résiduel à **mesurer**, non garanti |
| R-03 | Comportement du compteur en veille / hibernation | Moyenne | Réalignement sur la RTC au réveil ; détection de saut. Sans RTC : resynchronisation au réveil à prévoir dans l'interface |
| R-04 | Dépassement de 20 Mo (Dear PyGui) | Moyenne → **Faible** | Mesure dès le premier build ; exclusions PyInstaller. 2026-10-10, build Windows v21 : 10,39 Mo (10 889 566 octets), conforme C-02 ; build v22 : mémoire 61,4 + 6,8 Mo (deux processus) = 68,2 Mo, conforme C-08 (marge 12 Mo) ; démarrage « presque instantané », conforme C-09 |
| R-05 | Faux positifs antivirus (`--onefile`) | Moyenne | Build reproductible, signature à étudier |
| R-06 | Erreurs de conversion UTC / TT | Moyenne → **Faible** | D-013, D-024 ; tests aller-retour exacts, traversée des 27 secondes intercalaires, J2000.0 (`tests/test_timescales.py`) |
| R-07 | Seconde intercalaire publiée après la date de la table embarquée | Faible | Table datée (Bulletin C 72, expiration 2027-06-28), contrôlée contre `docs/references/Leap_Second.dat` ; `is_leap_table_valid` à exploiter par l'interface pour le signalement à l'écran |
| R-08 | Latence et gigue USB-série sur l'horodatage du front de seconde | Moyenne | Horodatage côté MCU (D-016), filtrage statistique, compensation de la latence fixe |
| R-09 | Pilote requis pour certains convertisseurs USB-série | Faible → **Maîtrisé** | USB-CDC natif (D-016) |
| R-10 | Épuisement de la pile de sauvegarde RTC | Faible | Lecture du drapeau OSF ; alerte et état « non vérifié » |
| R-11 | Variations thermiques hors 0–40 °C | Faible | Température lue sur le DS3231, journalisée et intégrée à l'incertitude |
| R-12 | Écriture malveillante de la RTC via le port série | Moyenne → **Faible** | D-017 (cavalier) ; reste possible pour qui a un accès physique au module |
| R-13 | Taille et temps de calcul des séries VSOP87 | Faible → **Maîtrisé** | Série complète (D-027) : 142 Ko de source, 0,41 ms par position (mesure du 2026-10-09) |
| R-14 | Décalage horaire mal saisi | Faible | Bornes −12:00 / +14:00, pas de 15 min, étiquette UTC±hh:mm toujours visible |
| R-15 | Dear PyGui requiert un GPU / pilote graphique compatible | Faible | Test sur matériel cible ancien ; message d'erreur explicite au démarrage |
| R-16 | Calibration divergente entre PC et EEPROM (changement de module ou de PC) | Faible | Identifiant unique du module stocké avec la calibration ; règle D-023 |
| R-17 | Avis de licence ERFA (BSD-3-Clause) absent d'une distribution binaire | Faible | `THIRD_PARTY_NOTICES.md` et `docs/references/erfa/ERFA_LICENSE` à joindre au `.exe` |
| R-18 | Dérive de ELP2000-82B (ajustée sur DE200) par rapport aux éphémérides modernes | Faible | Mesurée : ≤ 0,35" en 2026, ≤ 1,45" en 2100 (≤ 3,4 s sur une phase). Remplacement par ELP/MPP02 possible si nécessaire |
| R-19 | Démarrage < 2 s et RAM < 80 Mo (cahier des charges) | Moyenne | Partie astronomique mesurée : 0,48 s et 20 Mo (Linux, Python 3.11) ; à mesurer sur Windows avec l'interface et l'`.exe` |
| R-20 | Synchronisation NTP sur réseau réel | Moyenne | 2026-10-09, premier essai réel sous Windows (Sainte-Marie) : synchronisation réussie, 1 serveur retenu sur 5, incertitude ±118 ms. Cause probable des échecs : seule la première adresse DNS était essayée (IPv6 non routée) — corrigé (IPv4 d'abord, chaque adresse essayée). Diagnostic par serveur ajouté. Deuxième essai : synchronisation non terminée dans les 30 s (régression du correctif) — durée bornée (D-047). Troisième essai : synchronisation en 13 s, seul time.cloudflare.com répond (aller-retour 39 ms, borne ±124 ms dont ≈ 104 ms annoncés par le serveur) ; pool.ntp.org (fr, europe, africa) et ntp.obspm.fr muets. Test par adresse (`--ntp-test`) ajouté pour localiser le blocage. Résultat : 13 adresses sur 15 muettes (pool fr/europe/africa, obspm), seules les 2 adresses Cloudflare répondent (±128 ms dont ±106 ms côté serveur) : blocage probable sur le chemin local. Test élargi : aucune interception (adresse de contrôle muette), réponses tout-ou-rien (filtrage, pas de perte) ; joignables : Cloudflare, Apple, Microsoft, pool mondial et zone mg (dont 41.204.120.137 et 196.192.32.7) ; muets : NIST, PTB, NPL, zones mu, re, za. Tous les serveurs proches annoncent ≈ 200 ms de délai racine : la borne reste ≈ ±120 ms. Liste révisée (D-048). Essai v15 : adresse mal attribuée (dernière réponse au lieu de l'échantillon retenu), deux échantillons Cloudflare comptés comme 2 serveurs — corrigé (adresse portée par l'échantillon). Essai v16 : les 5 noms joignables convergeaient vers Cloudflare (1 source) — adresses réparties par réseau avant les requêtes. Essai v17 : 3 sources indépendantes (Cloudflare, 196.192.32.7, 41.204.120.137), borne ±298 ms par la règle conservatrice → règle de majorité (D-049). Essai v18 : 3 sources, ±171 ms (majorité −170 à +126 ms) — synchronisation validée sur le réseau réel |
| R-21 | Borne de dérive supposée (100 ppm) avant mesure | Faible | Remplacée par la dérive mesurée après 15 min ; à confronter à une mesure réelle sur le PC cible |
| R-22 | Compteur de démarrage Windows (interrupt time) pendant la veille prolongée : dérive non mesurée ; identifiant de session `BootId` (registre) à confirmer sur la machine cible | Moyenne | Hypothèse 100 ppm ; essai réel : fermer CELESTIA, couper le réseau, relancer ; comparer après une veille |
| R-23 | Latence de sortie NMEA du récepteur GPS non mesurée (hypothèse ≤ 500 ms) | Moyenne | Mesure contre NTP : `python -m celestia --gps-test` avec réseau et récepteur branché ; ajuster `GPS_LATENCY_MAX_NS` sur la valeur mesurée (avec marge) |
| R-24 | Lecture de l'affichage figé comme une heure courante | Faible | Statut distinct, bandeau, heure atténuée et immobile, millisecondes masquées, mention « à l'instant figé » sur chaque durée relative (D-059) |

## 4. Faits techniques établis

- `time.perf_counter_ns()` : horloge monotone haute résolution (QPC), référence indéfinie, valable uniquement au sein d'un processus.
- `TAI − UTC = 37 s` depuis le 2017-01-01 ; `TT − UTC = 69,184 s`.
- IERS Bulletin C 72 (juillet 2026) : aucune seconde intercalaire annoncée ; fichier `Leap_Second.dat` valide jusqu'au 2027-06-28.
- J2000.0 (2000-01-01T12:00:00 TT) = 2000-01-01T11:58:55,816 UTC.
- Sensibilité : 1" de longitude solaire ≈ 24 s sur l'instant d'un équinoxe ou d'un solstice.
- Écart mesuré du Soleil apparent contre JPL Horizons (DE441, 1975-2026) : ≤ 0,034" en longitude, ≤ 0,020" en latitude, ≤ 6,3 × 10⁻⁸ ua (D-028).
- Lune apparente contre JPL Horizons (120 dates 1975-2100) : longitude ≤ 0,35" (1975-2026), ≤ 1,45" (2100) ; latitude ≤ 0,12" ; distance géométrique ≤ 0,044 km (≤ 0,19 km en 2100).
- Phases contre JPL Horizons (616 instants 1976-2100) : ≤ 0,72 s (1976-2026), ≤ 3,43 s (2026-2100). Fraction illuminée : ≤ 0,003 point de %.
- La « delta » des tables observateur de Horizons (quantité 20) s'écarte de jusqu'à 40 km de la distance géométrique ; la distance de la Lune se compare à la table de vecteurs.
- Sensibilité : 1" d'élongation ≈ 2 s sur l'instant d'une phase.
- Liaison depuis Sainte-Marie (Madagascar), premier essai NTP réel : aller-retour de l'ordre de 236 ms, donc borne d'erreur NTP d'environ ±118 ms par serveur (la borne vaut au moins la moitié de l'aller-retour, quelle que soit la qualité du serveur).
- Instants des équinoxes et solstices contre JPL Horizons (203 événements, 1976-2026) : erreur ≤ 0,80 s. L'API USNO « Earth's Seasons » (à la minute) s'écarte jusqu'à 41 s : contrôle de cohérence seulement.
- Résultats Meeus (ch. 27, 49) exprimés en JDE (TT).
- `|UT1 − UTC| < 0,9 s` : négligeable devant l'exactitude des formules Meeus utilisées.
- 1 ppm de dérive ≈ 0,0864 s par jour ≈ 31,6 s par an.
- DS3231 : exactitude ±2 ppm de 0 à 40 °C, registre de vieillissement (pas typique ≈ 0,1 ppm), sortie 1 Hz, capteur de température, drapeau OSF.
- Les modules DS3231 courants intègrent souvent une EEPROM AT24C32 ; sa présence n'est pas garantie et doit être détectée.
- `float` 64 bits sur un jour julien (~2,46 × 10⁶) : résolution ≈ 40 µs ; insuffisant pour des allers-retours exacts → temps interne en `int` nanosecondes.
