# CONTEXT — CELESTIA

Dernière mise à jour : 2026-12-27

## 1. Finalité

Fournir une horloge de référence d'**exactitude maximale sur le long terme sans Internet** (D-009), dont l'heure affichée ne dépend jamais de l'horloge du système (modifiable par l'utilisateur ou par des logiciels tiers). Logiciel libre et gratuit, diffusé pour Windows et Linux (D-060, D-068).

## 2. Périmètre

### Inclus (v1.0)
- Affichage temporel : HH:MM:SS.mmm (24 h), jour de semaine, date, bissextile, jour de l'année, progression annuelle (%).
- Saisons : saison courante, prochain équinoxe/solstice (date + heure), décompte en jours.
- Lune : phase, fraction illuminée, âge, prochaines Nouvelle et Pleine Lune.
- Synchronisation NTP et calibration.
- Module RTC externe USB (TCXO) et son firmware (D-010, D-016, D-022).
- Indicateur d'état de la source et d'incertitude estimée.
- Formulaire : coordonnées géographiques (D-014) et décalage horaire fixe (D-019).
- Interface (cahier des charges §2.5, D-037) : fenêtre unique, premier plan optionnel, plein écran possible, contraste élevé, thème sombre par défaut, réduction dans la barre des tâches. Maquette textuelle : cahier des charges §4.
- Interface en français et en anglais (D-061) ; chiffres de l'heure plus fins que l'incertitude atténués (D-062).
- Publication gratuite : exécutables Windows et Linux, firmware, empreintes et attestation de provenance (D-068).

### Exclu
- Réglage manuel de l'heure ou de la date (interdit par conception).
- Modification de l'horloge système Windows.
- Utilisation du fuseau horaire Windows.
- Installation, services Windows, droits administrateur.
- Toute dépendance réseau après la première synchronisation.
- GPS : non retenu en v1.0 (D-015), révisé : récepteur USB NMEA en repli de NTP (D-057).

## 3. Contraintes non fonctionnelles

| ID | Contrainte |
|---|---|
| C-01 | Un seul `.exe` portable |
| C-02 | Taille < 20 Mo |
| C-03 | 100 % offline après synchronisation initiale |
| C-04 | Licence MIT, dépendances compatibles |
| C-05 | Windows 10 / 11 (64 bits) et Linux x86-64 (D-060) |
| C-06 | Aucune saisie manuelle de temps. Les coordonnées et le décalage d'affichage ne modifient pas la référence UTC |
| C-07 | Le module RTC fonctionne sans pilote tiers sous Windows 10 / 11 et Linux (USB-CDC natif) |
| C-08 | Mémoire < 80 Mo en fonctionnement (cahier des charges §5) |
| C-09 | Démarrage < 2 s (cahier des charges §5) |
| C-10 | Aucune écriture dans le registre Windows, aucun service installé ; Windows 10 1809 et supérieur (cahier des charges §5) |
| C-11 | Tests de validation des calculs 2026 → 2100, années bissextiles comprises (cahier des charges §7, D-035) |

## 4. Modèle temporel

### 4.1 Hiérarchie des sources (D-011)

| Rang | Source | Rôle | Exactitude |
|---|---|---|---|
| 1 | NTP (client SNTP interne, D-039 ; 9 serveurs, D-040, D-048) | Étalon : met à l'heure et calibre la RTC | ~1 à quelques dizaines de ms (Internet) |
| 1 bis | Récepteur GPS USB NMEA (D-057) | Repli quand NTP échoue ; fonctionne sans réseau, y compris après redémarrage. Avec le module RTC : recale le module par logiciel, sans rien y écrire (D-063) | ±0,26 s (latence supposée ≤ 500 ms, à mesurer, R-23) |
| 2 | RTC externe TCXO (implémentée, D-064 à D-066, D-078) | Référence maîtresse hors ligne, survit aux redémarrages | Borne de dérive 7 ppm avant mesure (0–40 °C), 8,5 ppm au-delà ; après mesure : borne mesurée + 0,5 ppm supposé (D-065). Résiduel réel à mesurer (R-25, R-26) |
| 3 | Compteur monotone (`timesource.counter` : QueryPerformanceCounter sous Windows, `CLOCK_BOOTTIME` sous Linux) | Interpolation infra-seconde entre deux fronts de la RTC ; sans RTC, depuis la dernière synchronisation | Dérive PC sans effet notable sur 1 s (µs) |
| — | Horloge du système | **Jamais utilisée** | — |

