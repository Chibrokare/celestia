# JOURNAL — CELESTIA

Journal de bord. Une entrée par session, la plus récente en tête. Aucune entrée n'est modifiée a posteriori.

Modèle :
```
## AAAA-MM-JJ — <titre>
- Objectif :
- Réalisé :
- Décisions : D-xxx
- Questions ouvertes / résolues : Q-xxx
- Risques : R-xxx
- Build : taille .exe (si applicable)
- Prochaine étape :
```

---

## 2026-12-27 — Fenêtre de la v0.31.1 vérifiée sous Windows
- Essai par l'utilisateur de l'exécutable Windows publié 0.31.1 (écran 1920 × 1080) : la fenêtre s'ouvre au centre de l'écran, sans barre de défilement. La correction D-080 est confirmée sur cette machine.
- Limites : non vérifié à une mise à l'échelle de l'affichage supérieure à 100 % ni sur un écran plus petit ; sous Linux, la fenêtre n'est pas centrée par CELESTIA.
- Risques : R-29 mis à jour.
- Prochaine étape : matériel du module RTC ; demande SignPath quand le dépôt aura des preuves d'usage.

## 2026-12-27 — Version 0.31.1 publiée et contrôlée
- Étiquette `v0.31.1` poussée par l'utilisateur (après récupération de la correction sur son PC) ; `release.yml` passé en entier. Version publiée, marquée « Latest » : <https://github.com/Chibrokare/celestia/releases/tag/v0.31.1>.
- Fichiers publiés : `CELESTIA-windows-x64.exe` 11,58 Mo (12 147 743 octets), `CELESTIA-linux-x86_64` 11,88 Mo (12 455 176 octets), variantes dossier (11,72 Mo et 11,89 Mo compressées), `celestia-fw.uf2` 82 944 octets, `SHA256SUMS.txt`. C-02 conforme.
- Contrôle des fichiers téléchargés : cinq empreintes conformes à `SHA256SUMS.txt` ; attestation de provenance présente pour l'exécutable Windows, l'exécutable Linux et le firmware ; ressource de version 0.31.1 dans l'exécutable Windows ; firmware 1.0.1 inchangé (même empreinte que la 0.30.3) ; fichier unique et variante dossier Linux lancés ici sur Ubuntu 24.04 (affichage virtuel), restés ouverts.
- Empreintes : Windows `a5e27fcaf7a8b8ff2b4793030f2d4da25d8931f5f2df000cbc474aebad8448e9` ; Linux `d6ed12b2c54a44f253edf5842fe19b347a912d05ab5dfaf661867a9939d00a4b` ; firmware `6645299202e083aa78ee1b2e3e48732f9752d93789af246a1db8d0dd382864c2`.
- Limites : le centrage et la hauteur de la fenêtre (D-080) ne sont **pas encore vérifiés sous Windows** : essai de l'utilisateur attendu ; exécutables non signés (R-05).
- Risques : R-04 mis à jour.
- Prochaine étape : essai de l'exécutable Windows 0.31.1 par l'utilisateur.

