# AGENTS — Instructions pour agents IA

S'applique à tout agent IA (Claude, Codex, Copilot, Cursor, etc.) intervenant sur CELESTIA.

## 1. Ordre des sources de vérité

1. Demande explicite de l'utilisateur dans la session.
2. `MEMORY.md` — décisions actées.
3. `CONTEXT.md` — périmètre, modèle temporel, architecture.
4. `CONVENTIONS.md` — normes.
5. Code et tests existants.

En cas de contradiction : s'arrêter et demander. Ne jamais trancher seul une question listée dans `MEMORY.md §2`.

## 2. Priorité absolue

L'exactitude du temps sur le long terme hors ligne (D-009) prime sur toute autre considération : ergonomie, performance, simplicité. Toute proposition qui la dégrade doit être signalée et soumise à l'utilisateur.

## 3. Démarrage de session

1. Lire `MEMORY.md`, puis la dernière entrée de `JOURNAL.md`.
2. Identifier les questions ouvertes touchées par la demande.
3. Annoncer en une phrase le travail prévu.

## 4. Règles impératives

### Temps
- Ne jamais utiliser `time.time()`, `datetime.now()`, `datetime.utcnow()` ni aucune lecture de l'horloge système, ni comme source, ni comme repli.
- Ne jamais utiliser le fuseau horaire Windows.
- Respecter la hiérarchie NTP > GPS USB (repli, D-057) > RTC externe > monotone (`CONTEXT.md §4.1`). Avec le module RTC, le GPS recale le module par logiciel (D-063) ; l'horloge retient la lecture de borne la plus étroite (D-066).
- Le port du récepteur GPS est lu uniquement ; aucune écriture vers le récepteur.
- Requêtes NTP uniquement par `timesource.sntp` (horodatage par le compteur monotone, D-039) ; jamais `ntplib`.
- Un seul compteur monotone : `timesource.counter.monotonic_ns` (D-060). Ne pas appeler `time.perf_counter_ns` directement pour dater un événement.
- L'horloge monotone ne sert qu'à interpoler entre deux fronts de seconde de la RTC, ou, sans RTC, depuis une synchro NTP obtenue dans le processus (D-021).
- Sans RTC ni synchro dans le processus : aucune heure courante. Sans ancre de la même session de démarrage, seul l'instant de la dernière synchronisation peut être affiché, figé et signalé comme tel (statut FIGÉ, D-059) ; sinon heure masquée, message « Synchronisation requise ». Aucun autre repli.
- Ne jamais écrire de fonctionnalité permettant de saisir ou modifier l'heure ou la date.
- Le décalage horaire (D-019) s'applique à l'affichage uniquement, jamais à la référence UTC.
- Ne jamais modifier l'horloge système Windows.
- Temps interne en nanosecondes entières (`int`, suffixe `_ns`).
- Toute valeur temporelle porte son échelle : `utc`, `tt`, `local`, `mono`, `rtc`.
- Toute heure affichée est accompagnée de son état et de son incertitude (`CONTEXT.md §4.4`).
- Module RTC dont l'oscillateur s'est arrêté (OSF) : son heure n'est affichée qu'en dernier recours, état NON VÉRIFIÉ, incertitude déclarée inconnue (D-078). Jamais présentée comme fiable.

### RTC, EEPROM et firmware
- L'écriture de la RTC et de l'EEPROM n'a lieu que dans `timesource.rtc`, après une synchro NTP validée **et** avec le cavalier présent (D-017, D-023). Une synchronisation GPS n'écrit jamais dans le module (D-063).
- Aucune écriture vers un port série avant qu'une trame valide du module y ait été reçue (détection passive, D-064).
- Le firmware refuse toute écriture sans cavalier. Cette vérification est matérielle, côté firmware ; aucune option logicielle ne la contourne.
- Aucune commande de débogage ou de maintenance ne doit permettre d'écrire la RTC autrement.
- Le protocole série est versionné ; tout changement incompatible incrémente la version MAJEURE.
- Firmware en C (Pico SDK, D-022) : horodatage du front 1 Hz par interruption, sans allocation dynamique dans le chemin d'interruption.