Quand le module donne l'heure et qu'une synchronisation interpolée par le compteur du PC existe aussi, la lecture dont la borne d'erreur est la plus étroite est retenue (D-066).

### 4.2 Chaîne de mesure (D-016, D-022)

Implémentée (`timesource.rtc`, `firmware/`, protocole `firmware/PROTOCOL.md` version 1.0, D-064).

1. Le DS3231 émet un signal 1 Hz (sortie SQW) ; son front descendant marque les secondes.
2. Le firmware C du RP2040 horodate ce front par interruption matérielle avec son compteur interne (résolution µs).
3. Il transmet `(séquence, seconde_rtc, compteur_mcu, température, drapeaux)` par USB-CDC ; les drapeaux portent OSF, cavalier, EEPROM, erreur du bus.
4. Après chaque front, l'hôte interroge le module : les compteurs du module à la réception et à l'émission, et ceux de l'hôte avant l'envoi et à la réponse, donnent la correspondance des deux compteurs à la moitié de l'aller-retour USB près (comme NTP). Le front est daté sur le compteur de l'hôte par cet échange, postérieur au front de quelques millisecondes (remplace le filtrage statistique prévu, R-08).
5. Heure courante :
```
tai_now_ns = rtc_edge_ns + (mono_now_ns − mono_edge_ns) + décalage(t)
```
`décalage(t) = TAI − RTC`, prédit par la calibration (§4.3). Le décalage est rapporté à TAI, continu : une seconde intercalaire de UTC ne le perturbe pas.

Le module ne donne aucune heure si : aucun front depuis 2,5 s ; DS3231 muet ; jamais calibré ; heure réécrite depuis la calibration (compteur de génération).

Drapeau OSF levé (oscillateur arrêté pendant une durée inconnue, pile de sauvegarde) : l'heure du module retarde d'une durée inconnue. Elle est donnée comme **douteuse** (D-078, remplace D-067) : l'horloge ne l'affiche que si elle n'a rien d'autre — toute synchronisation, même ancienne dans la session, passe avant, ainsi que l'instant figé s'il est postérieur — avec l'état NON VÉRIFIÉ, l'incertitude déclarée inconnue, tous les chiffres atténués et un avertissement. Une heure antérieure à la dernière calibration n'est pas donnée (registres perdus avec l'alimentation).

### 4.3 Calibration (D-012, D-023) et écriture (D-017)

Implémentée (`timesource.rtc_calibration`, D-065).

