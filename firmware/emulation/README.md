# Module RTC émulé

Le fichier du firmware lui-même (`celestia-fw.uf2`) exécuté sur un Raspberry Pi Pico émulé, relié à un DS3231 et à une EEPROM AT24C32 modélisés. Sert aux tests ; rien d'ici n'entre dans les fichiers publiés (D-076).

| Fichier | Rôle |
|---|---|
| `module.mjs` | RP2040 émulé (`rp2040js`), modèles du DS3231 et de l'AT24C32 sur le bus I2C, signal 1 Hz sur GP6, cavalier sur GP7, liaison USB-CDC |
| `rom.S` | ROM de démarrage de remplacement, écrite pour CELESTIA (licence MIT) |
| `package.json`, `package-lock.json` | Version figée de l'émulateur (`rp2040js` 1.4.4, licence MIT) |

Pilotage et tests : `tests/emulated_module.py`, `tests/test_firmware_emulated.py`.

## Exécution

Prérequis : Node.js 18 ou plus, `arm-none-eabi-gcc`, le firmware compilé (`firmware/README.md`).

```sh
npm ci --prefix firmware/emulation
pytest tests/test_firmware_emulated.py
```

Le fichier du firmware est cherché dans `build-fw/celestia-fw.uf2` ; la variable `CELESTIA_FIRMWARE_UF2` désigne un autre fichier (par exemple celui d'une version publiée). Sans les prérequis, ces tests sont ignorés ; avec `CELESTIA_EMULATION_REQUIRED=1` (intégration continue), leur absence est une erreur. L'émulation tourne à environ la moitié de la vitesse du matériel : 12 tests en 3 min 16 s (relevé du 2026-12-27, 2 cœurs).

Tout se déroule sur l'horloge simulée de l'émulateur : aucune horloge de la machine n'est lue, deux exécutions donnent le même résultat.

## Ce que l'émulation vérifie

Le programme exécuté est celui qui sera écrit dans le Pico : cœur, `main.c`, Pico SDK, pilotes USB et I2C.

- Démarrage, énumération USB-CDC, configuration des broches (I2C sur GP4/GP5, entrées tirées au niveau haut sur GP6/GP7), bus I2C à 400 kHz.
- Interruption du signal 1 Hz : une trame par front, portant la seconde qui commence.
- Protection en écriture : sans cavalier, les commandes `T`, `A`, `W` sont refusées, et **les composants modélisés ne reçoivent aucune écriture** (contrôle fait dans les modèles, pas dans les réponses du firmware).
- Mise à l'heure : la seconde commence à l'instant demandé, à la durée de l'écriture I2C près.
- Robustesse : octets parasites, somme de contrôle fausse, ligne de 700 caractères.
- DS3231 absent ; EEPROM absente ou à l'adresse 0x50 ; cycles d'écriture de l'EEPROM.
- Pilote Python de bout en bout (`timesource.rtc`) : détection passive, première mise en service, calibration, puis trois jours sans alimentation ni réseau (le DS3231 modélisé continue sur sa pile) et lecture de l'heure au redémarrage, sur le même PC ou sur un autre (enregistrement relu dans l'EEPROM). L'erreur réelle, connue de la simulation, reste sous la borne affichée, y compris avec un quartz rapide de 2 ppm.
- Variantes de comportement du composant : signal 1 Hz forcé ou non au niveau bas à la remise à zéro de la chaîne de division ; latence USB irrégulière.

## Ce que l'émulation ne vérifie pas

Seul un montage réel le montre (R-25, R-26, R-30) :

- l'exactitude d'un quartz réel, sa dérive en température et dans le temps. **Aucun chiffre d'exactitude du module ne vient de l'émulation** ;
- la latence et l'asymétrie d'un vrai port USB, sous Windows comme sous Linux ; la détection du port par le système ;
- le câblage, les résistances de tirage, la pile, le circuit de charge de certains modules (R-28) ;
- un composant qui s'écarte de sa fiche technique (DS3231M, copies) : les modèles sont écrits d'après les fiches techniques, pas d'après des composants mesurés ;
- l'identifiant unique du Pico (lu à zéro : l'émulateur ne simule pas cette commande de la mémoire flash).

## Écarts connus de l'émulateur

- `rp2040js` 1.4.4 ne lève le drapeau « file d'émission vide » du contrôleur I2C qu'à la sortie d'un octet, pas après un abandon. Sans correction, chaque adresse sans réponse coûte au firmware son délai I2C entier (20 ms) et la transaction suivante échoue. `module.mjs` lève ce drapeau après un abandon, comme le fait le contrôleur réel (documentation DW_apb_i2c).
- La ROM de démarrage du RP2040 n'est pas utilisée : sa bibliothèque de calcul flottant n'est licenciée que pour un RP2040 réel. `rom.S` fournit l'en-tête, la recherche dans les tables, les opérations mémoire et binaires ; ses tables de calcul flottant mènent à un point d'arrêt, que l'émulation signale comme une erreur (le firmware n'utilise aucun calcul flottant).