### Échelles de temps
- Conversions UTC ↔ TT uniquement via `astro.timescales`.
- Utiliser la table TAI − UTC embarquée. Aucune approximation de ΔT pour l'époque courante.
- Tout aller-retour UTC → TT → UTC doit être exact à la nanoseconde (test obligatoire).

### Astronomie
- Implémenter Meeus sans bibliothèque externe (pas d'`astropy`, `skyfield`, `ephem`).
- Instants d'équinoxes, solstices et phases : méthode itérative haute précision (D-018, `CONTEXT.md §6`). Les formules directes ch. 27 / 49 servent uniquement d'estimation initiale.
- Citer en docstring le chapitre et l'équation Meeus utilisés.
- Convertir systématiquement JDE (TT) → UTC avant affichage.
- Chaque fonction astronomique est testée contre une valeur de référence publiée, avec tolérance explicite.

### Interface
- Tout texte affiché est écrit en français dans le code et passé par `app.i18n.tr` ; sa traduction figure dans `app.i18n_en` (D-061). `tests/test_i18n.py` échoue si une traduction manque.
- Nombres et dates : `app.i18n.decimal`, `weekday`, `month`, `month_short`, `compass`.

### Formulaire
- Coordonnées et décalage : validation stricte des bornes (`CONTEXT.md §5`), persistance dans le fichier d'état.
- Ne jamais déduire un fuseau horaire des coordonnées.
- Position automatique : uniquement lue sur un récepteur GPS USB, à la demande de l'utilisateur, sans rien enregistrer avant validation (D-072). Aucun service de localisation en réseau (système d'exploitation, adresse IP).

### Dépendances
- Python autorisées : stdlib, `pyserial`, `dearpygui`, `pyinstaller`, `pytest`, `ruff`, `mypy` (`ntplib` retiré, D-039).
- Firmware : Pico SDK uniquement.
- Essais du firmware sur un Pico émulé (`firmware/emulation/`) : Node.js et `rp2040js`, version figée (D-076). Outils de test : rien n'en entre dans les fichiers publiés.
- Toute nouvelle dépendance : licence compatible MIT, impact sur la taille mesuré, validation utilisateur, consignation dans `MEMORY.md`.

### Architecture
- `astro` et `calendar` : fonctions pures, aucune E/S.
- `app` (console, interface Dear PyGui) ne dépend que de `timesource`, `astro`, `calendar` (D-050).
- Accès réseau et port série uniquement dans `timesource`.

## 5. Clôture de session (obligatoire)

1. Tests passants (`pytest`), lint propre (`ruff check`), typage propre (`mypy`) ; firmware compilé sans avertissement.
2. `JOURNAL.md` : nouvelle entrée datée, en tête.
3. `CHANGELOG.md` : ajout sous `[Unreleased]` si modification visible.
4. `MEMORY.md` : décisions prises, questions résolues ou nouvelles, risques.
5. `CONTEXT.md` : mise à jour si périmètre ou architecture modifiés.
6. Commit au format Conventional Commits.

## 6. Interdits

- Inventer une référence, une valeur astronomique ou une précision non mesurée.
- Présenter un chiffre d'exactitude sans mesure sur matériel réel.
- Supprimer ou réécrire l'historique de `JOURNAL.md`, `CHANGELOG.md`, `MEMORY.md`.
- Introduire du code mort, des `TODO` sans identifiant de question ou de risque associé.
- Contourner une contrainte C-01 à C-07 (`CONTEXT.md §3`).
- Annoncer une exactitude du module RTC avant mesure sur matériel réel (R-25, R-26).

## 7. Définition de « terminé »

Code typé et documenté, tests de référence passants, incertitude propagée jusqu'à l'affichage, taille de l'`.exe` mesurée si le build est concerné, documentation mise à jour.
