"""English text of every French display string (D-061).

Keys are the French source strings exactly as written in the code;
``tests/test_i18n.py`` checks that every string passed to ``tr`` has an entry
here with the same ``{placeholders}``.
"""

from typing import Final

ENGLISH: Final[dict[str, str]] = {
    # Statuses, seasons, events, phases ---------------------------------------------------------
    "SYNCHRONISÉ": "SYNCHRONISED",
    "NON VÉRIFIÉ": "UNVERIFIED",
    "SYNCHRONISATION REQUISE": "SYNCHRONISATION REQUIRED",
    "FIGÉ · DERNIÈRE SYNCHRO": "FROZEN · LAST SYNC",
    "RTC CALIBRÉE": "RTC CALIBRATED",
    "RTC NON CALIBRÉE": "RTC UNCALIBRATED",
    "Printemps": "Spring",
    "Été": "Summer",
    "Automne": "Autumn",
    "Hiver": "Winter",
    "Équinoxe de mars": "March equinox",
    "Solstice de juin": "June solstice",
    "Équinoxe de septembre": "September equinox",
    "Solstice de décembre": "December solstice",
    "Nouvelle Lune": "New Moon",
    "Premier croissant": "Waxing crescent",
    "Premier quartier": "First quarter",
    "Gibbeuse croissante": "Waxing gibbous",
    "Pleine Lune": "Full Moon",
    "Gibbeuse décroissante": "Waning gibbous",
    "Dernier quartier": "Last quarter",
    "Dernier croissant": "Waning crescent",
    "Nord": "North",
    "Sud": "South",
    # Main screen -------------------------------------------------------------------------------
    "CELESTIA - Horloge astronomique": "CELESTIA - Astronomical clock",
    "CELESTIA — HORLOGE ASTRONOMIQUE": "CELESTIA — ASTRONOMICAL CLOCK",
    "HORLOGE ASTRONOMIQUE": "ASTRONOMICAL CLOCK",
    "Réglages": "Settings",
    "Aucune heure n'est affichée sans source vérifiée.": (
        "No time is shown without a verified source."
    ),
    "Les chiffres atténués sont plus fins que l'incertitude affichée : ils ne sont pas garantis.": (
        "Dimmed digits are finer than the uncertainty shown: they are not guaranteed."
    ),
    "Incertitude {uncertainty} ({drift})": "Uncertainty {uncertainty} ({drift})",
    "dérive mesurée": "measured drift",
    "dérive estimée": "estimated drift",
    "Instant figé {uncertainty} · temps écoulé : inconnu": (
        "Frozen instant {uncertainty} · elapsed time: unknown"
    ),
    "Dernière synchro : {instant} · aucune source de temps depuis le redémarrage du PC": (
        "Last sync: {instant} · no time source since the PC restarted"
    ),
    "Module RTC + compteur monotone": "RTC module + monotonic counter",
    "Dernière synchro conservée (lancement précédent)": "Last sync kept (previous run)",
    "GPS USB ({port}) + compteur monotone": "USB GPS ({port}) + monotonic counter",
    "NTP ({count} sources) + compteur monotone": "NTP ({count} sources) + monotonic counter",
    "NTP ({count} source) + compteur monotone": "NTP ({count} source) + monotonic counter",
    " · dernière synchro il y a {age}": " · last sync {age} ago",
    "{count} j": "{count} d",
    "Année bissextile": "Leap year",
    "Année non bissextile": "Not a leap year",
    "Jour {day} / {total} · {leap}": "Day {day} / {total} · {leap}",
    "Jour {day} / {total} • {progress} %": "Day {day} / {total} • {progress} %",
    "SOLEIL": "SUN",
    "LUNE": "MOON",
    "Saison actuelle (hémisphère {hemisphere})": "Current season ({hemisphere}ern hemisphere)",
    "Saison à l'instant figé (hémisphère {hemisphere})": (
        "Season at the frozen instant ({hemisphere}ern hemisphere)"
    ),
    "{event} (début : {season})": "{event} (start of {season})",
    "Prochain événement": "Next event",
    "Instant": "Instant",
    "Dans": "In",
    "{count} jours": "{count} days",
    " à l'instant figé": " at the frozen instant",
    "Phase · fraction éclairée": "Phase · illuminated fraction",
    "Âge": "Age",
    "Lieu : {latitude} ; {longitude} · instants affichés en {offset}": (
        "Place: {latitude}; {longitude} · instants shown in {offset}"
    ),
    "Lieu : non renseigné (hémisphère Nord par défaut) · instants en {offset}": (
        "Place: not set (northern hemisphere by default) · instants in {offset}"
    ),
    "Coordonnées non renseignées : hémisphère Nord par défaut (Réglages).": (
        "Coordinates not set: northern hemisphere by default (Settings)."
    ),
    "Coordonnées non renseignées : hémisphère Nord par défaut.": (
        "Coordinates not set: northern hemisphere by default."
    ),
    "Réglages ignorés ({problem}).": "Settings ignored ({problem}).",
    "Table des secondes intercalaires expirée : mise à jour du logiciel requise.": (
        "Leap second table expired: a software update is required."
    ),
    "Détail des sources de temps": "Time source details",
    "Synchronisation NTP en cours (puis GPS USB si besoin)…  ({elapsed} s / {limit} s max.)": (
        "NTP synchronisation in progress (then USB GPS if needed)…  ({elapsed} s / {limit} s max.)"
    ),
    "Synchronisation impossible pour l'instant ; nouvelle tentative automatique. "
    "Voir le détail des sources ci-dessous.": (
        "Synchronisation not possible for now; it will be retried automatically. "
        "See the time source details below."
    ),
    "AFFICHAGE FIGÉ À LA DERNIÈRE SYNCHRONISATION — aucune source de temps depuis le "
    "redémarrage du PC : temps écoulé inconnu, l'heure réelle est postérieure. Toutes les "
    "valeurs ci-dessous sont celles de cet instant ; les instants des prochains événements "
    "restent exacts. Reconnecter Internet ou brancher le récepteur GPS USB.": (
        "DISPLAY FROZEN AT THE LAST SYNCHRONISATION — no time source since the PC "
        "restarted: elapsed time unknown, the real time is later. Every value below is that "
        "of this instant; the instants of the next events remain exact. Reconnect the "
        "Internet or plug in the USB GPS receiver."
    ),
    "Affichage figé à la dernière synchronisation : aucune source de temps depuis le "
    "redémarrage du PC, temps écoulé inconnu. L'heure réelle est postérieure. "
    "Reconnecter Internet ou brancher le récepteur GPS USB.": (
        "Display frozen at the last synchronisation: no time source since the PC restarted, "
        "elapsed time unknown. The real time is later. "
        "Reconnect the Internet or plug in the USB GPS receiver."
    ),
    # Gnomon shadow -----------------------------------------------------------------------------
    "OMBRE DU GNOMON (POTEAU VERTICAL, VU DE DESSUS)": (
        "GNOMON SHADOW (VERTICAL STICK, SEEN FROM ABOVE)"
    ),
    "Direction de l'ombre": "Shadow direction",
    "Longueur de l'ombre": "Shadow length",
    "Soleil": "Sun",
    "{ratio} × hauteur": "{ratio} × height",
    " (hors échelle)": " (off scale)",
    "{length} pour un poteau de 1 m": "{length} for a 1 m stick",
    "azimut {azimuth}° · hauteur {altitude}°": "azimuth {azimuth}° · altitude {altitude}°",
    "Soleil sous l'horizon : pas d'ombre.": "Sun below the horizon: no shadow.",
    "Renseigner les coordonnées (Réglages) pour calculer l'ombre.": (
        "Enter the coordinates (Settings) to compute the shadow."
    ),
    "Angles comptés depuis le nord vrai, dans le sens des aiguilles d'une montre. Une "
    "boussole indique le nord magnétique : corriger de la déclinaison locale.": (
        "Angles are counted clockwise from true north. A compass shows magnetic north: "
        "correct for the local declination."
    ),
    # Solar estimate ----------------------------------------------------------------------------
    "Estimer l'heure au soleil (sans réseau)": "Estimate the time from the Sun (no network)",
    "Estimer l'heure au soleil": "Estimate the time from the Sun",
    "Poteau bien vertical (fil à plomb), sol horizontal, ombre nette. Le résultat est une "
    "estimation : il n'est ni enregistré, ni utilisé pour régler l'horloge.": (
        "Stick truly vertical (plumb line), level ground, sharp shadow. The result is an "
        "estimate: it is neither stored nor used to set the clock."
    ),
    "Date (locale)": "Date (local)",
    "JJ/MM/AAAA": "DD/MM/YYYY",
    "Précision de mesure": "Measurement precision",
    "± sur chaque longueur": "± on each length",
    "Hauteur du poteau": "Stick height",
    "ex. 100 cm ou 1,5 m": "e.g. 100 cm or 1.5 m",
    "du pied du poteau au bout": "from the foot of the stick to the tip",
    "L'ombre tombe vers": "The shadow falls towards",
    "l'ouest (matin)": "the west (morning)",
    "l'est (après-midi)": "the east (afternoon)",
    "Estimer": "Estimate",
    "ESTIMATION SOLAIRE — NON VÉRIFIÉE": "SOLAR ESTIMATE — UNVERIFIED",
    "Fermer": "Close",
    "Précision": "Precision",
    "Hauteur du Soleil {altitude}° · midi solaire {noon}": (
        "Sun altitude {altitude}° · solar noon {noon}"
    ),
    " · près de midi l'ombre change peu : mesurer plus loin de midi.": (
        " · near noon the shadow hardly changes: measure further from noon."
    ),
    "Marge due à la mesure seule (poteau vertical et sol horizontal supposés).": (
        "Margin from the measurement alone (vertical stick and level ground assumed)."
    ),
    "Renseigner d'abord les coordonnées du lieu (Réglages).": (
        "Enter the coordinates of the place first (Settings)."
    ),
    "Aucune ombre de cette longueur le matin à cette date : vérifier le côté, "
    "la date et les mesures.": (
        "No shadow of this length in the morning on this date: check the side, "
        "the date and the measurements."
    ),
    "Aucune ombre de cette longueur l'après-midi à cette date : vérifier le côté, "
    "la date et les mesures.": (
        "No shadow of this length in the afternoon on this date: check the side, "
        "the date and the measurements."
    ),
    "Date : format non reconnu (JJ/MM/AAAA).": "Date: format not recognised (DD/MM/YYYY).",
    "Date : année hors bornes ({first} à {last}).": "Date: year out of range ({first} to {last}).",
    "Date : mois invalide.": "Date: invalid month.",
    "Date : jour invalide.": "Date: invalid day.",
    "{label} : format non reconnu (ex. 76 cm ou 0,76 m).": (
        "{label}: format not recognised (e.g. 76 cm or 0.76 m)."
    ),
    "{label} : doit être supérieure à 0.": "{label}: must be greater than 0.",
    # Settings ----------------------------------------------------------------------------------
    "Lieu d'observation et décalage d'affichage. L'heure et la date ne sont pas réglables.": (
        "Place of observation and display offset. The time and the date cannot be set."
    ),
    "COORDONNÉES (WGS 84)": "COORDINATES (WGS 84)",
    "Latitude": "Latitude",
    "Longitude": "Longitude",
    "−90 à 90 · degrés décimaux ou DMS (16°50′00″ S)": (
        "−90 to 90 · decimal degrees or DMS (16°50′00″ S)"
    ),
    "−180 à 180 · E ou O/W": "−180 to 180 · E or W",
    "DÉCALAGE D'AFFICHAGE": "DISPLAY OFFSET",
    "Décalage fixe par rapport à UTC": "Fixed offset from UTC",
    "−12:00 à +14:00 par pas de 15 min · sans heure d'été · la référence reste UTC": (
        "−12:00 to +14:00 in 15 min steps · no daylight saving time · the reference stays UTC"
    ),
    "Hémisphère déduit : Sud — libellés des saisons inversés": (
        "Hemisphere: South — season names reversed"
    ),
    "Hémisphère déduit : Nord": "Hemisphere: North",
    "Saisir la latitude et la longitude, ou laisser les deux vides.": (
        "Enter both the latitude and the longitude, or leave both empty."
    ),
    "Annuler": "Cancel",
    "Enregistrer": "Save",
    "Enregistrement impossible : {error}": "Cannot save: {error}",
    "{label} : valeur requise.": "{label}: value required.",
    "{label} : hors bornes (−{bound} à {bound}).": "{label}: out of range (−{bound} to {bound}).",
    "{label} : format non reconnu (ex. -16.83333 ou 16°50′00″ S).": (
        "{label}: format not recognised (e.g. -16.83333 or 16°50′00″ S)."
    ),
    "{label} : minutes et secondes doivent être inférieures à 60.": (
        "{label}: minutes and seconds must be less than 60."
    ),
    "{label} : lettre {letter} invalide (attendu : {expected}).": (
        "{label}: invalid letter {letter} (expected: {expected})."
    ),
    "Interface graphique indisponible : {error}": "Graphical interface unavailable: {error}",
    "CELESTIA : {message}. Utiliser « python -m celestia --console ».": (
        'CELESTIA: {message}. Use "python -m celestia --console".'
    ),
    # Console -----------------------------------------------------------------------------------
    "CELESTIA — prototype console": "CELESTIA — console prototype",
    "afficher une seule fois puis quitter": "display once, then exit",
    "SERVEUR": "SERVER",
    "tester chaque adresse des serveurs NTP indiqués (par défaut : la liste fixe), puis quitter": (
        "test every address of the given NTP servers (default: the fixed list), then exit"
    ),
    "écouter les récepteurs GPS USB et mesurer leur latence contre NTP, puis quitter": (
        "listen to the USB GPS receivers and measure their latency against NTP, then exit"
    ),
    "interroger le module RTC USB et afficher son état, puis quitter": (
        "query the USB RTC module and print its state, then exit"
    ),
    "latitude WGS 84 en degrés décimaux": "WGS 84 latitude in decimal degrees",
    "longitude WGS 84 en degrés décimaux": "WGS 84 longitude in decimal degrees",
    "décalage fixe en minutes (ex. 180 = UTC+03:00)": (
        "fixed offset in minutes (e.g. 180 = UTC+03:00)"
    ),
    "langue de l'interface (fr ou en)": "interface language (fr or en)",
    "Saison actuelle": "Current season",
    "Lune": "Moon",
    "Âge de la Lune": "Age of the Moon",
    "Prochaine Pleine": "Next Full Moon",
    "Prochaine Nouvelle": "Next New Moon",
    "Source : aucune — connexion Internet ou récepteur GPS USB requis "
    "pour la première synchronisation": (
        "Source: none — Internet connection or USB GPS receiver required "
        "for the first synchronisation"
    ),
    "Source : dernière synchro conservée, figée • Instant figé {uncertainty} • "
    "temps écoulé inconnu": (
        "Source: last sync kept, frozen • Frozen instant {uncertainty} • elapsed time unknown"
    ),
    "Source : {origin} + compteur monotone • Incertitude : {uncertainty} ({drift})": (
        "Source: {origin} + monotonic counter • Uncertainty: {uncertainty} ({drift})"
    ),
    "module RTC": "RTC module",
    "dernière synchro conservée (lancement précédent)": "last sync kept (previous run)",
    "GPS USB ({port})": "USB GPS ({port})",
    "NTP ({count} serveurs)": "NTP ({count} servers)",
    "NTP ({count} serveur)": "NTP ({count} server)",
    "Réglages refusés : {error}": "Settings refused: {error}",
    "Synchronisation NTP en cours, puis GPS USB si NTP échoue (au plus {wait} s)…": (
        "NTP synchronisation in progress, then USB GPS if NTP fails (at most {wait} s)…"
    ),
    "  ! Synchronisation non terminée après {wait} s (aucune réponse exploitable des serveurs).": (
        "  ! Synchronisation not finished after {wait} s (no usable answer from the servers)."
    ),
    "  ! Dernière synchronisation échouée (détail ci-dessous).": (
        "  ! Last synchronisation failed (details below)."
    ),
    "  Serveurs NTP :": "  NTP servers:",
    "    ✓ {server} — borne ±{bound} (latence de sortie supposée ≤ {latency})": (
        "    ✓ {server} — bound ±{bound} (output latency assumed ≤ {latency})"
    ),
    "aller-retour {delay}, borne ±{bound}": "round trip {delay}, bound ±{bound}",
    " (trajet ±{path} + serveur ±{server})": " (path ±{path} + server ±{server})",
    ", strate {stratum}": ", stratum {stratum}",
    ", écart {deviation}": ", deviation {deviation}",
    " — {replies}/{attempts} réponses": " — {replies}/{attempts} answers",
    " [délai racine {delay}, dispersion racine {dispersion}]": (
        " [root delay {delay}, root dispersion {dispersion}]"
    ),
    "Test NTP : chaque adresse interrogée {attempts} fois (attente {wait} s par requête)…": (
        "NTP test: each address queried {attempts} times (waiting {wait} s per request)…"
    ),
    "Test GPS : synchronisation NTP de référence…": "GPS test: reference NTP synchronisation…",
    "  NTP indisponible ({error}) : latence non mesurable.": (
        "  NTP unavailable ({error}): the latency cannot be measured."
    ),
    "  Aucun port série détecté.": "  No serial port found.",
    "    ✗ {device} — aucune position valide reçue": "    ✗ {device} — no valid fix received",
    "    ✓ {device} — {count} positions, dernière {time} UTC": (
        "    ✓ {device} — {count} fixes, last {time} UTC"
    ),
    "      Latence non mesurée : synchronisation NTP indisponible.": (
        "      Latency not measured: NTP synchronisation unavailable."
    ),
    "      Latence mesurée (début de trame - seconde UTC) : min {low}, "
    "médiane {median}, max {high} (± {bound} NTP) ; hypothèse actuelle ≤ {assumed}": (
        "      Measured latency (start of burst - UTC second): min {low}, "
        "median {median}, max {high} (± {bound} NTP); current assumption ≤ {assumed}"
    ),
    "raison inconnue": "unknown reason",
    "pas de réponse (délai dépassé)": "no answer (timed out)",
    "nom introuvable (DNS)": "name not found (DNS)",
    "réseau injoignable": "network unreachable",
    "écarté : en désaccord avec les autres serveurs": "rejected: disagrees with the other servers",
    "non compté : même réseau qu'un autre serveur retenu": (
        "not counted: same network as another accepted server"
    ),
    "refus du serveur (kiss-o'-death)": "refused by the server (kiss-o'-death)",
    "serveur non synchronisé": "server not synchronised",
    "réponse ne correspondant pas à la requête": "answer does not match the request",
    "aucun récepteur GPS USB détecté": "no USB GPS receiver found",
    "port série inaccessible (utilisé par un autre logiciel ?)": (
        "serial port unavailable (used by another program?)"
    ),
    "aucune trame NMEA (pas un récepteur GPS)": "no NMEA sentence (not a GPS receiver)",
    "pas de position valide (antenne sans vue dégagée du ciel ?)": (
        "no valid fix (antenna without a clear view of the sky?)"
    ),
    "date GPS invalide (récepteur ancien : semaine GPS)": (
        "invalid GPS date (old receiver: GPS week rollover)"
    ),
    "trames GPS incohérentes entre elles": "GPS sentences inconsistent with each other",
    # RTC module --------------------------------------------------------------------------------
    "  Module RTC :": "  RTC module:",
    "    ✗ aucun module détecté (facultatif)": "    ✗ no module found (optional)",
    "cavalier présent": "jumper fitted",
    "cavalier absent": "no jumper",
    "EEPROM présente": "EEPROM present",
    "sans EEPROM": "no EEPROM",
    "      oscillateur arrêté (OSF) : heure du module en retard d'une durée inconnue": (
        "      oscillator stopped (OSF): the time of the module is late by an unknown amount"
    ),
    "      pas encore calibré : une synchronisation NTP ou GPS est nécessaire": (
        "      not calibrated yet: an NTP or GPS synchronisation is needed"
    ),
    "      dérive non encore mesurée (au moins 6 h entre deux synchronisations)": (
        "      drift not measured yet (at least 6 h between two synchronisations)"
    ),
    "      dérive mesurée {drift} ppm ± {bound} ppm": (
        "      measured drift {drift} ppm ± {bound} ppm"
    ),
    "      registre de vieillissement : {aging}": "      aging register: {aging}",
    "Test du module RTC : écoute des ports série…": "RTC module test: listening to serial ports…",
    "Module RTC : le DS3231 ne répond pas ou son signal 1 Hz n'arrive pas "
    "(câblage SDA, SCL, SQW à vérifier).": (
        "RTC module: the DS3231 does not answer or its 1 Hz signal does not arrive "
        "(check the SDA, SCL and SQW wiring)."
    ),
    "Cavalier du module RTC en place : écriture autorisée. Le retirer après la mise à l'heure.": (
        "RTC module jumper fitted: writing is allowed. Remove it once the time is set."
    ),
    "Module RTC remis à l'heure sur NTP (cavalier présent).": (
        "RTC module set to NTP time (jumper fitted)."
    ),
    "Module RTC : écart incompatible avec la calibration ; calibration reprise sur la "
    "dernière synchronisation.": (
        "RTC module: deviation inconsistent with the calibration; calibration restarted from "
        "the last synchronisation."
    ),
    "Module RTC : registre de vieillissement corrigé (dérive mesurée).": (
        "RTC module: aging register corrected (measured drift)."
    ),
    "Module RTC : oscillateur arrêté (pile de sauvegarde à remplacer). Son heure retarde "
    "d'une durée inconnue jusqu'à une remise à l'heure : placer le cavalier et connecter "
    "Internet.": (
        "RTC module: oscillator stopped (replace the backup battery). Its time is late by an "
        "unknown amount until it is set again: fit the jumper and connect to the Internet."
    ),
    "Heure du module RTC non vérifiée : son horloge s'est arrêtée pendant une durée inconnue "
    "(pile de sauvegarde). L'heure affichée retarde d'une durée inconnue. Remise à l'heure : "
    "placer le cavalier et connecter Internet.": (
        "Time of the RTC module not verified: its clock stopped for an unknown time (backup "
        "battery). The time shown is late by an unknown amount. To set it again: fit the "
        "jumper and connect to the Internet."
    ),
    "Source : module RTC, arrêté pendant une durée inconnue • Incertitude : inconnue": (
        "Source: RTC module, stopped for an unknown time • Uncertainty: unknown"
    ),
    "Incertitude inconnue · l'heure retarde d'une durée inconnue": (
        "Uncertainty unknown · the time is late by an unknown amount"
    ),
    "Module RTC, arrêté pendant une durée inconnue (pile)": (
        "RTC module, stopped for an unknown time (battery)"
    ),
    "Module RTC : écriture refusée par le module (cavalier absent ?).": (
        "RTC module: write refused by the module (jumper missing?)."
    ),
    "Module RTC : version de protocole incompatible ; mettre à jour le firmware ou CELESTIA.": (
        "RTC module: incompatible protocol version; update the firmware or CELESTIA."
    ),
    "Position du récepteur GPS": "Position from the GPS receiver",
    "Facultatif : avec un récepteur GPS USB branché. "
    "Rien n'est envoyé ; rien n'est enregistré avant « Enregistrer ».": (
        "Optional: with a USB GPS receiver plugged in. "
        "Nothing is sent; nothing is stored until you press “Save”."
    ),
    "Lecture du récepteur GPS… (jusqu'à {seconds} s par port)": (
        "Reading the GPS receiver… (up to {seconds} s per port)"
    ),
    "Position lue sur {port}. Vérifiez-la, puis « Enregistrer ».": (
        "Position read on {port}. Check it, then press “Save”."
    ),
    "Aucun récepteur GPS USB détecté.": "No USB GPS receiver found.",
    "Aucune donnée GPS reçue sur les ports série.": "No GPS data received on the serial ports.",
    "Le récepteur n'a pas encore de position valide "
    "(ciel dégagé nécessaire ; patienter quelques minutes).": (
        "The receiver has no valid position yet "
        "(it needs a clear view of the sky; wait a few minutes)."
    ),
}
