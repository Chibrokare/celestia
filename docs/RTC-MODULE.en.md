# RTC module — build and first use

The module keeps the time while the PC is off or has no network. Without it CELESTIA still works, but cannot give the time after a reboot with no network (it then shows the last synchronisation, frozen).

> **Status**: software and firmware are tested against a simulated module, and the compiled firmware runs on an emulated Raspberry Pi Pico (`firmware/emulation/README.md`, in French). They have not yet been tried on real hardware; no accuracy figure is claimed for the module before it is measured. Feedback is welcome.

## 1. Parts

| Part | Notes |
|---|---|
| Raspberry Pi Pico (RP2040) | "H" model (pre-soldered headers) for a solderless build |
| DS3231 module with AT24C32 EEPROM | Common "ZS-042" board: pins `32K SQW SCL SDA VCC GND`. The EEPROM is optional |
| Backup cell | The one the board maker specifies (see the warning below) |
| 5 female-female jumper wires | |
| 1 jumper cap (or a wire) | Write enable |
| Micro-USB **data** cable | A charge-only cable will not work |

**Cell**: some boards carry a charging circuit meant for a rechargeable cell (LIR2032). Do not fit a non-rechargeable cell (CR2032) without checking the board's documentation or disabling that circuit.

**Chip**: the DS3231SN (temperature-compensated crystal, ±2 ppm from 0 to 40 °C) is the intended part. Some boards carry a DS3231M (±5 ppm) or parts of uncertain origin; CELESTIA measures and shows the actual drift of your module.

## 2. Wiring

Power the DS3231 board from the Pico's **3.3 V** (never 5 V: the RP2040 pins do not tolerate it).

| DS3231 board | Raspberry Pi Pico | Physical pin |
|---|---|---|
| `VCC` | `3V3(OUT)` | 36 |
| `GND` | `GND` | 38 |
| `SDA` | `GP4` (I2C0 SDA) | 6 |
| `SCL` | `GP5` (I2C0 SCL) | 7 |
| `SQW` | `GP6` | 9 |
| `32K` | not connected | — |

Write-enable jumper: between `GP7` (pin 10) and `GND` (pin 8). **Jumper fitted = writing allowed.**

## 3. Firmware

1. Download `celestia-fw.uf2` (releases page), or build it (`firmware/README.md`, in French).
2. Hold the Pico's `BOOTSEL` button while plugging it in: an `RPI-RP2` drive appears.
3. Copy `celestia-fw.uf2` to that drive. The Pico restarts and shows up as a serial port (no driver needed).

Linux: your user must be allowed to open the serial port (`/dev/ttyACM0`). Debian/Ubuntu: `sudo usermod -aG dialout $USER`, then log in again.

## 4. First use

A new DS3231 reports that its oscillator was stopped (OSF flag): its time cannot be trusted until it has been written once. If the battery runs out later, CELESTIA still shows the time of the module when it has no other source, but flagged "UNVERIFIED", late by an unknown amount, until it is set again (jumper + Internet).

1. **Fit the jumper**, plug the module in.
2. Start CELESTIA **with Internet access**. At the first NTP synchronisation CELESTIA sets the RTC (UTC), clears the flag and stores the calibration on the PC and in the EEPROM. The message "RTC module set to NTP time" appears.
3. **Remove the jumper.** No write is possible from then on: the firmware refuses, whatever the software asks.

Check: "Time source details", at the bottom of the window, shows the port, firmware version, temperature, jumper state and measured drift. From a source install: `python -m celestia --rtc-test`.

## 5. Everyday use

- Offline, including after a PC reboot, CELESTIA shows the module's time, with the status **RTC UNCALIBRATED**, then **RTC CALIBRATED**.
- Every synchronisation (NTP, or a USB GPS receiver when NTP is unreachable) corrects the module in software, without writing to it.
- The drift is measured once two synchronisations are far enough apart (at least 6 h) and precise enough. With a ±130 ms link they must be a little over 10 hours apart.
- Fit the jumper again now and then, with Internet: CELESTIA then corrects the DS3231 aging register if the measured drift calls for it, and updates the EEPROM (useful to move the module to another PC).

## 6. Displayed uncertainty

| Situation | Drift bound used |
|---|---|
| Drift not measured, 0 to 40 °C | 7 ppm (data sheet: ±2 ppm stability + ±5 ppm aging over 10 years), i.e. 0.6 s per day |
| Drift not measured, outside 0 to 40 °C | 8.5 ppm |
| Drift measured, temperature within 5 °C of the measurement | bound of the measurement + 0.5 ppm of **assumed** stability |

These bounds are assumptions from the data sheet, not measurements of your module. If a synchronisation contradicts them, CELESTIA says so and restarts from the synchronisation.

## 7. Limits

- The jumper protects against writes by software, not against someone holding the module.
- The calibration file on the PC (`celestia-rtc.json`) is signed to detect modification; the key is public (free software).
- The DS3231 knows nothing of leap seconds: CELESTIA handles them through the calibration offset.
