# Firmware du module RTC

RP2040 (Raspberry Pi Pico) + DS3231, en C11 avec le Pico SDK (D-016, D-022). Licence MIT.

| Fichier | Rôle |
|---|---|
| `PROTOCOL.md` | Protocole série, version 1.0 |
| `src/core.c`, `src/core.h` | Cœur portable : protocole, DS3231, EEPROM, contrôle du cavalier |
| `src/hal.h` | Abstraction du matériel |
| `src/main.c` | Raspberry Pi Pico : I2C, interruption du signal 1 Hz, USB-CDC |
| `test/` | Matériel simulé et tests du cœur sur l'hôte |
| `emulation/` | Le firmware compilé sur un Raspberry Pi Pico émulé, avec DS3231 et EEPROM modélisés (`emulation/README.md`) |
| `CMakeLists.txt` | Compilation ; version du Pico SDK figée (2.1.1) |

Montage, câblage et mise en service : [`docs/MODULE-RTC.md`](../docs/MODULE-RTC.md).

## Compilation

Prérequis : CMake, `arm-none-eabi-gcc` avec newlib (Debian/Ubuntu : `sudo apt install cmake gcc-arm-none-eabi libnewlib-arm-none-eabi libstdc++-arm-none-eabi-newlib`). Le Pico SDK est téléchargé à l'étiquette figée, sauf si `PICO_SDK_PATH` désigne une copie locale de cette étiquette.

```sh
cmake -S firmware -B build-fw -DCMAKE_BUILD_TYPE=Release
cmake --build build-fw
```

Résultat : `build-fw/celestia-fw.uf2`. Les sources du projet sont compilées avec `-Wall -Wextra -Werror`.

Autre carte RP2040 : ajouter `-DPICO_BOARD=<carte>` ; les broches sont définies en tête de `src/main.c`.

## Tests sur l'hôte

```sh
gcc -std=c11 -Wall -Wextra -Werror -Ifirmware/src -Ifirmware/test \
    -o test_core firmware/src/core.c firmware/test/hal_sim.c firmware/test/test_core.c
./test_core
```

`pytest tests/test_firmware.py` compile ce même cœur et fait dialoguer avec lui le pilote Python (`timesource.rtc`).

## Tests du firmware compilé, sur un Pico émulé

```sh
npm ci --prefix firmware/emulation
pytest tests/test_firmware_emulated.py
```

Le fichier `build-fw/celestia-fw.uf2` est exécuté tel quel sur un RP2040 émulé ; détail, portée et limites : [`emulation/README.md`](emulation/README.md).

## État des essais

- Cœur : testé sur l'hôte contre un DS3231 et une EEPROM simulés d'après les fiches techniques.
- Firmware complet : compilé sans avertissement ; exécuté sur un Raspberry Pi Pico émulé avec le pilote Python (`emulation/README.md`) ; **non encore essayé sur un module réel**. Les essais sur banc (CONVENTIONS.md §6) sont à consigner dans `JOURNAL.md` avec le matériel, la durée et la température.
- Version 1.0.1 : défaut de la 1.0.0 trouvé par l'émulation et corrigé (trames émises après une mise à l'heure, `PROTOCOL.md`).
