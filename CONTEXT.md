# CONTEXT — CELESTIA

Dernière mise à jour : 2026-10-30

## 1. Finalité

Fournir une horloge de référence d'**exactitude maximale sur le long terme sans Internet** (D-009), dont l'heure affichée ne dépend jamais de l'horloge système Windows (modifiable par l'utilisateur ou par des logiciels tiers).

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
| C-05 | Windows 10 / 11, 64 bits |
| C-06 | Aucune saisie manuelle de temps. Les coordonnées et le décalage d'affichage ne modifient pas la référence UTC |
| C-07 | Le module RTC fonctionne sans pilote tiers sous Windows 10 / 11 (USB-CDC natif) |
| C-08 | Mémoire < 80 Mo en fonctionnement (cahier des charges §5) |
| C-09 | Démarrage < 2 s (cahier des charges §5) |
| C-10 | Aucune écriture dans le registre Windows, aucun service installé ; Windows 10 1809 et supérieur (cahier des charges §5) |
| C-11 | Tests de validation des calculs 2026 → 2100, années bissextiles comprises (cahier des charges §7, D-035) |

## 4. Modèle temporel

### 4.1 Hiérarchie des sources (D-011)

| Rang | Source | Rôle | Exactitude |
|---|---|---|---|
| 1 | NTP (client SNTP interne, D-039 ; 9 serveurs, D-040, D-048) | Étalon : met à l'heure et calibre la RTC | ~1 à quelques dizaines de ms (Internet) |
| 1 bis | Récepteur GPS USB NMEA (D-057) | Repli quand NTP échoue ; fonctionne sans réseau, y compris après redémarrage | ±0,26 s (latence supposée ≤ 500 ms, à mesurer, R-23) ; rang face à la RTC : Q-016 |
| 2 | RTC externe TCXO | Référence maîtresse hors ligne, survit aux redémarrages | ±2 ppm non calibrée (0–40 °C) ; résiduel calibré à mesurer |
| 3 | Horloge monotone (`perf_counter_ns`) | Interpolation infra-seconde entre deux fronts de la RTC | Dérive PC sans effet notable sur 1 s (µs) |
| — | Horloge système Windows | **Jamais utilisée** | — |

### 4.2 Chaîne de mesure (D-016, D-022)

1. Le DS3231 émet un front 1 Hz (sortie SQW).
2. Le firmware C du RP2040 horodate le front par interruption matérielle avec son compteur interne (résolution µs).
3. Il transmet `(seconde_rtc, compteur_mcu, température, OSF, cavalier)` par USB-CDC.
4. L'hôte enregistre `mono_rx_ns` à la réception.
5. Un filtre statistique (médiane / régression sur fenêtre glissante) estime le couple `(utc_edge_ns, mono_edge_ns)` et compense la latence USB fixe (R-08).
6. Heure courante :
```
utc_now_ns = utc_edge_ns + (mono_now_ns − mono_edge_ns) + corr_rtc_ns(t)
```
`corr_rtc_ns(t)` : correction logicielle de dérive de la RTC (§4.3).

### 4.3 Calibration (D-012, D-023) et écriture (D-017)

- À chaque synchronisation NTP : mesure de l'écart `RTC − UTC_ntp` (plusieurs requêtes, serveurs multiples, rejet des valeurs aberrantes, pondération par délai aller-retour).
- Estimation de la dérive `rtc_drift_ppm` par régression sur l'historique des écarts (fenêtre ≥ 24 h recommandée).
- Correction grossière : registre de vieillissement du DS3231 (pas ≈ 0,1 ppm).
- Correction fine : résidu appliqué en logiciel dans `corr_rtc_ns(t)`.
- **Écriture de la RTC et de l'EEPROM** : requiert à la fois une synchro NTP validée par le logiciel et le cavalier d'autorisation présent sur le module. Sans cavalier, le firmware refuse la commande et le signale. L'état du cavalier est remonté à l'interface.
- Sans cavalier, la calibration reste possible en logiciel seul (correction fine, stockée sur le PC) ; la remise à l'heure matérielle et l'écriture en EEPROM sont bloquées.
- **Stockage** : fichier d'état sur le PC (Q-007) et EEPROM AT24C32 du module si détectée. Chaque enregistrement porte l'identifiant unique du module et un horodatage UTC ; en cas de divergence, l'enregistrement le plus récent prévaut (R-16).

### 4.4 Incertitude affichée

```
u(t) = u_ntp + u_usb + |k_residuel_ppm| × 10⁻⁶ × (t − t_dernière_synchro) + u_thermique
```

| État affiché | Condition |
|---|---|
| SYNCHRONISÉ | Synchro NTP récente valide |
| RTC CALIBRÉE | Hors ligne, RTC calibrée |
| RTC NON CALIBRÉE | Hors ligne, historique insuffisant |
| NON VÉRIFIÉ | Drapeau OSF levé (pile RTC), ou RTC absente avec synchro NTP durant la session (D-021) |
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

### 5.3 Fichier d'état (implémenté, D-042)
- `celestia-state.json` à côté de l'`.exe` ; repli sur `%LOCALAPPDATA%\CELESTIA` si ce dossier n'est pas inscriptible.
- JSON lisible : version, latitude, longitude, décalage ; signature HMAC-SHA256 du contenu canonique. Un fichier modifié ou invalide est ignoré, l'écran le signale et les valeurs par défaut s'appliquent. La clé est publique (logiciel libre) : la signature détecte une modification, elle ne la rend pas impossible.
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

Implémentés : `calendar.gregorian`, `astro.constants`, `astro.timescales`, `astro.julian`, `astro.vsop87_earth`, `astro.nutation`, `astro.sun`, `astro.angle_events`, `astro.seasons`, `astro.elp82b_data`, `astro.moon`, `astro.lunar_phases`, `calendar.year`, `timesource.sntp`, `timesource.ntp`, `timesource.clock`, `timesource.state`, `timesource.anchor`, `timesource.gps`, `astro.horizon`, `app.display`, `app.console`, `app.gui_view`, `app.gui`. Restent : `timesource.rtc`, `firmware/`, build `.exe`.

| Module | Responsabilité | Dépendances |
|---|---|---|
| `timesource.sntp` | Client SNTP horodaté par le compteur monotone | stdlib (`socket`) |
| `timesource.ntp` | Plusieurs serveurs, combinaison, rejet des faux-tickers | stdlib |
| `timesource.gps` | Récepteur GPS USB : trames RMC, salves horodatées, intersection (D-057) | `pyserial` |
| `timesource.rtc` | Protocole USB-CDC, lecture des fronts, écriture contrôlée, OSF, cavalier, EEPROM, température | `pyserial` |
| `timesource.clock` | Fusion des sources, interpolation, incertitude, état ; instant figé d'avant redémarrage (D-059) | stdlib |
| `timesource.state` | Réglages signés (coordonnées, décalage ; calibration RTC à venir) | stdlib |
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
| `firmware/` | RP2040 : horodatage du front 1 Hz, protocole, contrôle du cavalier, accès EEPROM | C, Pico SDK (D-022) |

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
| QPC | QueryPerformanceCounter, compteur utilisé par `perf_counter` |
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
- Analog Devices (Maxim), fiche technique DS3231.
- Raspberry Pi Ltd, fiche technique RP2040 et documentation Pico SDK.
- IMCCE (Observatoire de Paris) et USNO — éphémérides de validation.