- À chaque synchronisation (NTP, ou GPS si NTP est injoignable, D-063) : mesure du décalage `TAI − RTC` au front le plus proche (à moins de 5 s), avec la borne d'erreur de la synchronisation.
- Dérive : entre les deux mesures de l'historique (24 au plus) qui donnent la plus petite borne `(e_i + e_j) / écart`, à partir de 6 h d'écart et dès que cette borne passe sous la borne non calibrée.
- Discipline : l'intervalle prédit et l'intervalle mesuré sont croisés ; s'ils sont disjoints, l'historique est abandonné, la synchronisation l'emporte et l'écran le signale.
- Correction grossière : registre de vieillissement du DS3231 (pas ≈ 0,1 ppm ; une valeur positive ralentit l'oscillateur), quand \|dérive\| ≥ 0,2 ppm est connue à 0,05 ppm près ; NTP et cavalier requis.
- Correction fine : dérive mesurée appliquée en logiciel dans `décalage(t)`.
- Mise à l'heure matérielle : seulement si la RTC s'écarte de UTC de plus de 0,5 s ou si OSF est levé ; NTP et cavalier requis.
- **Écriture de la RTC et de l'EEPROM** : requiert à la fois une synchro NTP validée par le logiciel et le cavalier d'autorisation présent sur le module. Sans cavalier, le firmware refuse la commande et le signale. L'état du cavalier est remonté à l'interface.
- Sans cavalier, la calibration reste possible en logiciel seul (correction fine, stockée sur le PC) ; la remise à l'heure matérielle et l'écriture en EEPROM sont bloquées.
- **Stockage** : fichier `celestia-rtc.json` signé à côté du fichier d'état (identifiant unique du module, génération, historique) et EEPROM AT24C32 du module si détectée (enregistrement `CL1`, au plus 192 octets, somme CRC-32 : ancre et les deux mesures qui donnent la dérive). Chaque enregistrement est horodaté ; en cas de divergence, le plus récent prévaut (R-16). Un enregistrement d'une autre génération est ignoré.

### 4.4 Incertitude affichée

```
u(t) = u_ntp + u_usb + |k_residuel_ppm| × 10⁻⁶ × (t − t_dernière_synchro) + u_thermique
```

| État affiché | Condition |
|---|---|
| SYNCHRONISÉ | Synchro NTP récente valide |
| RTC CALIBRÉE | Heure du module, dérive mesurée, synchronisation de plus de 30 min ou absente |
| RTC NON CALIBRÉE | Heure du module, dérive non encore mesurée (ou température hors de la plage de la mesure) |
| NON VÉRIFIÉ | RTC absente ou inutilisable, avec synchro NTP durant la session (D-021) ; ou, sans aucune autre source, heure d'un module dont l'oscillateur s'est arrêté (OSF) : incertitude inconnue (D-078) |
| FIGÉ · DERNIÈRE SYNCHRO | RTC absente, aucune synchro depuis le démarrage du PC, mais une ancre conservée d'avant le redémarrage : instant de la dernière synchro affiché figé, temps écoulé inconnu (D-059) |
| SYNCHRONISATION REQUISE | RTC absente, aucune synchro NTP depuis le lancement et aucune ancre : heure masquée (D-021) |

Sans RTC (implémenté, `timesource.clock`, D-041) : SYNCHRONISÉ jusqu'à 30 min après la dernière synchronisation (resynchronisation toutes les 15 min si le réseau est disponible), puis NON VÉRIFIÉ. Incertitude = borne d'erreur NTP + dérive × temps écoulé ; dérive bornée à 100 ppm tant qu'elle n'est pas mesurée entre deux synchronisations distantes d'au moins 15 min.

Lancement sans réseau (implémenté, `timesource.anchor`, D-054) : dans la même session de démarrage du PC, reprise depuis la dernière synchronisation conservée (statut NON VÉRIFIÉ, incertitude = borne de l'ancre + 16 ms + 100 ppm × temps écoulé) ; après un redémarrage, l'ancre ne donne aucune heure courante : l'interface complète est affichée **figée** à l'instant de la dernière synchronisation (statut FIGÉ · DERNIÈRE SYNCHRO, bandeau, durées relatives étiquetées « à l'instant figé », panneau Ombre masqué, D-059), jusqu'à une synchronisation NTP ou GPS, ou au module RTC.

### 4.4 bis Synchronisation NTP (implémentée, D-039, D-040)
- Client SNTP interne (RFC 5905, mode client) : requête avec un nonce aléatoire dans l'horodatage d'émission, horodatage t1 et t4 par `time.perf_counter_ns()` ; l'horloge système n'est jamais lue.
- Par échange : délai δ = (t4 − t1) − (t3 − t2) ; UTC à t4 = t3 + δ/2 ; borne d'erreur = δ/2 + délai racine/2 + dispersion racine.
- Rejet : mode ≠ serveur, version ≠ 3/4, strate 0 (kiss-o'-death) ou > 15, indicateur de saut 3, nonce non renvoyé, horodatages nuls.
- Serveurs (D-040, D-048) : `time.cloudflare.com`, `0.mg.pool.ntp.org`, `1.mg.pool.ntp.org`, `2.mg.pool.ntp.org`, `0.pool.ntp.org`, `0.fr.pool.ntp.org`, `0.europe.pool.ntp.org`, `0.africa.pool.ntp.org`, `ntp.obspm.fr` (le LNE-OP demande à être informé d'un usage régulier). Une seule source par réseau (IPv4 /24, IPv6 /48). 4 requêtes par serveur espacées de 2 s, en parallèle entre serveurs.
- Combinaison : meilleur échantillon par serveur ; médiane des décalages ; un serveur est retenu si son décalage tient dans sa borne d'erreur plus celle du serveur médian ; borne finale : intervalle de majorité (algorithme de Marzullo, RFC 5905 §11.2.1, D-049), repli sur la borne conservatrice si aucune majorité ne se recouvre.
- Limites : une seconde intercalaire insérée n'est pas représentable dans un horodatage NTP (jusqu'à 1 s d'écart pendant cette seconde) ; ère NTP résolue par un pivot valable jusqu'en 2162.

### 4.5 Échelles de temps (D-013)

| Échelle | Usage |
|---|---|
| UTC | Référence interne (NTP, RTC) |
| Heure affichée | UTC + décalage fixe (D-019) |
| TT | Argument et résultat des formules Meeus (JDE) |

- `TT = UTC + (TAI − UTC)(t) + 32,184 s`.
- `UTC = TT − 32,184 s − (TAI − UTC)(t)`, `(TAI − UTC)` évalué à l'instant UTC visé.
- Représentations (D-024) : UTC = `UtcTime(days, tod_ns)` — jour UTC depuis 1970-01-01 et nanosecondes depuis 00:00:00 de ce jour ; un jour dure 86 400 s plus les secondes intercalaires insérées à sa fin, donc 23:59:60 est représentable. TAI = ns depuis 1970-01-01T00:00:00 TAI. TT = ns depuis J2000.0 (2000-01-01T12:00:00 TT).
- Les deux sens sont calculés en forme fermée (recherche dichotomique dans la table), sans itération ; la conversion est bijective et tout aller-retour est exact à la nanoseconde, secondes intercalaires comprises.
- Domaine (D-025) : UTC ≥ 1972-01-01 ; avant, `TimescaleRangeError`.
- Table des secondes intercalaires : historique IERS complet depuis 1972, embarqué dans `astro/constants.py` (Bulletin C 72, juillet 2026 ; validité jusqu'au 2027-06-28). Copie du fichier source dans `docs/references/Leap_Second.dat`, comparée à la table par les tests. Au-delà de la validité : dernière valeur conservée, `is_leap_table_valid` renvoie faux, signalement à l'écran (R-07).
- UT1 est assimilé à UTC (`|UT1 − UTC| < 0,9 s`). Aucune estimation polynomiale de ΔT n'est utilisée pour l'époque courante.
- Jours juliens manipulés sous forme `(jd_entier, fraction_ns)` ou nanosecondes entières ; aucun aller-retour en `float` seul.
- La RTC stocke UTC. La seconde 60 n'est pas représentable : une seconde intercalaire est traitée lors de la synchro NTP suivante.

### 4.4 ter Affichage de l'exactitude (D-062)
Un chiffre de `HH:MM:SS.mmm` est certain quand l'incertitude est inférieure à son poids. Les chiffres qui ne le sont pas sont atténués (interface) ou en demi-teinte (console ANSI). Exemple : à ±171 ms, `HH:MM:SS.` est certain et les trois chiffres des millisecondes sont atténués.

### 4.6 Limites physiques (à ne pas atténuer)
- Sans RTC ni réseau après un redémarrage, aucune source indépendante n'existe : aucune heure courante n'est affichée ; seul l'instant de la dernière synchronisation, figé et signalé comme tel, l'est (D-021, D-059).
- L'affichage à la milliseconde est une résolution. L'exactitude est celle indiquée par `u(t)`.
- Le résiduel de dérive après calibration dépend de la stabilité thermique et du vieillissement. Il doit être mesuré sur matériel réel avant toute communication de chiffre.
- Le cavalier protège contre une écriture logicielle, pas contre une personne ayant un accès physique au module.

## 5. Formulaire de configuration

### 5.1 Coordonnées géographiques (D-014)
- Champs : latitude et longitude en degrés décimaux, WGS 84. Saisie DMS acceptée et convertie.
- Validation : latitude ∈ [−90 ; 90], longitude ∈ [−180 ; 180]. Rejet explicite hors bornes.
- Persistance dans le fichier d'état (§5.3).
- Bouton « Position du récepteur GPS » (D-072, `timesource.gps.read_position`) : lit latitude et longitude dans les trames RMC valides d'un récepteur GPS USB (port en lecture seule, 5 s d'écoute par port, médiane de 3 positions concordantes à 0,01° près) et remplit les deux champs, arrondis à 5 décimales (≈ 1 m). Facultatif ; rien n'est enregistré avant « Enregistrer » ; aucun échange réseau. Aucun service de localisation du système ni par adresse IP.
- Hémisphère : latitude ≥ 0 → Nord ; < 0 → Sud. La latitude 0 est classée Nord par convention documentée.
- Libellés des saisons :

| Événement | Nord | Sud |
|---|---|---|
| Équinoxe de mars | Printemps | Automne |
| Solstice de juin | Été | Hiver |
| Équinoxe de septembre | Automne | Printemps |
| Solstice de décembre | Hiver | Été |

- Les instants d'équinoxe et de solstice sont planétaires : ils ne dépendent pas des coordonnées.
- Les coordonnées ne servent jamais à déduire le fuseau horaire.

### 5.2 Décalage horaire fixe (D-019)
- Plage : −12:00 à +14:00, pas de 15 min.
- Appliqué uniquement à l'affichage ; la référence UTC, la RTC et les calculs restent en UTC / TT.
- Étiquette `UTC±hh:mm` toujours visible à côté de l'heure.
- Aucune règle d'heure d'été automatique.
- Persistance dans le fichier d'état.

### 5.3 Fichier d'état (implémenté, D-042, D-061)
- `celestia-state.json` à côté de l'exécutable ; repli sur `%LOCALAPPDATA%\CELESTIA` (Windows) ou `$XDG_DATA_HOME/celestia` (Linux, par défaut `~/.local/share/celestia`) si ce dossier n'est pas inscriptible.
- JSON lisible, version 2 : latitude, longitude, décalage, langue (`fr`, `en` ou non choisie) ; les fichiers version 1 restent lus ; signature HMAC-SHA256 du contenu canonique. Un fichier modifié ou invalide est ignoré, l'écran le signale et les valeurs par défaut s'appliquent. La clé est publique (logiciel libre) : la signature détecte une modification, elle ne la rend pas impossible.
- Écriture atomique (fichier temporaire puis remplacement). Aucune heure n'est stockée (D-006).
- Sans coordonnées : hémisphère Nord par défaut, avec avertissement (D-043).

## 6. Calculs astronomiques (Jean Meeus, *Astronomical Algorithms*, 2e éd., 1998)

| Calcul | Chapitre |
|---|---|
| Jour julien / date calendaire | 7 |
| Temps dynamique / ΔT | 10 (référence uniquement, cf. §4.5) |
| Nutation (IAU 1980, 106 termes) | 22 |
| Coordonnées du Soleil | 25 |
| Équinoxes et solstices (estimation initiale) | 27 |
| Terre, VSOP87D complète (D-027) | 32 |
| Position de la Lune : ELP2000-82B complète (D-030) | 47 |
| Fraction illuminée | 48 |
| Phases de la Lune (mois synodique moyen pour l'estimation initiale, D-032) | 49 |

### Position du Soleil (implémentée, D-027, D-028)
Chaîne de `astro.sun`, pour un instant TT :
1. Terre héliocentrique L, B, R : VSOP87D complète (2 425 termes), écliptique et équinoxe de la date (ch. 32).
2. Soleil géométrique : L + 180°, −B (ch. 25).
3. Passage au FK5 (éq. 32.3).
4. Correction d'équinoxe IAU 2000 : biais de repère et vitesse de précession (D-028).
5. Nutation en longitude IAU 1980, 106 termes (ch. 22).
6. Aberration : −20,4898" / R (éq. 25.10).

Exactitude mesurée contre JPL Horizons (DE441) sur 1975-2026 : ≤ 0,034" en longitude (≈ 0,8 s sur l'instant d'un équinoxe), ≤ 0,020" en latitude. Sans l'étape 4 : ≤ 0,11", avec une dérive d'environ 0,3"/siècle.

### Équinoxes, solstices et saisons (implémentés, D-018, D-029)
- `astro.seasons` : itération sur la longitude apparente du Soleil par le solveur commun `astro.angle_events` (méthode de la sécante, D-034), arrêt quand la correction est < 0,1 s ; estimation initiale par le mouvement moyen (D-029) ; racine rejetée si elle est à plus de 60 jours de l'estimation.
- Saison courante : quadrant de la longitude apparente + hémisphère (§5.1).
- Exactitude mesurée contre JPL Horizons (203 événements, 1976-2026) : ≤ 0,80 s.

### Position de la Lune (implémentée, D-030, D-031)
Chaîne de `astro.moon`, pour un instant TT :
1. ELP2000-82B complète (37 872 termes), portage de la routine IMCCE ELP82B_1 : longitude sur l'écliptique moyen de la date comptée depuis l'origine inertielle J2000, latitude, distance.
2. Précession générale en longitude IAU 2006 (ERFA `eraP06e`) : passage à l'équinoxe moyen de la date.
3. Temps de lumière géocentrique : position prise à t − R/c.
4. Nutation en longitude IAU 1980 (ch. 22), à t.

Exactitude mesurée contre JPL Horizons (DE441) : longitude ≤ 0,35" (1975-2026), ≤ 1,45" (2100) ; latitude ≤ 0,12" ; distance ≤ 0,044 km (≤ 0,19 km en 2100). Portage contrôlé contre la routine officielle compilée : 7 × 10⁻⁷ km. Coût : 6,5 ms par position.

### Phases, fraction illuminée, âge (implémentés, D-032, D-033)
- `astro.lunar_phases` : instants des phases principales par itération (`angle_events`) sur l'élongation apparente Lune − Soleil = 0°, 90°, 180°, 270°.
- Fraction illuminée : Meeus éq. 48.1 à 48.3 avec les positions apparentes.
- Âge : temps écoulé depuis la Nouvelle Lune précédente.
- Nom de phase : phase principale dans les ±12 h de son instant, sinon croissant / gibbeuse, croissante / décroissante (D-033).
- Exactitude mesurée contre JPL Horizons : phases ≤ 0,72 s (1976-2026), ≤ 3,43 s (2026-2100) ; fraction illuminée ≤ 0,003 point de %. Calcul complet de l'affichage (Nouvelle et Pleine Lune suivantes, âge, nom, saison) : 0,31 s.

## 7. Architecture cible (proposition, non actée)

Tous les modules ci-dessous sont implémentés. Le firmware compilé est exécuté sur un Raspberry Pi Pico émulé (`firmware/emulation/`, D-076). Reste : essai du module RTC sur matériel réel (R-25).

| Module | Responsabilité | Dépendances |
|---|---|---|
| `timesource.sntp` | Client SNTP horodaté par le compteur monotone | stdlib (`socket`) |
| `timesource.ntp` | Plusieurs serveurs, combinaison, rejet des faux-tickers | stdlib |
| `timesource.gps` | Récepteur GPS USB : trames RMC, salves horodatées, intersection (D-057) ; position pour le formulaire (D-072) | `pyserial` |
| `timesource.counter` | Compteur monotone unique (QPC sous Windows, `CLOCK_BOOTTIME` sous Linux) | stdlib |
| `timesource.rtc_protocol` | Trames du protocole série du module, version 1.0 (fonctions pures) | stdlib |
| `timesource.rtc_calibration` | Décalage TAI − RTC, dérive, discipline, fichier signé, enregistrement EEPROM (fonctions pures) | stdlib |
| `timesource.rtc` | Détection passive, datation des fronts, écritures contrôlées, OSF, cavalier, EEPROM, température | `pyserial` |
| `timesource.clock` | Fusion des sources (synchronisations, module RTC), interpolation, incertitude, état ; instant figé d'avant redémarrage (D-059) | stdlib |
| `timesource.state` | Réglages signés (coordonnées, décalage, langue) | stdlib |
| `astro.timescales` | UTC ↔ TT, table TAI − UTC | stdlib |
| `astro.julian` | JDE exact, siècles et millénaires juliens | stdlib |
| `astro.vsop87_earth` | Séries VSOP87D de la Terre (généré) | — |
| `astro.nutation` | Nutation IAU 1980, correction d'équinoxe IAU 2000 | stdlib (`math`) |
| `astro.sun` | Position géométrique et apparente du Soleil | stdlib (`math`) |
| `astro.angle_events` | Solveur d'instants (sécante) commun | stdlib |
| `astro.seasons` | Équinoxes, solstices, saison courante, hémisphère | stdlib (`math`) |
| `astro.elp82b_data` | Séries ELP2000-82B (généré) | — |
| `astro.moon` | Position apparente de la Lune | stdlib (`math`) |
| `astro.lunar_phases` | Phases, fraction illuminée, âge, nom de phase | stdlib (`math`) |
| `calendar.gregorian` | Date ↔ numéro de jour, bissextile, longueur des mois | stdlib |
| `calendar.year` | Heure affichée (UTC + décalage), progression de l'année | stdlib |
| `app.display` | Modèle d'affichage (valeurs et libellés de la maquette) | stdlib |
| `app.console` | Prototype console `python -m celestia` | stdlib |
| `astro.horizon` | Soleil local (azimut, hauteur), ombre du gnomon, estimation solaire (D-056) | stdlib (`math`) |
| `app.gui_view` | Modèle de l'interface : libellés, couleurs d'état, disque lunaire, saisie des coordonnées (décimal ou DMS) | stdlib |
| `app.gui` | Interface graphique, formulaire « Réglages », 30 Hz (D-044) ; calculs astronomiques en tâche de fond (D-045) | Dear PyGui (D-020) |
| `app.i18n`, `app.i18n_en` | Langue de l'interface : textes français du code, traduction anglaise (D-061) | stdlib |
| `firmware/` | RP2040 : horodatage du front 1 Hz, protocole, contrôle du cavalier, accès EEPROM ; cœur portable testé sur l'hôte | C, Pico SDK 2.1.1 (D-022) |

Règles :
- `astro` et `calendar` : fonctions pures, sans E/S.
- `app` (console et interface) consomme `timesource`, `astro`, `calendar` ; il ne lit jamais l'horloge système.
- Temps interne en nanosecondes entières.

## 8. Glossaire

| Terme | Définition |
|---|---|
| HAI | Horloge Astronomique Indéréglable |
| NTP | Network Time Protocol |
| RTC | Real-Time Clock, horloge matérielle sur pile |
| TCXO | Oscillateur à quartz compensé en température |
| SQW | Sortie signal carré du DS3231 (1 Hz utilisé) |
| OSF | Oscillator Stop Flag : indique un arrêt de l'oscillateur RTC |
| EEPROM | Mémoire non volatile du module (AT24C32), stocke la calibration |
| USB-CDC | Classe USB série reconnue nativement par Windows 10/11 |
| RP2040 | Microcontrôleur du Raspberry Pi Pico |
| Pico SDK | Kit de développement C/C++ officiel du RP2040 |
| Cavalier | Pont physique sur le module autorisant l'écriture de la RTC et de l'EEPROM |
| ELP2000-82B | Théorie semi-analytique du mouvement de la Lune (Chapront-Touzé et Chapront), constantes ajustées sur DE200/LE200 |
| Élongation | Différence des longitudes apparentes Lune − Soleil ; 0°, 90°, 180°, 270° aux phases principales |
| VSOP87 | Théorie analytique des mouvements planétaires (Bretagnon et Francou) |
| QPC | QueryPerformanceCounter, compteur utilisé par `perf_counter` (Windows) |
| Génération | Compteur conservé dans la RTC, incrémenté à chaque écriture de l'heure ; date les calibrations |
| OSF levé | La RTC s'est arrêtée pendant une durée inconnue : son heure retarde d'autant, jusqu'à une remise à l'heure |
| ppm | Partie par million ; 1 ppm ≈ 0,0864 s/jour |
| JD / JDE | Jour julien (UT) / Jour julien des éphémérides (TT) |
| TT / TAI / UTC / UT1 | Temps Terrestre / Temps Atomique International / Temps Universel Coordonné / Temps Universel rotationnel |
| ΔT | TT − UT1 |
| WGS 84 | Système géodésique de référence des coordonnées |

## 9. Références
- J. Meeus, *Astronomical Algorithms*, 2e éd., Willmann-Bell, 1998.
- P. Bretagnon, G. Francou, « Planetary theories in rectangular and spherical variables: VSOP87 solutions », *Astronomy & Astrophysics*, 1988.
- RFC 5905 — Network Time Protocol v4.
- IERS Bulletin C — secondes intercalaires ; fichier `Leap_Second.dat` (Bulletin 72, juillet 2026).
- IAU 1991, résolution A4, recommandation IV — définition de TT (TT − TAI = 32,184 s).
- H. Hinnant, *chrono-Compatible Low-Level Date Algorithms* — conversions date ↔ numéro de jour.
- IMCCE, fichiers `VSOP87D.ear` et `vsop87.chk` (identiques à CDS VI/81).
- ERFA (dérivé de IAU SOFA), `eraNut80`, `eraPr00`, `eraBi00` — BSD-3-Clause.
- M. Chapront-Touzé, J. Chapront, ELP 2000-82B (A&A 124, 50, 1983 ; A&A 190, 342, 1988), IMCCE / CDS VI/79 ; routine ELP82B_1.
- ERFA `eraP06e` (précession IAU 2006).
- JPL Horizons (DE441) — référence de mesure du Soleil, de la Lune, des saisons et des phases.
- Cahier des charges v1.0, octobre 2026 (`00-ENTREE/Cahier des charges - Horloge autonome.docx` du dossier de travail).
- USNO, API « Earth's Seasons » et « Moon phases » — contrôle de cohérence des instants à la minute.
- CGPM 2022, résolution 4 — avenir de UTC.
- Analog Devices (Maxim), fiche technique DS3231 (stabilité, vieillissement, registre de vieillissement, relance de la seconde à l'écriture) ; note « Tips for Writing Bulletproof Real-Time Clock Control Code ».
- `firmware/PROTOCOL.md` — protocole série du module, version 1.0.
- Raspberry Pi Ltd, fiche technique RP2040 et documentation Pico SDK.
- IMCCE (Observatoire de Paris) et USNO — éphémérides de validation.