## 2026-12-27 — Fenêtre centrée et sans barre de défilement à l'ouverture (v0.31.1)
- Retour d'essai de l'utilisateur (v0.31.0, Windows, écran 1920 × 1080, capture d'écran) : exécutable fonctionnel ; fenêtre non centrée, trop basse de peu, barre de défilement dès l'ouverture.
- Cause : la fenêtre était créée à la position par défaut de la bibliothèque (100 ; 100) avec une hauteur extérieure de 1010 px : elle dépassait le bas d'un écran de 1080 lignes, et la barre de titre et les bordures de Windows (39 px) laissaient 971 px au contenu, qui en demandait 1000.
- Correction (D-080) : fenêtre centrée dans la zone de travail sous Windows ; taille extérieure 1120 × 1026 ; marge verticale de la fenêtre 22 → 14 px (contenu : 986 px) ; hauteur suivie quand le contenu grandit, fenêtre remontée si elle sortirait de la zone de travail ; une fenêtre réduite par l'utilisateur n'est pas agrandie.
- Vérification : 2 229 tests passants et 12 ignorés, couverture 100 % ; ruff et `mypy --strict` propres (Linux et `--platform win32`) ; sous affichage virtuel, zone utile de 987 px : aucun défilement, détail des sources ouvert puis refermé (987 → 1060 → 987 px), fenêtre de 940 px agrandie à 986 px ; rendu contrôlé par capture.
- Limites : **non vérifié sous Windows** (centrage et épaisseur réelle de la barre de titre : à confirmer par l'utilisateur) ; à une mise à l'échelle de l'affichage supérieure à 100 %, ou sur un écran de moins de 1066 lignes utiles, la barre de défilement reste possible ; sous Linux, la fenêtre n'est pas centrée par CELESTIA.
- Effet sur D-009 : aucun (affichage seulement).
- Décisions : D-080.
- Build : non refabriqué ici ; taille contrôlée par `tests.yml` à l'envoi.
- Prochaine étape : étiquette `v0.31.1` par l'utilisateur, puis essai de l'exécutable Windows.

## 2026-12-27 — Version 0.31.0 publiée et contrôlée
- Étiquette `v0.31.0` poussée par l'utilisateur ; `release.yml` passé en entier (essais du firmware sur le module émulé, lancements Linux sur Ubuntu 22.04 et 24.04). Version publiée, marquée « Latest » : <https://github.com/Chibrokare/celestia/releases/tag/v0.31.0>.
- Fichiers publiés : `CELESTIA-windows-x64.exe` 11,58 Mo (12 147 026 octets), `CELESTIA-linux-x86_64` 11,88 Mo (12 455 240 octets), variantes dossier (11,72 Mo et 11,89 Mo compressées), `celestia-fw.uf2` 82 944 octets, `SHA256SUMS.txt`. C-02 conforme.
- Contrôle des fichiers téléchargés : cinq empreintes conformes à `SHA256SUMS.txt` ; attestation de provenance présente pour l'exécutable Windows, l'exécutable Linux et le firmware ; ressource de version 0.31.0 dans l'exécutable Windows ; firmware 1.0.1, identique octet pour octet à celui de la 0.30.3 (déjà essayé sur le module émulé) ; fichier unique et variante dossier Linux lancés ici sur Ubuntu 24.04 (affichage virtuel), restés ouverts ; `libstdc++` absente du dossier.
- Empreintes : Windows `6fdaa053da9bdb301b54b7a3b3688c26833d2d34d94a789f3b256a49c32da7f1` ; Linux `2110ce73e011e29a690d76845b356ed07e3c29b0ec5609f2a852f089887735e1` ; firmware `6645299202e083aa78ee1b2e3e48732f9752d93789af246a1db8d0dd382864c2`.
- Limites : l'exécutable Windows 0.31.0 n'a pas été lancé ; l'affichage « heure douteuse » (D-078) n'a été vu que par les tests, la simulation et un rendu de contrôle, jamais avec un module réel (R-25) ; exécutables non signés (R-05).
- Risques : R-04 mis à jour.
- Prochaine étape : matériel du module RTC ; demande SignPath quand le dépôt aura des preuves d'usage.

## 2026-12-27 — Module à la pile vide : heure douteuse affichée (D-078) ; SignPath différé ; version 0.31.0
- Objectif (utilisateur) : « fiable, mais qui rende service : une heure même hors ligne, hors GPS ». Trois choix fermés proposés.
- Décisions de l'utilisateur : après redémarrage sans réseau, GPS ni module, l'horloge du PC reste exclue (D-055 confirmée, D-079) ; module dont l'oscillateur s'est arrêté : heure affichée, marquée douteuse (D-078, remplace D-067) ; demande SignPath différée jusqu'à des preuves d'usage (D-079).
- Exécutable Windows 0.30.3 lancé par l'utilisateur : fonctionnel.
- Réalisé : `RtcReading.doubtful` et `ClockReading.doubtful` ; `timesource.rtc.reading` donne l'heure d'un module au drapeau OSF levé s'il a une calibration et si cette heure n'est pas antérieure à la calibration ; `ReferenceClock.read` ne la retient que sans synchronisation et si elle n'est pas antérieure à l'instant figé ; affichage : NON VÉRIFIÉ, « incertitude inconnue », tous les chiffres atténués, avertissement ; 5 textes traduits. Firmware inchangé (1.0.1).
- Effet sur l'exactitude long terme (D-009), signalé avant le choix : dans ce seul cas, une heure est affichée sans borne d'erreur ; elle peut retarder de plusieurs heures ou jours. Les états vérifiés ne changent pas.
- SignPath : formulaire lu (signpath.org/apply). Il exige un champ « Reputation » (preuves que le projet est utilisé ou reconnu), prénom, nom et e-mail du mainteneur (création d'un compte), l'acceptation d'un code de conduite et d'un traitement de données, un reCAPTCHA. État du dépôt : 0 étoile, public depuis ce jour. Rien n'a été déposé. Prérequis ajouté : lien « Code signing policy » dans les deux `README`.
- Vérification : 2 228 tests passants et 12 ignorés (émulation, exécutée à part : scénario nominal passant) ; couverture 100 % ; ruff et `mypy --strict` propres (Linux et `--platform win32`) ; rendu de l'état douteux contrôlé par capture sous affichage virtuel.
- Limites : état douteux jamais vu sur un module réel (R-25) ; le modèle suppose qu'un oscillateur arrêté ne peut que retarder l'heure.
- Décisions : D-078, D-079. Risques : R-05, R-10, R-29 mis à jour. Aucune question ouverte.
- Build : non refabriqué ici ; taille contrôlée par `tests.yml` à l'envoi.
- Prochaine étape : étiquette `v0.31.0` par l'utilisateur ; matériel du module RTC ; demande SignPath quand le dépôt aura des preuves d'usage.

## 2026-12-27 — Version 0.30.3 publiée et contrôlée
- Étiquette `v0.30.3` poussée par l'utilisateur ; `release.yml` passé en entier, essais du firmware sur le module émulé et lancements Linux (Ubuntu 22.04 et 24.04) compris. Version publiée, marquée « Latest » : <https://github.com/Chibrokare/celestia/releases/tag/v0.30.3>.
- Fichiers publiés : `CELESTIA-windows-x64.exe` 11,58 Mo (12 146 236 octets), `CELESTIA-linux-x86_64` 11,88 Mo (12 452 808 octets), variantes dossier (11,72 Mo et 11,88 Mo compressées), `celestia-fw.uf2` 82 944 octets (firmware 1.0.1), `SHA256SUMS.txt`. C-02 conforme.
- Contrôle des fichiers téléchargés : cinq empreintes conformes à `SHA256SUMS.txt` ; attestation de provenance présente pour l'exécutable Windows, l'exécutable Linux et le firmware ; ressource de version 0.30.3 dans l'exécutable Windows ; le firmware publié porte la version 1.0.1 et passe les 12 essais sur le module émulé (exécutés ici sur le fichier téléchargé) ; fichier unique et variante dossier Linux lancés ici sur Ubuntu 24.04 (affichage virtuel), restés ouverts ; `libstdc++` absente du dossier.
- Empreintes : Windows `57aa92d46ff5eb61684682b5989568281be89acafd4a47f8a9f1bdd4e8fa6fa0` ; Linux `02516d471c4e5f5fd95dc071f307d476ded0d90de852936c979861add784f74d` ; firmware `6645299202e083aa78ee1b2e3e48732f9752d93789af246a1db8d0dd382864c2`.
- Limites : l'exécutable Windows 0.30.3 n'a pas été lancé (celui de la 0.30.2 l'a été par l'utilisateur ; le code de l'application est identique hors numéro de version) ; exécutables non signés (R-05) ; module RTC jamais essayé sur matériel réel (R-25, R-30).
- Risques : R-04 mis à jour.
- Prochaine étape : demande SignPath ; matériel du module RTC ; confirmation de D-067.

## 2026-12-27 — Matériel du module RTC simulé ; firmware 1.0.1 ; version 0.30.3
- Objectif (utilisateur) : simuler le matériel pour remplacer les essais du module RTC, faute de module ; supprimer la version publiée `v0.30.1`.
- Réalisé :
  - Version `v0.30.1` supprimée de la page des versions du dépôt (fichiers Linux défectueux) ; seule `v0.30.2` y figure. Les étiquettes `v0.30.0` et `v0.30.1` restent.
  - Exécutable Windows publié 0.30.2 lancé par l'utilisateur sous Windows : fonctionnel (SYNCHRONISÉ, ±168 ms, 7 sources NTP). L'heure affichée était en UTC+00:00 : le décalage d'affichage se choisit dans Réglages (D-019) ; il n'est déduit ni de Windows ni des coordonnées.
  - `firmware/emulation/` : le fichier `celestia-fw.uf2` exécuté sur un RP2040 émulé (`rp2040js` 1.4.4), DS3231 et AT24C32 modélisés d'après leurs fiches techniques, signal 1 Hz, cavalier, liaison USB-CDC, sur l'horloge simulée. `tests/test_firmware_emulated.py` : 12 tests, dont le cycle complet du pilote (détection, mise à l'heure, calibration, trois jours sans alimentation, relecture sur un autre PC) dans six situations matérielles.
  - **Défaut du firmware 1.0.0 trouvé par l'émulation**, invisible aux tests du cœur compilé sur l'hôte : après une mise à l'heure, un front de l'ancienne heure, capté pendant l'attente de la commande, était émis avec la nouvelle heure ; et si le composant ne force pas son signal au niveau bas à la remise à zéro de sa chaîne de division, une trame « DS3231 absent » suivait, laissant le module sans calibration jusqu'à la synchronisation suivante (aucune heure fausse : le pilote écartait le front périmé). Corrigé dans `core.c` (firmware 1.0.1) ; test ajouté, en échec sur l'image 1.0.0 publiée, passant sur 1.0.1.
  - Écart de l'émulateur constaté et corrigé dans `module.mjs` (drapeau « file d'émission vide » du contrôleur I2C après un abandon) : sans cela, une EEPROM à l'adresse 0x50 n'était pas détectée. Ce n'était pas un défaut du firmware.
  - ROM de démarrage : celle du RP2040 n'est pas utilisée (bibliothèque de calcul flottant licenciée pour un RP2040 réel seulement) ; `rom.S`, 360 octets, écrite pour le projet.
  - `tests.yml` et `release.yml` : le firmware fabriqué est exécuté sur le module émulé ; la publication en dépend.
- Résultats de l'émulation (ce ne sont pas des mesures sur matériel) : front daté par l'interruption à moins de 5 µs du front du modèle ; seconde de la RTC placée à moins de 10 µs de l'instant demandé ; après mise à l'heure par le pilote, erreur de lecture inférieure à 100 µs avec une latence USB régulière, inférieure à 2 ms avec une latence irrégulière de 0,1 à 1,6 ms ; après trois jours sans alimentation avec un quartz rapide de 2 ppm, erreur de 0,518 s pour une borne affichée de 1,92 s.
- Vérification : 2 236 tests passants sous Python 3.11 (émulation comprise, 5 min 48 s), 2 224 passants et 12 ignorés sous Python 3.13 ; couverture 100 % ; ruff et `mypy --strict` propres (Linux et `--platform win32`) ; cœur du firmware 88 contrôles ; firmware compilé sans avertissement (81 920 octets).
- Limites : aucune mesure sur matériel réel ; les modèles valent ce que valent les fiches techniques (R-30) ; l'identifiant unique du Pico est lu à zéro dans l'émulateur ; la détection du port série par Windows n'est pas couverte.
- Décisions : D-076, D-077. Risques : R-25 et R-29 mis à jour, R-30 nouveau. D-067 toujours à confirmer.
- Build : exécutable non refabriqué ici (code de l'application inchangé hors numéro de version) ; taille contrôlée par `tests.yml` à l'envoi.
- Prochaine étape : étiquette `v0.30.3` par l'utilisateur (firmware 1.0.1 publié) ; demande SignPath ; matériel du module RTC.

## 2026-12-27 — Version 0.30.2 publiée et contrôlée
- Étiquette `v0.30.2` poussée par l'utilisateur ; `release.yml` passé en entier, lancements Linux sur Ubuntu 22.04 et 24.04 compris. Version publiée, marquée « Latest » : <https://github.com/Chibrokare/celestia/releases/tag/v0.30.2>.
- Fichiers publiés : `CELESTIA-windows-x64.exe` 11,58 Mo (12 145 182 octets), `CELESTIA-linux-x86_64` 11,88 Mo (12 452 728 octets), variantes dossier (11,72 Mo et 11,88 Mo compressées), `celestia-fw.uf2` 82 944 octets, `SHA256SUMS.txt`. C-02 conforme.
- Contrôle des fichiers téléchargés : cinq empreintes conformes à `SHA256SUMS.txt` ; attestation de provenance présente pour l'exécutable Windows, l'exécutable Linux et le firmware ; ressource de version 0.30.2 dans l'exécutable Windows ; fichier unique et variante dossier Linux lancés ici sur Ubuntu 24.04 (affichage virtuel), restés ouverts ; `libstdc++` absente du dossier.
- Empreintes : Windows `302005b161b8a47050d5ceba1befef316c8b036a03d4302f6a729e676092e83d` ; Linux `1023728001a179b69738018299810ab67f1649f6cf6c4fcda0fc565387e19006` ; firmware `593bad9a2e65d3dfcbbea4262749e026909c3e088f25e3a18e4710fa154c714c`.
- Limites : l'exécutable Windows publié n'a pas encore été lancé ; exécutables non signés (R-05) ; module RTC et bouton de position jamais essayés sur matériel réel (R-25) ; la version 0.30.1, aux fichiers Linux défectueux, est toujours en ligne (décision de l'utilisateur attendue).
- Risques : R-27 levé ; R-29 inchangé.
- Prochaine étape : lancement de l'exécutable Windows publié par l'utilisateur ; sort de la version 0.30.1 ; demande SignPath ; matériel du module RTC.

## 2026-12-27 — Première version publiée (v0.30.1) ; exécutable Linux défectueux, version 0.30.2
- Étiquette `v0.30.1` poussée par l'utilisateur. `release.yml` exécuté en entier pour la première fois : fabrication Windows et Linux, firmware, empreintes, attestation de provenance, création de la version. Version publiée : <https://github.com/Chibrokare/celestia/releases/tag/v0.30.1>.
- Contrôle des fichiers publiés (téléchargés ici) : les cinq empreintes correspondent à `SHA256SUMS.txt` ; une attestation de provenance existe pour l'exécutable Windows ; ressource de version 0.30.1 dans l'exécutable Windows (12 144 329 octets ; **non lancé**, aucun Windows ici). Exécutable Linux 13 275 016 octets.
- **Défaut des fichiers Linux publiés** : lancés ici sur Ubuntu 24.04 (affichage virtuel), le fichier unique et la variante dossier s'arrêtent sans fenêtre (« GLX: No GLXFBConfigs returned »). Cause établie par essai : la bibliothèque C++ de la machine de fabrication (Ubuntu 22.04), embarquée, passe avant celle du système et empêche le chargement des pilotes graphiques du système ; en retirant `libstdc++.so.6` et `libgcc_s.so.1` du dossier publié, le programme s'ouvre. L'exécutable Linux fabriqué auparavant dans l'environnement de développement ne montrait pas ce défaut (même système pour fabriquer et pour lancer).
- Correction (0.30.2) : sous Linux, `tools/build_exe.py` passe par un fichier de description PyInstaller et n'embarque plus `libstdc++` ni `libgcc_s` ; fichier unique 11,89 Mo ici, lancé ; variante dossier lancée. `tests.yml` et `release.yml` lancent désormais l'exécutable Linux fabriqué sur Ubuntu 22.04 et 24.04 (20 s sous affichage virtuel) ; la publication n'a pas lieu s'il ne reste pas ouvert.
- Vérification : 2 224 tests passants ; ruff et `mypy --strict` propres ; flux de tests passant sur GitHub, lancements Linux sur 22.04 et 24.04 compris.
- Limites : l'exécutable Windows publié n'a été lancé par personne ; aucun essai sur un Linux autre qu'Ubuntu, ni avec un vrai écran ; le contrôle de lancement n'existe pas pour Windows.
- Décisions : D-075. Risques : R-27 mis à jour, R-29 nouveau.
- Prochaine étape : étiquette `v0.30.2` par l'utilisateur ; contrôle des fichiers publiés ; décision de l'utilisateur sur le retrait de la version 0.30.1 ; demande SignPath.

## 2026-12-27 — Publication : échec de la v0.30.0 (taille sous Linux), version 0.30.1
- Étiquette `v0.30.0` posée et poussée par l'utilisateur depuis son PC (choix A : aucune modification du flux de publication).
- Première exécution de `release.yml` : **échec**. Sur la machine Linux de GitHub, l'exécutable faisait 22,31 Mo (23 396 136 octets), au-dessus de C-02 ; la fabrication Windows a été annulée par cet échec ; aucune version n'a été créée, aucun fichier publié. Le firmware a été compilé.
- Cause : les bibliothèques embarquées depuis le Python de la machine de publication portent leurs symboles de débogage (13,05 Mo avec le Python de l'environnement de développement).
- Corrections (0.30.1) : `tools/build_exe.py` retire ces symboles sous Linux (`--strip` de PyInstaller) ; `tests.yml` fabrique désormais le fichier unique et la variante dossier sous Windows et Linux à chaque envoi, avec le contrôle de taille ; `release.yml` n'annule plus une fabrication quand l'autre échoue.
- Mesures sur les machines de GitHub (commit de la 0.30.1) : Windows 11,58 Mo (12 145 347 octets), Linux 12,66 Mo (13 275 776 octets), conformes à C-02 ; variantes dossier 24,95 Mo et 30,26 Mo. Exécutable Linux sans symboles lancé ici sous affichage virtuel.
- Vérification : 2 223 tests passants ; ruff et `mypy --strict` propres ; flux de tests passant (Windows, Linux, firmware, fabrication).
- Décisions : D-074. Risques : R-04 et R-27 mis à jour.
- Prochaine étape : étiquette `v0.30.1` à pousser par l'utilisateur, puis contrôle de la publication (attestation et création de la version jamais exécutées).

## 2026-12-27 — Essai de la v0.30.0 sous Windows, mots-clés du dépôt ; publication en attente
- Build Windows par l'utilisateur (script de fabrication, `.venv` Python 3.11.7, PyInstaller 6.22.3) : `CELESTIA.exe` v0.30.0, 10,63 Mo (11 145 733 octets), C-02 conforme ; ressource de version 0.30.0, icône 16 à 256 px ; SHA-256 `a6299ccede7d030b09cf3534df64e74e0420ccec1ee39d96cadba7878c80d4e8`. Fabriqué avant le correctif d'affichage ci-dessous.
- Essai par l'utilisateur (deux captures d'écran) : fenêtre ouverte en français sans choix de langue préalable (langue du système, Windows français), statut SYNCHRONISÉ, incertitude ±115 ms, 6 sources NTP ; bouton « Position du récepteur GPS » présent dans Réglages. Le bouton n'a pas été essayé avec un récepteur.
- Défaut relevé sur la capture : dans le panneau « Ombre du gnomon », la note sur le nord vrai était coupée à droite. Cause : fenêtre de 1104 px de large et barre de défilement verticale (hauteur limitée par la zone de travail d'un écran 1080p), alors que le retour à la ligne était fixé en pixels. Corrigé : retour à la ligne au bord du panneau ; contrôlé par un rendu à cette taille, en français et en anglais.
- Vérification : 2 223 tests passants, couverture 100 % ; flux de tests passant sur GitHub (Windows, Linux, firmware).
- Dépôt : 19 mots-clés posés (astronomy, clock, ntp, gps, moon-phases, python, windows, linux, etc.).
- Non fait : **aucune version publiée**. L'envoi de l'étiquette `v0.30.0` depuis la session de développement a été refusé (403 : cette session ne peut pousser que des branches). `release.yml` n'a donc toujours jamais été exécuté (R-27). Décision demandée à l'utilisateur : pousser l'étiquette lui-même, ou ajouter au flux un lancement par le bouton « Run workflow ».
- Risques : R-04 et R-27 mis à jour.
- Prochaine étape : première publication (selon la décision ci-dessus) ; demande SignPath ; essai du bouton avec un récepteur GPS ; matériel du module RTC.

## 2026-12-27 — README anglais par défaut, position par récepteur GPS (v0.30.0)
- Demande utilisateur : version anglaise pour GitHub, langue selon le système ; bouton de détection automatique de la position dans Réglages, si conforme aux règles, en gardant les zones de saisie.
- Constat : CELESTIA suit déjà la langue du système (D-061). GitHub affiche toujours `README.md`, sans choix selon le visiteur. Trois méthodes de position examinées : récepteur GPS USB (conforme), localisation de Windows et localisation par adresse IP (contraires à la règle « réseau : serveurs de temps uniquement, aucune donnée transmise »). Choix de l'utilisateur : anglais par défaut sur GitHub (D-071) ; GPS USB seulement (D-072).
- Réalisé : `README.md` (anglais, complété : logo, « What is displayed ») et `README.fr.md` ; `timesource.gps` : `parse_rmc_position`, `read_positions`, `read_position` (port lu seulement, 5 s par port, médiane de 3 positions concordantes à 0,01° près, récepteur débranché toléré) ; `app.gui` : bouton « Position du récepteur GPS », lecture en tâche de fond, champs remplis à 5 décimales, rien d'enregistré avant « Enregistrer », messages d'échec (aucun récepteur, aucune donnée, pas de position valide) ; 7 textes traduits ; boîte Réglages bornée à la hauteur de la fenêtre.
- Effet sur D-009 : nul — les coordonnées ne servent qu'aux saisons et au Soleil local ; la lecture de position n'utilise le compteur monotone que pour borner l'écoute.
- Vérification : 2 223 tests passants, couverture 100 % ; ruff et `mypy --strict` propres (plateformes Linux et Windows) ; rendu de la boîte Réglages contrôlé par captures sous affichage virtuel, en français et en anglais.
- Limites : le bouton **n'a pas été essayé avec un récepteur GPS réel** (trames simulées, dont l'exemple publié de la trame RMC) ; la détection de la langue du système n'a pas été vérifiée par un essai sous Windows.
- Décisions : D-071, D-072, D-073. Risques : R-23 inchangé (latence du récepteur, sans objet pour la position).
- Build : exécutable Windows v0.30.0 non fabriqué (le v0.29.0 du même jour ne contient pas le bouton).
- Prochaine étape : build Windows v0.30.0 et essai par l'utilisateur ; essai du bouton avec un récepteur GPS ; étiquette de version et première publication ; mots-clés du dépôt ; demande SignPath.

## 2026-12-27 — Build Windows v0.29.0 ; préparation du dépôt public
- Demande utilisateur : fabriquer l'exécutable Windows ; créer le dépôt GitHub public.
- Build Windows : la commande `python tools\build_exe.py` avait échoué (« No module named 'PyInstaller' ») car lancée avec le Python global au lieu du `.venv` du dépôt. Script de fabrication par double-clic ajouté dans le dossier de travail (hors dépôt) ; build lancé par l'utilisateur sur son PC (Python 3.11.7, PyInstaller 6.22.3).
- Build : `CELESTIA.exe` v0.29.0, 10,62 Mo (11 139 477 octets), C-02 conforme ; ressource de version 0.29.0 et icône 16 à 256 px présentes ; SHA-256 `693fcba7a832d5fc8ebb64175de2be1c0713a92feb5abe5bded253654c818003`. Statut REVIEW : pas encore lancé par l'utilisateur.
- Publication : compte GitHub `Chibrokare`, dépôt `celestia` (D-070). Choix de l'utilisateur avant publication : adresse d'auteur des commits anonymisée, chemin de son PC masqué dans l'entrée du 2026-10-09 de ce journal (seule modification a posteriori d'une entrée, sur sa décision). Adresse du dépôt portée dans `README.md`, `README.en.md`, `docs/VERIFICATION.md`, `CODE_SIGNING_POLICY.md`.
- Dépôt public créé et code poussé (40 commits, auteur anonymisé). Flux `tests.yml`, première exécution : Linux et firmware passants, Windows en échec au typage (`time.CLOCK_BOOTTIME` absent des annotations Windows) puis sur un test de console qui supposait une console acceptant les séquences ANSI. Deux correctifs (`timesource.counter.boottime_ns`, `tests/test_console.py`) : troisième exécution passante sur les cinq tâches (Windows et Linux, Python 3.11 et 3.13, firmware). Sous Windows : 2 196 tests passants, 2 ignorés (dialogue avec le cœur du firmware compilé, Linux seulement). Sous Linux : 2 198 tests, couverture 100 %. Aucun effet sur l'exactitude (D-009) : le compteur lu est le même.
- Non fait : flux `release.yml` jamais exécuté (aucune étiquette posée), aucune version publiée ; mots-clés du dépôt non posés.
- Décisions : D-070. Risques : R-04 et R-27 mis à jour ; R-25, R-26 inchangés.
- Prochaine étape : première exécution des flux GitHub Actions (R-27) ; essai de l'exécutable Windows par l'utilisateur ; étiquette `v0.29.0` et première version publiée ; demande SignPath ; achat du matériel du module RTC puis essai réel (R-25).

## 2026-12-26 — Correction des freins à la diffusion : module RTC, anglais, Linux, publication (v0.29.0)
- Demande utilisateur : « rectifier tous les freins », apporter les modifications qui rendent CELESTIA intéressant, diffusion gratuite. Choix fermés proposés et tranchés : Windows + Linux (D-060), français + anglais (D-061), chiffres incertains atténués (D-062), RTC recalée par le GPS (D-063, résout Q-016).
- Réalisé, module RTC côté hôte : `timesource.rtc_protocol` (protocole série v1.0), `timesource.rtc` (détection passive, datation de chaque front par le ping qui le suit, mise à l'heure / vieillissement / EEPROM sous NTP et cavalier seulement), `timesource.rtc_calibration` (décalage TAI − RTC, dérive par la meilleure paire de mesures, discipline par intersection d'intervalles, fichier signé, enregistrement EEPROM) ; `ReferenceClock.attach_rtc` ; états RTC CALIBRÉE / NON CALIBRÉE ; `--rtc-test`.
- Réalisé, firmware : `firmware/src/core.c` (cœur portable), `main.c` (Pico), `CMakeLists.txt` (Pico SDK 2.1.1), `PROTOCOL.md` ; matériel simulé et tests sur l'hôte (`firmware/test/`).
- Réalisé, interface : `app.i18n` et `app.i18n_en` (209 textes), langue dans Réglages et dans le fichier d'état (version 2) ; chiffres incertains atténués ; correction d'un arrondi des coordonnées à la réouverture des Réglages.
- Réalisé, Linux : `timesource.counter` (`CLOCK_BOOTTIME`), dossier de repli XDG, fabrication de l'exécutable.
- Réalisé, publication : `tools/build_exe.py` (sans UPX, ressource de version, variante dossier, SHA-256), flux `release.yml` et `tests.yml` (Windows, Linux, firmware), `docs/VERIFICATION.md`, `CODE_SIGNING_POLICY.md`, `README.md` refondu, `README.en.md`, guides du module.
- Vérification : 2 197 tests passants, couverture 100 % (hors boucles d'affichage et accès matériel exclus) ; ruff et `mypy --strict` propres ; Python 3.11.18 et 3.13.18 (Linux). Cœur du firmware : 86 contrôles passants sur l'hôte, 97 % des lignes exécutées ; le pilote Python dialogue avec ce cœur compilé (`tests/test_firmware.py`). Rendu de l'interface contrôlé par captures sous affichage virtuel, en français et en anglais, bascule de langue comprise.
- Build : exécutable Linux 13,04 Mo (13 677 976 octets, C-02 conforme ; SHA-256 `b41bf925…20f3`), lancé sous affichage virtuel ; variante dossier 32,96 Mo (49 fichiers). Firmware `celestia-fw.uf2` : 81 920 octets, SHA-256 `d99f107e…6295`, compilé sans avertissement (arm-none-eabi-gcc 13.2, Pico SDK 2.1.1). **Exécutable Windows v0.29.0 non fabriqué** : à faire sur la machine de l'utilisateur ou par le flux de publication.
- Limites, à ne pas atténuer : le firmware et le pilote **n'ont pas été essayés sur un module réel** (R-25) ; les bornes de dérive du module avant mesure sont des hypothèses de fiche technique (R-26) ; les flux GitHub Actions n'ont jamais été exécutés (R-27) ; la signature de code reste à demander (R-05). Aucun chiffre d'exactitude du module n'est annoncé.
- Constat d'essai simulé repris dans le guide : un DS3231 neuf a son drapeau OSF levé ; sans cavalier il ne donne aucune heure. La première mise en service exige cavalier + NTP.
- Décisions : D-060 à D-069. Question résolue : Q-016. Risques : R-25 à R-28 ; R-03, R-05, R-08, R-10, R-16 mis à jour. D-067 (module sans heure quand OSF est levé) précise `CONTEXT.md §4.4` : à confirmer par l'utilisateur.
- Prochaine étape : essai du module réel (montage, flash, première mise en service, `--rtc-test`, mesure de la dérive sur plusieurs jours) ; build Windows v0.29.0 ; création du dépôt public et première publication ; demande SignPath.

## 2026-10-30 — Affichage figé après redémarrage sans réseau (D-059)
- Demande utilisateur : afficher l'interface complète d'après la dernière connexion quand CELESTIA est ouvert hors ligne. Étude : le cas « même session de démarrage » était couvert (D-054) ; après un redémarrage, aucun compteur contrôlé par CELESTIA n'a tourné, le temps écoulé est inconnu. Trois options proposées (interface figée ; figée + estimation solaire vive ; conserver D-055) ; choix : interface figée.
- Réalisé : `ClockStatus.FROZEN`, `ReferenceClock.freeze(FrozenInstant)`, `AnchorKeeper.last()`, `start_clock` fige l'horloge quand l'ancre n'est pas restaurable ; `display` et `gui_view` : statut « FIGÉ · DERNIÈRE SYNCHRO », « Instant figé ±N ms · temps écoulé : inconnu », source « Dernière synchro : … · aucune source de temps depuis le redémarrage du PC », durées relatives suffixées « à l'instant figé », instants absolus conservés ; `gui` : bandeau d'avertissement, heure en couleur atténuée, millisecondes masquées, panneau Ombre masqué, bouton d'estimation solaire et message de nouvelle tentative visibles ; retour à l'heure vive à la première synchronisation.
- Effet sur D-009 : nul — aucune heure courante n'est déduite de l'ancre après redémarrage ; l'incertitude affichée est celle de l'instant figé, le temps écoulé est déclaré inconnu.
- Vérification : 2 052 tests passants, couverture 100 % des modules modifiés, ruff et `mypy --strict` propres ; rendu contrôlé par capture sous affichage virtuel. `test_gen_icon` échoue dans cet environnement seulement (zlib-ng compresse les PNG différemment ; pixels vérifiés identiques) : sans objet sous Windows.
- Décisions : D-059. Risque : R-24. Questions : Q-016 inchangée.
- Prochaine étape : essai réel par l'utilisateur (lancer avec réseau, fermer, redémarrer le PC sans réseau, relancer), puis build v28.

## 2026-10-10 — GPS USB, panneau Ombre et estimation solaire (D-057, D-058)
- Choix utilisateur : maquettes A et B validées en l'état ; GPS = dongle USB NMEA.
- Réalisé : `timesource.gps` (RMC, salves horodatées par le compteur monotone, intersection de 3 salves, rejet des dates antérieures au 2026-10-01, port lu seulement) ; repli NTP → GPS dans le travailleur de synchronisation ; source « GPS USB (COMx) » à l'écran et en console ; `--gps-test` (latence du récepteur mesurée contre NTP). Interface : panneau « Ombre du gnomon » (rose des vents, ombre à l'échelle ×0,5 / ×1 / ×1,5, Soleil, direction en degrés + point cardinal, longueur relative), bouton « Estimer l'heure au soleil (sans réseau) » et boîte d'estimation (saisie date / hauteur / ombre / précision / côté). Rendu vérifié sous Xvfb.
- Précision : estimation solaire validée sur l'exemple de la maquette (09:00 locale, ±3 min avec ±1 cm sur chaque longueur). GPS : borne ±260 ms fondée sur une latence supposée ≤ 500 ms, non mesurée (R-23).
- Décisions : D-057, D-058. Question ouverte : Q-016 (rang GPS / RTC). Risque : R-23.
- Prochaine étape : essai réel du dongle (`--gps-test` avec réseau, puis lancement sans réseau) ; build et export.

## 2026-10-10 — Soleil local, ombre et estimation solaire (D-056)
- Constats : l'exécutable v25 porte bien l'icône CELESTIA (7 tailles) ; l'image affichée par le gestionnaire de fichiers (Directory Opus) vient de son propre cache.
- Idée de l'utilisateur : retrouver l'heure au soleil lors d'une coupure prolongée. Retenu : panneau « Ombre du gnomon » (A), estimation solaire (B), récepteur GPS (C, matériel à arrêter).
- Réalisé : `astro.horizon` — ascension droite et déclinaison apparentes du Soleil (obliquité vraie, Meeus 22.2 + nutation), temps sidéral apparent (Meeus 12.4), coordonnées horizontales (Meeus 13.5, 13.6), réfraction (Saemundsson, Meeus 16.4), ombre d'un poteau vertical, estimation de l'instant à partir d'une longueur d'ombre (midi solaire, bissection par branche matin/après-midi, incertitude propagée). Références : exemples Meeus 12.a, 12.b, 13.b ; JPL Horizons, azimut et hauteur réfractés, 2026 tous les 61 h, Sainte-Marie et Paris (`docs/references/horizons_sun_azel_*.txt`) : écart maximal 10,0″ en hauteur, 11,3″ en azimut.
- Sensibilité (Sainte-Marie, 10 octobre) : ± 1 cm sur un poteau de 1 m ≈ ± 1,5 à 3 min hors midi solaire ; près de midi (11:27 locale) l'estimation se dégrade.
- Maquettes ajoutées au canevas « CELESTIA — Maquette interface » : panneau Ombre (A), boîte d'estimation solaire (B) ; à valider avant intégration à l'interface.

## 2026-10-10 — Lancement hors ligne : reprise sur la dernière synchronisation (D-054)
- Demande utilisateur : sans réseau au lancement, CELESTIA doit se baser sur la dernière synchronisation effectuée ; icône du `.exe` toujours absente.
- Réalisé : `timesource.anchor` — ancre signée (`celestia-sync.json`) écrite après chaque synchronisation : identifiant de session de démarrage (Windows : `BootId` du registre ; Linux : boot_id), compteur depuis le démarrage veille comprise (Windows : `QueryInterruptTime` ; Linux : `CLOCK_BOOTTIME`), TAI et borne d'erreur. Au lancement, même session : `ReferenceClock.restore`, statut NON VÉRIFIÉ, source « Dernière synchro conservée (lancement précédent) », incertitude croissante ; NTP retenté toutes les 2 min tant qu'aucune synchronisation n'a réussi (puis 15 min). Âge de la synchro affiché en min, h ou j.
- Limite physique signalée : après un redémarrage du PC, aucune référence de temps continue n'existe sans l'horloge Windows (exclue) ou le module RTC ; l'heure reste masquée. Question posée à l'utilisateur.
- Icône : l'exécutable v24 contient bien l'icône (6 images bitmap 16–128 px + PNG 256 px, groupe d'icônes présent) ; l'image affichée par l'Explorateur provient de son cache. `tools/build_exe.py` affiche désormais les tailles d'icône intégrées après chaque build (lecture des ressources de l'exécutable, validée sur des exécutables Windows réels).
- Vérification : 1 979 tests passants, couverture 100 %, ruff et `mypy --strict` propres.

## 2026-10-10 — Icône de l'exécutable, fenêtre ajustée au détail des serveurs
- Retour utilisateur (build v23) : pas d'icône sur `CELESTIA.exe` ; le détail des serveurs NTP obligeait à faire défiler.
- Diagnostic : l'icône est bien dans les ressources de l'exécutable (7 images, groupe d'icônes présent), mais toutes au format PNG ; l'Explorateur ne l'affichait pas.
- Corrections : entrées classiques (bitmap 32 bits, masque vide) de 16 à 128 px, PNG seulement à 256 px (`tools/gen_icon.py`, test de structure) ; la fenêtre s'agrandit à l'ouverture du détail des serveurs (dans la limite de la zone de travail de l'écran) et reprend sa hauteur à la fermeture (`details_viewport_height`, contrôlé sous affichage virtuel).
- Question posée à l'utilisateur : saisie de serveurs NTP par l'utilisateur.
- Vérification : tests passants, couverture 100 %, ruff et `mypy --strict` propres.

## 2026-10-10 — Mesures v22 et logo (D-052)
- Mesures par l'utilisateur (build v22, `CELESTIA.exe`) : démarrage « presque instantané » (C-09 conforme) ; mémoire 61,4 Mo (application) + 6,8 Mo (chargeur PyInstaller) = 68,2 Mo (C-08 < 80 Mo conforme, marge réduite) ; titre de fenêtre corrigé confirmé ; 3 sources NTP, ±180 ms.
- Défaut constaté : lignes du détail des serveurs tronquées à droite → retour à la ligne.
- Logo : trois pistes présentées (A cadran des saisons, B analemme, C croissant et instant) ; choix utilisateur : C (D-052).
- Réalisé : `tools/gen_icon.py` (rastérisation sur-échantillonnée, PNG et ICO en bibliothèque standard, variantes 16–48 px épaissies) → `src/celestia/app/assets/celestia.ico`, `docs/brand/celestia-logo.svg` ; icône de l'exécutable (PyInstaller `--icon`) et de la fenêtre ; logo dans l'en-tête ; tests de cohérence (fichiers régénérés à l'identique, géométrie partagée avec l'interface).
- Vérification : tests passants, couverture 100 %, ruff et `mypy --strict` propres ; en-tête contrôlé par capture.
- Prochaine étape : nouveau build Windows, contrôle de l'icône, rangement dans `03-EXPORTS`.

## 2026-10-10 — Premier build Windows : mesures
- Build par l'utilisateur (`python tools\build_exe.py`, v21) : `CELESTIA.exe` = 10,39 Mo (10 889 566 octets) — C-02 (< 20 Mo) conforme.
- Mémoire relevée par l'utilisateur (System Explorer, processus CELESTIA.exe PID 23680) : 7,6 Mo (colonne « Mem Usage »), 14,0 Mo (vue Tâches), 43,8 Mo de mémoire virtuelle — C-08 (< 80 Mo) conforme. Réserve : un exécutable PyInstaller « fichier unique » lance deux processus (chargeur et application) ; un seul figure sur les captures, le second reste à relever.
- Démarrage (C-09, < 2 s) : non relevé.
- Défaut : titre de fenêtre affiché « CELESTIA â€" Horloge astronomique » (tiret long mal encodé par la barre de titre Windows). Correction : titre en ASCII « CELESTIA - Horloge astronomique », test associé.
- Prochaine étape : nouveau build, relevé du démarrage et du second processus, rangement de l'exécutable dans `03-EXPORTS`.

## 2026-10-10 — Interface validée ; fabrication de l'exécutable (D-051)
- Essai par l'utilisateur : interface Dear PyGui (v20) « ok ».
- Réalisé : `tools/build_exe.py` (ligne de commande PyInstaller : fichier unique, sans console, polices et licences embarquées, exclusions) et `tools/celestia_exe.py` ; échec de l'interface signalé par boîte de message sous Windows (l'exécutable n'a pas de console).
- Mesure ici (Linux, à titre indicatif seulement) : 15,31 Mo ; exécutable lancé sans erreur sous affichage virtuel. Taille Windows non mesurée : à relever sur la machine cible (R-04, C-02), ainsi que le démarrage (C-09) et la mémoire (C-08).
- Vérification : tests passants, couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : build sous Windows, relevé taille / démarrage / mémoire.

## 2026-10-10 — Console Windows : effacement d'écran
- Essai par l'utilisateur : `python -m celestia` (v18, avant installation de la v19) affiche `←[2J←[H` à chaque rafraîchissement : cmd.exe n'interprète pas les séquences ANSI sans activation. Synchronisation : 3 sources, ±174 ms.
- Correction : `console.enable_ansi` active le traitement des séquences sur la console Windows ; à défaut, simple saut de lignes.
- Vérification : 1 949 tests passants, couverture 100 %.

## 2026-10-10 — Interface Dear PyGui (D-050)
- Essai v18 par l'utilisateur : 3 sources indépendantes, ±171 ms par la règle de majorité (zone −170 à +126 ms) ; synchronisation NTP validée sur le réseau réel (R-20).
- Maquette (3 écrans) validée « en l'état » par l'utilisateur ; style propre à CELESTIA.
- Réalisé : `app.gui_view` (modèle pur : libellés, couleurs d'état, disque lunaire par segments d'aire exacte et orienté selon l'hémisphère, saisie décimale ou DMS avec bornes), `app.gui` (fenêtre, panneaux Soleil et Lune, formulaire « Réglages » qui écrit le fichier d'état signé, écran de démarrage avec progression, détail des serveurs NTP ; rafraîchissement 30 Hz ; calculs astronomiques en tâche de fond), polices OFL embarquées, `ReferenceClock.last_synchronisation_mono_ns`, `display.phase_name` public. `python -m celestia` ouvre l'interface ; `--console` garde le prototype. Paquet vide `ui` retiré.
- Vérification : 1 947 tests passants (interface testée dans un contexte Dear PyGui sans fenêtre), couverture 100 % hors boucle d'affichage (`gui.main`, exclue : écran requis) ; rendu contrôlé par captures sous affichage virtuel ; ruff et `mypy --strict` propres.
- Limites : rendu non vérifié sous Windows ni à haute densité de pixels ; taille de l'`.exe` non mesurée (R-04).
- Prochaine étape : essai `python -m celestia` sous Windows, puis build PyInstaller et mesure de taille.

## 2026-10-09 — Essai v17 : 3 sources, borne par majorité (D-049)
- Essai par l'utilisateur (`--once`) : SYNCHRONISÉ, 3 sources indépendantes — Cloudflare (±123 ms), 196.192.32.7 (±149 ms, écart −23 ms), 41.204.120.137 (aller-retour 265 ms, ±213 ms, écart +84 ms) ; doublons de réseau correctement écartés.
- Constat : incertitude ±298 ms, contre ±124 ms avec une source. La règle conservatrice prenait max(|écart| + borne) = 84 + 213 ms : valide dès qu'une seule source est juste, mais une source lointaine élargissait tout.
- Décision (D-049, choix utilisateur) : intervalle de majorité (Marzullo, RFC 5905 §11.2.1) ; repli sur la règle conservatrice sans majorité. Sur ces données : ±129 ms, valide si 2 sources sur 3 sont justes.
- Vérification : 1 910 tests passants (dont les données réelles de cet essai), couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : nouvel essai `--once`, puis interface Dear PyGui.

## 2026-10-09 — Essai v16 : une seule source, répartition des adresses
- Essai par l'utilisateur (`--once`) : SYNCHRONISÉ, ±124 ms ; attribution des adresses désormais exacte, mais les 5 serveurs joignables ont tous répondu par Cloudflare (162.159.200.1 / .123) : 1 source indépendante.
- Cause : chaque nom du pool choisit sa première adresse DNS ; la zone mg place souvent Cloudflare en tête. 196.192.32.7 et 41.204.120.137 n'ont jamais été interrogés.
- Correction (complète D-048) : avant les requêtes, les noms sont résolus en parallèle et chaque serveur commence par une adresse d'un réseau non encore utilisé (attribution gloutonne dans l'ordre de la liste), dans le temps imparti de 13 s ; repli sur l'adresse suivante si elle ne répond pas.
- Vérification : 1 906 tests passants, couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : nouvel essai `--once` (attendu : 2 à 3 sources indépendantes), puis interface Dear PyGui.

## 2026-10-09 — Essai v15 : défaut d'attribution des adresses corrigé
- Essai par l'utilisateur (`--once`) : SYNCHRONISÉ, « 2 serveurs », incertitude ±139 ms ; heure, date, saison et Lune affichées.
- Défaut constaté dans le diagnostic : `0.pool.ntp.org` affiché à 196.192.32.7 avec la signature de Cloudflare (strate 3, ±104 ms côté serveur), et `0.mg.pool.ntp.org` (vraiment 196.192.32.7, strate 2) écarté comme doublon. Cause : l'adresse était lue après la synchronisation (dernière adresse ayant répondu), pas celle du meilleur échantillon ; après une requête perdue, l'adresse avait changé. Conséquence : les « 2 serveurs » comptés étaient tous deux Cloudflare — indépendance surestimée, borne non affectée.
- Correction : chaque échantillon porte l'adresse qui a envoyé sa réponse (mémoire locale au fil d'exécution, lue dans `query`) ; le dédoublonnage par réseau (D-048) l'utilise. Test de non-régression ajouté ; `answering_address` supprimé (inutilisé).
- Vérification : 1 904 tests passants, couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : nouvel essai `--once` (attendu : Cloudflare et 196.192.32.7 comptés séparément), puis interface Dear PyGui.

## 2026-10-09 — Test NTP élargi, liste de serveurs révisée (D-048)
- Essai par l'utilisateur (`--ntp-test` sur 12 cibles) : adresse de contrôle 192.0.2.1 muette, donc aucune interception ; chaque adresse répond 3/3 ou 0/3, donc filtrage et non perte de paquets.
- Joignables : `time.cloudflare.com` (≈ 38 ms), `time.apple.com` (≈ 82 ms), `time.windows.com` (340 ms, strate 4, délai racine annoncé 0), `0.pool.ntp.org` et `0.mg.pool.ntp.org` (Cloudflare, 196.192.32.7 à ≈ 35 ms, 41.204.120.137 à ≈ 260 ms). Muets : NIST, PTB, NPL, zones mu, re, za.
- Constat : les serveurs proches annoncent tous ≈ 200 ms de délai racine (leur propre source est lointaine) ; la borne garantie reste ≈ ±120 ms tant qu'aucun serveur proche n'annonce mieux. Limite du réseau, pas du logiciel.
- Recherche : Cloudflare documente l'absence de lissage des secondes intercalaires ; rien de publié pour Apple ni pour `time.windows.com`.
- Décision (D-048, choix utilisateur) : liste de 9 serveurs, injoignables conservés ; Apple et Microsoft écartés. Un pool pouvant renvoyer Cloudflare, les échantillons d'un même réseau (/24, /48) comptent pour une source.
- Vérification : 1 904 tests passants, couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : essai `python -m celestia --once`, puis interface Dear PyGui.

## 2026-10-09 — Test NTP par adresse : 13 adresses muettes sur 15
- Essai par l'utilisateur (`--ntp-test`) : les 13 adresses de `0.fr`, `0.europe`, `0.africa.pool.ntp.org` et `ntp.obspm.fr` (hébergeurs et pays variés) ne répondent pas en 3 s ; les 2 adresses anycast de `time.cloudflare.com` répondent (aller-retour 44–45 ms, borne ±128–129 ms, dont ±106 ms annoncés par le serveur, strate 3).
- Analyse : un blocage aussi uniforme, sur des réseaux sans rapport entre eux, désigne le chemin réseau local (box, opérateur) plutôt que les serveurs. Hypothèses à départager : filtrage du port UDP 123 sauf vers certaines destinations, perte de paquets, ou interception. La part serveur de ±106 ms est anormalement élevée pour Cloudflare : à vérifier (délai racine ou dispersion racine).
- Ajouts : `--ntp-test` accepte une liste de serveurs ou d'adresses IP ; 3 requêtes par adresse (« n/3 réponses » sépare perte et blocage) ; délai racine et dispersion racine affichés séparément.
- Vérification : 1 902 tests passants, couverture 100 %, ruff et `mypy --strict` propres.
- Prochaine étape : test d'une liste élargie de candidats sans lissage, avec une adresse de contrôle non attribuée (192.0.2.1) pour détecter une interception ; puis décision sur la liste des serveurs (D-040).

## 2026-10-09 — Troisième essai réel : un seul serveur répond
- Essai par l'utilisateur : synchronisation terminée, statut SYNCHRONISÉ. Seul `time.cloudflare.com` répond (aller-retour 39 ms, borne ±124 ms) ; `0.fr`, `0.europe`, `0.africa.pool.ntp.org` et `ntp.obspm.fr` : pas de réponse.
- Analyse : le port 123 n'est pas bloqué en général (Cloudflare répond ; au premier essai un serveur lointain à ≈ 236 ms avait répondu). Blocage ou limitation propre à certaines adresses, à localiser. La borne de ±124 ms vient surtout du serveur (≈ 104 ms de délai et dispersion « racine » annoncés), pas du trajet (±20 ms).
- Ajouts : décomposition de la borne (trajet / serveur), strate et adresse IP dans le diagnostic ; `python -m celestia --ntp-test` interroge chaque adresse de chaque serveur une fois (attente 3 s).
- Vérification : 1 902 tests passants, couverture 100 % des modules modifiés.
- Prochaine étape : résultat de `--ntp-test` sous Windows, puis décision sur la liste des serveurs (D-040).

## 2026-10-09 — Deuxième essai réel : synchronisation non terminée, durée bornée
- Essai par l'utilisateur : `python -m celestia --once` → « SYNCHRONISATION REQUISE », sans erreur ni diagnostic.
- Cause : régression du correctif précédent. Chaque adresse DNS était essayée 2 s, 4 requêtes par serveur : un serveur muet pouvait occuper plus de 30 s, au-delà de l'attente fixe de `--once` ; l'affichage partait avant la fin.
- Corrections (D-047) : 1,5 s par adresse, 2 adresses au plus par requête, adresse ayant répondu mémorisée, aucune nouvelle requête après 10 s (au plus 13 s) ; `--once` annonce l'attente (au plus 18 s), signale une synchronisation non terminée et liste chaque serveur même en cas d'échec total.
- Vérification : 1 896 tests passants ; ici, réseau NTP bloqué : 10,5 s puis diagnostic complet des 5 serveurs.
- Prochaine étape : nouvel essai sous Windows.

## 2026-10-09 — Premier essai réel sous Windows, diagnostic NTP
- Essai par l'utilisateur (Windows, Python 3.11, Sainte-Marie) : `pip install -e .` puis `python -m celestia --once` → heure affichée, statut SYNCHRONISÉ, valeurs astronomiques conformes ; **1 serveur NTP retenu sur 5**, incertitude ±118 ms.
- Analyse : la borne d'erreur NTP vaut au moins la moitié de l'aller-retour (≈ 236 ms depuis Madagascar) — valeur honnête, pas un défaut. Les 4 serveurs non retenus ne sont pas identifiés par l'affichage de l'époque.
- Corrections : `udp_exchange` essaie chaque adresse résolue, IPv4 d'abord (la première adresse DNS pouvait être une IPv6 non routée) ; `Synchronisation.reports` et lignes « Serveurs NTP » dans la console (aller-retour, borne, écart, raison d'échec en français).
- Coordonnées : fichier utilisateur `coordinates.json` (−16,83333 ; 49,91666) appliqué au fichier d'état signé sur le PC, classé dans `06-DOCUMENTS` (D-046).
- Vérification : 1 891 tests passants ; ruff et `mypy --strict` propres.
- Prochaine étape : nouvel essai `python -m celestia --once` pour lire le diagnostic par serveur ; puis interface Dear PyGui.

## 2026-10-09 — Tri du dossier, progression de l'année, source de temps, prototype console
- Objectif : trier `00-ENTREE` du dossier de travail ; progression de l'année ; source de temps (NTP, horloge monotone, fichier d'état) ; première interface.
- Décisions utilisateur : D-033 confirmée ; nom CELESTIA (D-038) ; serveurs NTP (D-040) ; fichier d'état à côté de l'`.exe`, signé HMAC (D-042) ; 30 Hz (D-044).
- Dossier de travail : `00-ENTREE` trié (cahier des charges et notes → `06-DOCUMENTS`, outil NTP tiers → `04-REFERENCES`, doublons → `07-CORBEILLE`) ; `BRIEF.CLIENT.md` créé à la racine ; `LOG.md`, `LOG-PROJET.md`, `INDEX.md`, `CHANGELOG.md` du dossier mis à jour.
- Réalisé : `calendar.year` ; `timesource.sntp` (client SNTP interne, `ntplib` retiré, D-039) ; `timesource.ntp` ; `timesource.clock` (D-041) ; `timesource.state` ; `app.display` (modèle d'affichage, deux étages, D-045) ; `app.console` et `python -m celestia`.
- Vérification : 1 885 tests passants, couverture 100 % ; ruff et `mypy --strict` propres ; Python 3.11.15 et 3.13.16. Rendu console avec synchronisation simulée : instants affichés conformes à l'USNO (solstice, Pleine et Nouvelle Lune) à la seconde près après décalage.
- Limite : UDP 123 bloqué dans l'environnement de développement ; client validé contre un serveur simulé et un échange UDP local, jamais contre un serveur réel (R-20).
- Questions : toutes résolues.
- Risques : nouveaux R-20 (NTP non testé sur réseau réel), R-21 (borne de dérive supposée).
- Build : sans objet.
- Prochaine étape : premier essai réel sous Windows (`python -m celestia --once`), puis interface Dear PyGui (maquette, 30 Hz, formulaire de coordonnées et de décalage).

## 2026-10-09 — `astro.moon`, phases, dossier de travail Windows
- Objectif : position de la Lune (Meeus ch. 47), phases et fraction illuminée (ch. 48, 49) ; mise en place du dépôt dans le dossier de travail de l'utilisateur.
- Dossier utilisateur : accès accordé à `dossier de travail de l'utilisateur`. Règles du dossier lues (`AGENTS.md` racine). Archive v08 déposée via `00-ENTREE` puis classée dans `02-TRAVAIL` ; dépôt Git dépaqueté dans `02-TRAVAIL/20261009-Celestia.Code` (D-036). Cahier des charges et fichiers `HAI_project` de `00-ENTREE` lus et intégrés (D-037).
- Réalisé : `astro.moon` (ELP2000-82B complète, 37 872 termes, générée par `tools/gen_elp82b.py`) ; `astro.lunar_phases` ; `astro.angle_events` (solveur sécante commun, `astro.seasons` adapté) ; références ELP (IMCCE, identiques à CDS VI/79), ERFA `eraP06e`, JPL Horizons (Lune apparente, vecteurs, phases), USNO (phases 2000-2030).
- Vérification du portage : routine officielle ELP82B_1 compilée (gfortran 13.3, `-std=legacy -fno-automatic`) ; écart 7 × 10⁻⁷ km sur 10 dates.
- Mesures (2026-10-09, contre JPL Horizons DE441) :
  - première chaîne (ELP + nutation) : écart croissant de ~5 029"/siècle (origine inertielle J2000 non convertie) → précession générale IAU 2006 ajoutée ;
  - Lune apparente : longitude ≤ 0,35" (1975-2026), ≤ 1,45" (2100) ; latitude ≤ 0,12" ; distance ≤ 0,044 km (≤ 0,19 km en 2100) ;
  - phases (616 instants 1976-2100) : ≤ 0,72 s (1976-2026), ≤ 3,43 s (2026-2100) ;
  - fraction illuminée : ≤ 0,003 point de % ; USNO : cohérent à la minute ;
  - coût : 6,5 ms par position de la Lune ; ensemble des calculs affichés 0,31 s ; import + calculs 0,48 s ; mémoire 20 Mo (Linux, Python 3.11).
- Vérification : 1 778 tests passants, couverture 100 % ; ruff et `mypy --strict` propres ; Python 3.11.15 et 3.13.16 ; suite complète ≈ 45 s.
- Décisions : D-030 à D-037.
- Questions : nouvelle Q-015 (nom du logiciel) ; Q-007 précisée (fichier d'état signé ou chiffré).
- Risques : nouveaux R-18 (dérive ELP2000-82B), R-19 (démarrage et mémoire à mesurer sur Windows).
- Build : sans objet.
- Prochaine étape : `calendar` (progression de l'année), puis `timesource` (NTP, horloge monotone, état) pour pouvoir assembler une première interface.

## 2026-10-09 — `astro.seasons`
- Objectif : calculer les instants des équinoxes et solstices par itération sur la longitude apparente du Soleil, et les comparer à des instants publiés.
- Réalisé : `astro.seasons` — itération de Newton (dérivée numérique, pas ±1 h) jusqu'à une correction < 0,1 s, rejet des racines éloignées de plus de 60 jours de l'estimation ; événement précédent et suivant ; saison courante ; hémisphère déduit de la latitude (0 = Nord) ; libellés selon `CONTEXT.md §5.1`. Références versionnées : réponses JPL Horizons aux 203 instants calculés de 1976 à 2026, API USNO « Earth's Seasons » 2000-2030.
- Mesures (2026-10-09) :
  - contre JPL Horizons (DE441), 203 événements 1976-2026 : erreur ≤ 0,80 s, moyenne +0,22 s, écart-type 0,25 s ;
  - contre l'USNO (124 événements 2000-2030, à la minute) : écarts de −29,5 s à +41,4 s. Ils dépassent le seul arrondi à la minute (±30 s) : l'USNO sert de contrôle de cohérence, pas de mesure d'exactitude ;
  - coût : environ 4 ms par événement.
- Vérification : 491 tests passants, couverture 100 % ; ruff et `mypy --strict` propres ; Python 3.11.15 et 3.13.16.
- Décisions : D-029 (estimation initiale par mouvement moyen au lieu des tables Meeus 27.A-C).
- Questions : aucune nouvelle ; Q-006, Q-007, Q-009 ouvertes.
- Risques : aucun nouveau.
- Build : sans objet.
- Prochaine étape : `astro.moon` (position de la Lune, Meeus ch. 47), puis phases et fraction illuminée (ch. 48, 49).

## 2026-10-09 — `astro.julian`, nutation et `astro.sun`
- Objectif : implémenter le jour julien et le JDE (Meeus ch. 7), puis la position apparente du Soleil (Meeus ch. 25, 32).
- Réalisé : `astro.julian` (JDE exact en `(jour, fraction_ns)`, T, τ) ; `calendar.gregorian` complété (jour de la semaine, jour de l'année) ; `astro.vsop87_earth` généré par `tools/gen_vsop87_earth.py` (VSOP87D complète, 2 425 termes) ; `astro.nutation` (IAU 1980 complète, 106 termes ; correction d'équinoxe IAU 2000) ; `astro.sun` (VSOP87D, FK5, correction IAU 2000, nutation, aberration) ; `THIRD_PARTY_NOTICES.md`. Sources de référence versionnées : `VSOP87D.ear`, `vsop87.chk` (IMCCE, identiques à CDS VI/81), ERFA (`nut80.c`, `t_nut80.c`, `pr00.c`, `bi00.c`, licence), réponse JPL Horizons du 2026-10-09 (DE441).
- Mesures (2026-10-09, contre JPL Horizons, 30 époques 1975-2026, toutes longitudes) : Meeus pur (IAU 1976/1980) jusqu'à 0,11" en longitude, avec une dérive d'environ 0,3"/siècle ; avec correction IAU 2000, ≤ 0,034" en longitude (≈ 0,8 s sur l'instant d'un équinoxe), ≤ 0,020" en latitude, ≤ 6,3 × 10⁻⁸ ua en distance. VSOP87D : valeurs IMCCE reproduites à 10⁻¹⁰ près. Nutation : valeur de test ERFA reproduite à 10⁻¹³ rad. Temps de calcul : 0,41 ms par position (Python 3.11, Linux).
- Limite : au-delà de la couverture EOP de Horizons (2026-10-08), Horizons utilise des prédictions figées ; ces époques ne servent pas de référence.
- Vérification : 143 tests passants, couverture 100 % ; ruff et `mypy --strict` propres ; Python 3.11.15 et 3.13.16.
- Décisions : D-026 (représentation du JDE), D-027 (VSOP87D complète, nutation IAU 1980 complète), D-028 (correction d'équinoxe IAU 2000).
- Questions : aucune nouvelle ; Q-006, Q-007, Q-009 ouvertes.
- Risques : R-13 maîtrisé (mesuré) ; nouveau R-17 (avis de licence ERFA à joindre au `.exe`).
- Build : sans objet.
- Prochaine étape : `astro.seasons` (instants des équinoxes et solstices par itération sur la longitude apparente, D-018), validés contre des instants publiés (IMCCE / USNO).

## 2026-10-09 — Initialisation du dépôt et `astro.timescales`
- Objectif : créer la structure du dépôt et implémenter la conversion exacte UTC ↔ TT avec ses tests de référence.
- Réalisé : structure `src/celestia/` (`timesource`, `astro`, `calendar`, `ui`), `pyproject.toml` (ruff, `mypy --strict`, pytest), `requirements.txt` figé, `LICENSE` MIT, CI GitHub Actions (Windows, Python 3.11 et 3.13), `firmware/.clang-format`. Code : `calendar.gregorian`, `astro.constants` (table TAI − UTC, IERS Bulletin C 72 de juillet 2026, valide jusqu'au 2027-06-28), `astro.timescales`. Copie de référence IERS dans `docs/references/Leap_Second.dat` (SHA-256 `6cb6f5d4…68d7`), recoupée avec la `leap-seconds.list` IANA.
- Vérification : 72 tests passants, couverture 100 % ; ruff et `mypy --strict` propres ; Python 3.11.15 et 3.13.16 (Linux). CI Windows non encore exécutée.
- Tests de référence : J2000.0 = 2000-01-01T11:58:55,816 UTC ; TAI − UTC aux dates charnières ; 2016-12-31T23:59:60,5 UTC = 2017-01-01T00:00:36,5 TAI ; continuité à la nanoseconde à travers les 27 secondes intercalaires ; 20 000 allers-retours aléatoires exacts ; table identique au fichier IERS (dates, MJD, expiration) ; garde contre toute lecture de l'horloge système dans `src/`.
- Décisions : D-024 (représentations UTC / TAI / TT), D-025 (domaine UTC ≥ 1972-01-01).
- Questions : aucune nouvelle ; Q-006, Q-007, Q-009 toujours ouvertes.
- Risques : R-06 couvert par tests ; R-07 : table datée, contrôlée par test, expiration exposée par `is_leap_table_valid`.
- Build : sans objet (pas encore de point d'entrée `__main__.py`). Firmware : sans objet (`CMakeLists.txt` différé à l'implémentation, faute de pouvoir compiler ici).
- Prochaine étape : `astro.julian` (JD / JDE en `(jd_entier, fraction_ns)`, Meeus ch. 7), puis `astro.sun` (ch. 25, VSOP87 ch. 32).

## 2026-10-09 — Arbitrages interface, mode dégradé, firmware, calibration
- Objectif : trancher les dernières questions bloquantes avant l'initialisation du dépôt.
- Réalisé : mise à jour de `MEMORY.md`, `CONTEXT.md` (§4.2, §4.3, §4.4, §4.6, §7), `AGENTS.md`, `CONVENTIONS.md` (nouvelle §5 firmware C), `README.md`, `CHANGELOG.md`.
- Décisions : D-020 (Dear PyGui), D-021 (heure de session sans RTC, sinon masquée), D-022 (firmware C, Pico SDK), D-023 (calibration PC + EEPROM).
- Questions résolues : Q-001, Q-002, Q-013, Q-014. Restent ouvertes : Q-006, Q-007, Q-009 (non bloquantes).
- Risques : nouveaux R-15 (compatibilité GPU de Dear PyGui), R-16 (divergence de calibration PC / EEPROM).
- Build : sans objet.
- Prochaine étape : initialiser le dépôt (structure, `pyproject.toml`, `LICENSE`, `firmware/CMakeLists.txt`, CI de tests), puis implémenter `astro.timescales` avec ses tests.

## 2026-10-09 — Arbitrages matériel RTC, protection, éphémérides, affichage
- Objectif : trancher les questions bloquantes issues des arbitrages précédents.
- Réalisé : mise à jour de `MEMORY.md`, `CONTEXT.md` (§4.2, §4.3, §5.2, §6, §7), `AGENTS.md`, `README.md`, `CHANGELOG.md`.
- Décisions : D-016 (RP2040 USB-CDC + DS3231), D-017 (écriture RTC : NTP validé + cavalier), D-018 (éphémérides itératives haute précision), D-019 (UTC + décalage fixe).
- Questions résolues : Q-003, Q-010, Q-011, Q-012. Nouvelles : Q-013 (langage du firmware), Q-014 (stockage de la calibration).
- Risques : R-09 maîtrisé ; R-12 abaissé ; nouveaux R-13 (taille VSOP87), R-14 (décalage mal saisi).
- Build : sans objet.
- Prochaine étape : arbitrer Q-001, Q-002, Q-013, Q-014, puis initialiser le dépôt.

## 2026-10-09 — Arbitrages exactitude, échelles de temps, coordonnées
- Objectif : intégrer les arbitrages utilisateur sur la dérive, la conversion TT ↔ UTC et les saisons.
- Réalisé : refonte du modèle temporel (`CONTEXT.md §4`), spécification du formulaire de coordonnées (`§5`), mise à jour de `MEMORY.md`, `AGENTS.md`, `CLAUDE.md`, `CONVENTIONS.md`, `README.md`, `CHANGELOG.md`.
- Décisions : D-009 (exactitude long terme prioritaire), D-010 (RTC externe TCXO USB), D-011 (hiérarchie des sources), D-012 (calibration obligatoire), D-013 (TT ↔ UTC exact), D-014 (coordonnées), D-015 (GPS non retenu).
- Questions résolues : Q-004, Q-005, Q-008 ; Q-002 reformulée. Nouvelles : Q-010 (matériel RTC), Q-011 (protection en écriture), Q-012 (précision des éphémérides).
- Risques : R-01 maîtrisé si RTC présente ; R-02 requalifié ; nouveaux R-08 à R-12.
- Build : sans objet.
- Prochaine étape : arbitrer Q-010, Q-011, Q-012, Q-001, Q-003, puis initialiser le dépôt.

## 2026-10-09 — Cadrage et documentation initiale
- Objectif : établir la documentation de référence avant tout développement.
- Réalisé : rédaction de `README.md`, `CONTEXT.md`, `MEMORY.md`, `AGENTS.md`, `CLAUDE.md`, `CONVENTIONS.md`, `CHANGELOG.md`, `JOURNAL.md`. Aucune ligne de code.
- Décisions : D-001 à D-008.
- Questions ouvertes : Q-001 à Q-009.
- Risques identifiés : R-01 à R-07 ; R-01 (perte de la référence monotone au redémarrage hors ligne) est bloquant pour la promesse « indéréglable ».
- Build : sans objet.
- Prochaine étape : arbitrer Q-002, Q-003, Q-004 et Q-001, puis initialiser le dépôt (structure, `pyproject.toml`, `LICENSE`, CI de tests).
