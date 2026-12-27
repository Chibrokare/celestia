# Module RTC — montage et mise en service

Le module garde l'heure quand le PC est éteint ou sans réseau. Sans lui, CELESTIA fonctionne, mais ne peut pas donner l'heure après un redémarrage hors ligne (il affiche alors la dernière synchronisation, figée).

> **État** : le logiciel et le firmware sont testés contre un module simulé, et le firmware compilé est exécuté sur un Raspberry Pi Pico émulé (`firmware/emulation/README.md`). Ils n'ont pas encore été essayés sur un module réel ; aucun chiffre d'exactitude du module n'est annoncé avant mesure. Retours bienvenus.

## 1. Pièces

| Pièce | Remarques |
|---|---|
| Raspberry Pi Pico (RP2040) | Modèle « H » (broches soudées) pour un montage sans soudure |
| Module DS3231 avec EEPROM AT24C32 | Type courant « ZS-042 » : broches `32K SQW SCL SDA VCC GND`. L'EEPROM est facultative |
| Pile de sauvegarde | Celle prévue par le fabricant du module (voir l'avertissement ci-dessous) |
| 5 fils Dupont femelle-femelle | |
| 1 cavalier (ou un fil) | Autorisation d'écriture |
| Câble micro-USB **de données** | Un câble de charge seule ne convient pas |

**Pile** : certains modules comportent un circuit de charge prévu pour une pile rechargeable (LIR2032). N'y placez pas une pile non rechargeable (CR2032) sans avoir vérifié la notice du module ou désactivé ce circuit.

**Puce** : le DS3231SN (quartz compensé en température, ±2 ppm de 0 à 40 °C) est la puce visée. Des modules portent un DS3231M (±5 ppm) ou des puces de provenance incertaine ; CELESTIA mesure la dérive réelle de votre module et l'affiche.

## 2. Câblage

Le module DS3231 est alimenté en **3,3 V** par le Pico (jamais en 5 V : les broches du RP2040 ne le supportent pas).

| Module DS3231 | Raspberry Pi Pico | Broche physique |
|---|---|---|
| `VCC` | `3V3(OUT)` | 36 |
| `GND` | `GND` | 38 |
| `SDA` | `GP4` (I2C0 SDA) | 6 |
| `SCL` | `GP5` (I2C0 SCL) | 7 |
| `SQW` | `GP6` | 9 |
| `32K` | non connecté | — |

Cavalier d'autorisation d'écriture : entre `GP7` (broche 10) et `GND` (broche 8). **Cavalier en place = écriture autorisée.**

## 3. Firmware

1. Télécharger `celestia-fw.uf2` (page des versions), ou le compiler (`firmware/README.md`).
2. Maintenir le bouton `BOOTSEL` du Pico enfoncé en le branchant au PC : un lecteur `RPI-RP2` apparaît.
3. Copier `celestia-fw.uf2` sur ce lecteur. Le Pico redémarre ; il apparaît comme un port série (aucun pilote à installer).

Linux : l'utilisateur doit pouvoir ouvrir le port série (`/dev/ttyACM0`). Debian/Ubuntu : `sudo usermod -aG dialout $USER`, puis rouvrir la session.

## 4. Première mise en service

Un DS3231 neuf signale que son oscillateur a été arrêté (drapeau OSF) : son heure n'est pas fiable tant qu'elle n'a pas été écrite une fois. Si la pile se vide plus tard, CELESTIA affiche encore l'heure du module quand elle n'a aucune autre source, mais marquée « NON VÉRIFIÉ », en retard d'une durée inconnue, jusqu'à la remise à l'heure (cavalier + Internet).

1. **Placer le cavalier**, brancher le module.
2. Lancer CELESTIA **avec accès Internet**. À la première synchronisation NTP, CELESTIA met la RTC à l'heure (UTC), efface le drapeau et enregistre la calibration sur le PC et dans l'EEPROM. Le message « Module RTC remis à l'heure sur NTP » s'affiche.
3. **Retirer le cavalier.** Plus aucune écriture n'est alors possible : le firmware refuse, quoi que demande le logiciel.

Contrôle : « Détail des sources de temps », en bas de la fenêtre, indique le port, la version du firmware, la température, l'état du cavalier et la dérive mesurée. En ligne de commande (installation depuis les sources) : `python -m celestia --rtc-test`.

## 5. Usage courant

- Hors ligne, y compris après un redémarrage du PC, CELESTIA affiche l'heure du module, avec l'état **RTC NON CALIBRÉE** puis **RTC CALIBRÉE**.
- Chaque synchronisation (NTP, ou récepteur GPS USB si NTP est injoignable) recale le module par logiciel, sans rien écrire dedans.
- La dérive est mesurée dès que deux synchronisations sont assez éloignées (au moins 6 h) et assez précises. Avec une liaison à ±130 ms, il faut un peu plus de 10 heures entre les deux.
- Remettre le cavalier de temps en temps, avec Internet : CELESTIA corrige alors le registre de vieillissement du DS3231 si la dérive mesurée le justifie, et met à jour l'EEPROM (utile pour brancher le module sur un autre PC).

## 6. Incertitude affichée

| Situation | Borne de dérive utilisée |
|---|---|
| Dérive non mesurée, 0 à 40 °C | 7 ppm (fiche technique : stabilité ±2 ppm + vieillissement ±5 ppm sur 10 ans), soit 0,6 s par jour |
| Dérive non mesurée, hors de 0 à 40 °C | 8,5 ppm |
| Dérive mesurée, température à moins de 5 °C de celle de la mesure | borne de la mesure + 0,5 ppm de stabilité **supposée** |

Ces bornes sont des hypothèses tirées de la fiche technique, pas des mesures de votre module. Si une synchronisation les contredit, CELESTIA le signale et repart de la synchronisation.

## 7. Messages

| Message | Cause | Remède |
|---|---|---|
| Oscillateur arrêté (pile de sauvegarde à remplacer) | La RTC a perdu son alimentation | Remplacer la pile, placer le cavalier, connecter Internet |
| Le DS3231 ne répond pas ou son signal 1 Hz n'arrive pas | Câblage | Vérifier `SDA`, `SCL`, `SQW`, `VCC`, `GND` |
| Écriture refusée par le module | Cavalier absent ou mal placé | Vérifier le cavalier (`GP7`–`GND`) |
| Version de protocole incompatible | Firmware et logiciel de versions majeures différentes | Mettre l'un des deux à jour |
| Écart incompatible avec la calibration | La RTC a été perturbée, ou une borne supposée était trop étroite | Aucun : la calibration a repris |

## 8. Limites

- Le cavalier protège contre une écriture par logiciel, pas contre une personne ayant le module en main.
- La calibration du PC (`celestia-rtc.json`) est signée pour détecter une modification ; la clé est publique (logiciel libre).
- Le DS3231 ne connaît pas la seconde intercalaire : CELESTIA la traite par le décalage de calibration.
