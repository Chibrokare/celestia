# CELESTIA — the clock that cannot be set

[Français](README.fr.md)

An **offline** reference clock, **independent of the system clock**, that always shows **the uncertainty of the time it gives**. Time to the millisecond, date, astronomical seasons, phases of the Moon, gnomon shadow. Free software (MIT), free of charge.

![Logo](docs/brand/celestia-logo.svg)

| Item | Value |
|---|---|
| Version | 0.31.0 — initial development (`CHANGELOG.md`, in French) |
| Licence | MIT |
| Systems | Windows 10 / 11 (64-bit), Linux x86-64 |
| Languages | English, French: follows the system language, can be changed in "Settings" |
| Deliverable | One executable file, no installation, < 20 MB; optional USB RTC module |

## What makes it different

- **It never reads the PC clock.** Time comes from NTP servers, a USB GPS receiver or the RTC module; in between, from a counter the user cannot set. There is no way to set the time by hand.
- **It says what it knows.** Every displayed time carries its status and error bound ("±171 ms"). Digits finer than that bound are shown in grey: the millisecond is a resolution, not a promise.
- **No source, no invented time.** After a reboot with no network and no module, the screen shows the last synchronisation, frozen and labelled as such.
- **A build-it-yourself RTC module** (Raspberry Pi Pico + DS3231): the time survives the PC being off; its drift is measured against NTP and displayed; a hardware jumper forbids any write in everyday use.
- **Verified astronomy**: full VSOP87D and ELP2000-82B; equinoxes, solstices and Moon phases within one second of JPL Horizons over 1976-2026 (measured deviations, `CONTEXT.md §6`).
- **Time from the Sun**: direction and length of a stick's shadow, and an estimate of the time from a measured shadow when everything else is missing.

## Download

Releases page of the repository: <https://github.com/Chibrokare/celestia/releases>

| File | Use |
|---|---|
| `CELESTIA-windows-x64.exe` | Windows: one file, run it |
| `CELESTIA-linux-x86_64` | Linux: `chmod +x`, then run |
| `…-dossier.zip` / `.tar.gz` | Same program as a folder, if an antivirus blocks the single file |
| `celestia-fw.uf2` | RTC module firmware |
| `SHA256SUMS.txt` | Hashes |

Verifying files, antivirus: [`docs/VERIFICATION.md`](docs/VERIFICATION.md). The executables are not signed yet (Windows shows "unknown publisher"). Code signing policy: [`CODE_SIGNING_POLICY.md`](CODE_SIGNING_POLICY.md).

The settings file `celestia-state.json` is created next to the executable. Network use: outgoing UDP 123 to NTP servers, nothing else. No telemetry, no location service: your position is typed in, or read from your own USB GPS receiver.

## What is displayed

**Time** — 24 h time `HH:MM:SS.mmm` as UTC + a fixed offset (`UTC±hh:mm` always visible), date, day of the year, leap year, progress of the year, status of the source and uncertainty.

**Sun** — season for your hemisphere, next equinox or solstice (date, time, days left).

**Moon** — phase, illuminated fraction, age, next New and Full Moon.

**Gnomon shadow** — direction and length of the shadow of a vertical stick, azimuth and altitude of the Sun.

**Settings** — coordinates (WGS 84, decimal or degrees-minutes-seconds; a button can read them from a USB GPS receiver, offline), fixed time offset (−12:00 to +14:00 in 15 min steps, no daylight saving time), language. Never the time or the date.

## Time sources and statuses

| Source | Role | Accuracy |
|---|---|---|
| NTP (9 servers, majority rule) | Standard | Depends on the link: the bound is at least half the round trip (±120 to 180 ms measured from Sainte-Marie, Madagascar) |
| USB GPS receiver (NMEA) | Fallback when NTP is unreachable | ±0.26 s (assumed latency, measure it with `--gps-test`) |
| RTC module (DS3231) | Keeps time offline and with the PC off; corrected by NTP or GPS | Drift bounded at 7 ppm before measurement (0.6 s per day), then measured |
| PC counter | Interpolation between two synchronisations | 100 ppm assumed before measurement |

| Status | Meaning |
|---|---|
| SYNCHRONISED | Synchronised less than 30 min ago |
| RTC CALIBRATED / RTC UNCALIBRATED | Time from the module, drift measured or not |
| UNVERIFIED | No module, last synchronisation older than 30 min; or module whose battery ran out (late by an unknown amount) |
| FROZEN · LAST SYNC | Reboot with no source: last known instant, not moving |
| SYNCHRONISATION REQUIRED | No source: time hidden |

RTC module: [`docs/RTC-MODULE.en.md`](docs/RTC-MODULE.en.md) (parts, wiring, first use). **The module has not yet been tried on real hardware**: software and firmware are tested against a simulated module, and the compiled firmware runs on an emulated Raspberry Pi Pico (`firmware/emulation/`).

## Known limits

- With no RTC module, no network and no GPS after a reboot, no current time is possible.
- NTP accuracy depends on the network; it is displayed, software cannot improve it.
- The bounds of the RTC module before measurement come from the data sheet, not from a measurement.
- Embedded leap second table: valid until 2027-06-28; after that the screen says so and an update is needed.

## From source

```sh
python3.11 -m venv .venv && . .venv/bin/activate     # Windows: py -3.11 -m venv .venv ; .venv\Scripts\activate
pip install -e .
python -m celestia --lang en
```

Other options: `--console`, `--once`, `--ntp-test`, `--gps-test`, `--rtc-test`. On Linux, the GPS receiver and the RTC module need access to serial ports (Debian/Ubuntu: `dialout` group).

Checks and build: `ruff check . && ruff format --check . && mypy && pytest`, then `python tools/build_exe.py`.

## Documentation

Project documentation (`CONTEXT.md`, `MEMORY.md`, `CONVENTIONS.md`, `JOURNAL.md`, `CHANGELOG.md`) is in French; code, docstrings and the serial protocol identifiers are in English. Real-hardware trials of the RTC module are especially welcome.

## Licence

MIT — see `LICENSE`. Third-party components: `THIRD_PARTY_NOTICES.md`.
