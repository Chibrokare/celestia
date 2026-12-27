# Protocole série du module RTC — version 1.0

Référence commune au firmware (`firmware/src/core.c`) et au logiciel (`src/celestia/timesource/rtc_protocol.py`). Tout changement incompatible incrémente la version MAJEURE (`AGENTS.md §4`).

## Transport

- USB-CDC (port série virtuel, sans pilote sous Windows 10/11 et Linux). Le débit configuré est sans effet.
- Texte ASCII, une trame par ligne. Le module termine ses lignes par `CR LF` ; il accepte `LF` ou `CR LF`.
- Longueur maximale d'une ligne : 511 caractères.

## Trame

```
$CL<type>,<champ>,<champ>…*hh
```

`hh` : OU exclusif de tous les caractères situés entre `$` et `*`, en hexadécimal (deux chiffres ; le module émet en majuscules et accepte les deux casses). Une ligne mal formée, de somme fausse ou d'un autre préfixe est ignorée sans réponse.

Exemple : `$CLQ,H*3A` (0x43 ⊕ 0x4C ⊕ 0x51 ⊕ 0x2C ⊕ 0x48 = 0x3A).

## Du module vers l'hôte

| Type | Champs | Émission |
|---|---|---|
| `E` | séquence, `rtc_s`, `front_us`, température, drapeaux | À chaque front descendant du signal 1 Hz du DS3231 (ce front marque les secondes). Sans front depuis 1,5 s : une trame par 1,5 s avec `rtc_s = 0` et le drapeau 8 |
| `H` | majeure, mineure, version du firmware, identifiant unique, drapeaux, génération | Réponse à `Q,H` |
| `P` | jeton, `rx_us`, `tx_us` | Réponse à `Q,P` |
| `A` | commande, jeton, état [, donnée] | Réponse à `Q,T`, `Q,G`, `Q,A`, `Q,R`, `Q,W` |

- `rtc_s` : heure de la RTC, en secondes depuis 2000-01-01T00:00:00 (jours de 86 400 s), de la seconde **qui commence** au front.
- `front_us`, `rx_us`, `tx_us` : compteur du microcontrôleur, en microsecondes depuis sa mise sous tension (64 bits).
- Température : centièmes de degré Celsius (capteur du DS3231, pas de 0,25 °C).
- Identifiant unique : 16 chiffres hexadécimaux (mémoire flash du Pico).
- Génération : compteur de 16 bits conservé dans les registres d'alarme 1 du DS3231 (sauvegardés par la pile, alarmes désactivées), incrémenté à chaque écriture de l'heure. Une calibration faite sous une autre génération est périmée.

### Drapeaux (somme)

| Valeur | Signification |
|---|---|
| 1 | OSF : l'oscillateur s'est arrêté (pile) ; l'heure de la RTC est perdue |
| 2 | Cavalier d'autorisation d'écriture présent |
| 4 | EEPROM AT24C32 détectée |
| 8 | Le DS3231 ne répond pas sur le bus I2C, ou son signal 1 Hz n'arrive pas |

## De l'hôte vers le module (type `Q`)

| Commande | Champs | Réponse | Cavalier |
|---|---|---|---|
| `H` | — | `H` | non |
| `P` | jeton | `P` | non |
| `G` | jeton | `A,G,jeton,OK,<vieillissement>` | non |
| `R` | jeton | `A,R,jeton,OK,<hexadécimal>` | non |
| `T` | jeton, `rtc_s`, `a_us` | `A,T,jeton,OK,<génération>` | **oui** |
| `A` | jeton, vieillissement (−128 à 127) | `A,A,jeton,OK,<vieillissement>` | **oui** |
| `W` | jeton, enregistrement en hexadécimal (1 à 192 octets) | `A,W,jeton,OK` | **oui** |

- Jeton : 1 à 20 caractères, renvoyé tel quel.
- `T` : la seconde `rtc_s` de la RTC commence quand le compteur du module vaut `a_us` (entre 70 µs et 2,5 s dans le futur). Le module attend cet instant, écrit l'heure (l'écriture des secondes relance la seconde, fiche technique), efface OSF, incrémente la génération, puis répond. Le premier front de la nouvelle heure survient une seconde après. Un front capté avant `a_us` appartient à l'heure remplacée : il n'est pas émis ; le délai de 1,5 s sans front se compte à partir de `a_us` (firmware 1.0.1 ; la version 1.0.0 pouvait émettre ce front avec la nouvelle heure, puis une trame portant le drapeau 8).
- `R` / `W` : enregistrement de calibration, opaque pour le firmware, stocké à l'adresse 0 de l'EEPROM (`'C'`, `'L'`, longueur, données).

### États

| État | Signification |
|---|---|
| `OK` | Exécuté |
| `NOJUMPER` | Écriture refusée : cavalier absent (D-017). Aucune commande ne contourne ce refus |
| `BADARG` | Argument absent, mal formé ou hors bornes |
| `I2C` | Le composant n'a pas répondu |
| `NOEEPROM` | Pas d'EEPROM |
| `EMPTY` | EEPROM sans enregistrement |

## Correspondance des compteurs

L'hôte envoie `Q,P` après chaque front. Avec `t1` (compteur de l'hôte avant l'envoi), `t4` (à la réception de la réponse), `rx` et `tx` : le milieu de `[rx, tx]` sur le compteur du module coïncide avec le milieu de `[t1, t4]` sur celui de l'hôte, à `((t4 − t1) − (tx − rx)) / 2` près. Le front est daté sur le compteur de l'hôte par ce point.
