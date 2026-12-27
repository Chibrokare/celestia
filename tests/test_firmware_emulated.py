"""The firmware image itself on an emulated Raspberry Pi Pico, driven by ``timesource.rtc``.

``tests/test_firmware.py`` covers the portable core, compiled for the host.
Here the published image (``celestia-fw.uf2``: core, ``main.c``, Pico SDK, USB
and I2C drivers) runs on an emulated RP2040 with a DS3231 and an AT24C32
modelled from their data sheets (``firmware/emulation/``): the boot, the pins,
the bus timing, the interrupt of the 1 Hz signal and the USB link are those of
the real program.

What this cannot show (``firmware/emulation/README.md``): the accuracy of a
real crystal, the latency of a real USB port, the wiring, the battery, a chip
that departs from its data sheet. No accuracy figure comes from these tests.

Needs Node.js with rp2040js, the ARM compiler and the firmware image; skipped
without them unless ``CELESTIA_EMULATION_REQUIRED=1`` (set by the CI). The
emulation runs at about half the speed of the hardware.
"""

import itertools
import json
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.timesource.rtc import EVENT_SET, EVENT_STOPPED, RtcSource
from celestia.timesource.rtc_calibration import RTC_FILE_NAME
from celestia.timesource.rtc_protocol import (
    FLAG_EEPROM,
    FLAG_JUMPER,
    FLAG_OSF,
    FLAG_RTC_ERROR,
    Edge,
    Pong,
    parse,
    ping_request,
    set_time_request,
    write_aging_request,
    write_record_request,
)
from tests.emulated_module import REQUIRED_VARIABLE, EmulatedModule, assemble_rom, missing
from tests.fake_rtc import TIMEOUT_NS
from tests.test_rtc import MONO0, MS, correct_rtc_ns, ntp, true_tai

_MISSING = missing()
if _MISSING and os.environ.get(REQUIRED_VARIABLE) == "1":  # pragma: no cover - CI guard
    raise RuntimeError(f"Émulation du module exigée mais impossible : {_MISSING}")
pytestmark = pytest.mark.skipif(bool(_MISSING), reason=f"émulation du module : {_MISSING}")

US = 1_000
RTC0 = 851_601_594
"""2026-12-26T11:59:54 on the RTC when the module is powered."""
OFF_S = 3 * 86_400


@pytest.fixture(scope="module")
def rom(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return assemble_rom(tmp_path_factory.mktemp("rom"))


Launcher = Callable[..., EmulatedModule]


@pytest.fixture
def launch(rom: Path) -> Iterator[Launcher]:
    """Start emulated modules on a host counter that begins at 0; stop them at the end."""
    started: list[EmulatedModule] = []

    def start(clock: list[int], mono0_ns: int = 0, **options: object) -> EmulatedModule:
        module = EmulatedModule(rom, clock, mono0_ns, TIMEOUT_NS, **options)
        started.append(module)
        return module

    yield start
    for module in started:
        module.stop()


def _edges(module: EmulatedModule) -> list[Edge]:
    sentences = [parse(line) for line in module.lines("$CLE")]
    return [sentence for sentence in sentences if isinstance(sentence, Edge)]


def test_boot_wiring_and_edges(launch: Launcher) -> None:
    clock = [0]
    module = launch(clock, rtc=RTC0, osf=0, temp=27.25, phase_us=400_000)
    clock[0] = 3 * NS_PER_S
    state = module.ask("STATE")
    assert state["connected"]  # USB-CDC enumerated
    assert state["control"] == 0x00  # the firmware asked for the 1 Hz square wave
    assert state["sclBitNanos"] == pytest.approx(2500, abs=10)  # I2C at 400 kHz
    assert state["pins"]["4"] == {"function": 3, "pullUp": True, "input": False}  # I2C0 SDA
    assert state["pins"]["5"] == {"function": 3, "pullUp": True, "input": False}  # I2C0 SCL
    assert (state["pins"]["6"]["function"], state["pins"]["6"]["pullUp"]) == (5, True)
    assert (state["pins"]["7"]["function"], state["pins"]["7"]["pullUp"]) == (5, True)
    edges = _edges(module)
    assert [edge.sequence for edge in edges] == [1, 2, 3]
    # Each sentence carries the second that begins at the edge, dated by the interrupt within
    # a few microseconds of the edge of the model (400 ms, then every second).
    assert [edge.rtc_s for edge in edges] == [RTC0 + 1, RTC0 + 2, RTC0 + 3]
    for index, edge in enumerate(edges):
        assert 0 <= edge.edge_us - (400_000 + index * 1_000_000) <= 5
    assert {(edge.temperature_centi_c, edge.flags) for edge in edges} == {(2725, FLAG_EEPROM)}
    # Reading the 19 registers at 400 kHz and sending the sentence: well under 2 ms.
    assert all(at - edge.edge_us < 2_000 for (at, _), edge in zip(module.log, edges, strict=True))


def test_writes_are_refused_without_the_jumper(launch: Launcher) -> None:
    clock = [0]
    module = launch(clock, rtc=RTC0, osf=0)
    clock[0] = 2 * NS_PER_S
    before = module.ask("STATE")
    module.write(set_time_request(1, 900_000_000, module.module_us() + 500_000))
    module.write(write_aging_request(2, 5))
    module.write(write_record_request(3, b"\xaa\xbb\xcc"))
    clock[0] += 2 * NS_PER_S
    answers = sorted(module.lines("$CLA"))
    assert [answer.split("*")[0] for answer in answers] == [
        "$CLA,A,2,NOJUMPER", "$CLA,T,1,NOJUMPER", "$CLA,W,3,NOJUMPER",
    ]  # fmt: skip
    # Seen from the chips, not from what the firmware says: nothing was written.
    after = module.ask("STATE")
    for key in ("status", "aging", "generation", "eepromWrites", "eepromHead"):
        assert after[key] == before[key]
    assert [edge.rtc_s for edge in _edges(module)] == [RTC0 + 1 + i for i in range(4)]


def test_noise_and_oversized_lines_are_ignored(launch: Launcher) -> None:
    clock = [0]
    module = launch(clock, rtc=RTC0, osf=0)
    clock[0] = NS_PER_S
    noise = b"\x00\xff\xfe$CLQ,H*00\n" + b"X" * 700 + b"\n$CLQ,P,1\n"
    module.ask("RAW " + noise.hex())
    module.write(ping_request(77))
    clock[0] += NS_PER_S
    replies = [line for line in module.lines() if not line.startswith("$CLE")]
    assert len(replies) == 1
    pong = parse(replies[0])
    assert isinstance(pong, Pong)
    assert pong.token == 77
    assert 0 < pong.tx_us - pong.rx_us < 100


def test_missing_ds3231_is_reported(launch: Launcher) -> None:
    clock = [0]
    module = launch(clock, ds3231=0)
    source = RtcSource(Path("unused"), lambda: ["COM5"], lambda device: module, lambda: clock[0])
    while clock[0] < 6 * NS_PER_S:
        if not source.step():
            clock[0] += TIMEOUT_NS
    edges = _edges(module)
    assert len(edges) >= 3
    # The EEPROM of the board still answers; the DS3231 does not.
    absent = FLAG_RTC_ERROR | FLAG_EEPROM
    assert all((edge.rtc_s, edge.flags) == (0, absent) for edge in edges)
    # One sentence per 1.5 s, to the granularity of the main loop.
    assert all(0 <= b.edge_us - a.edge_us - 1_500_000 <= 5 for a, b in itertools.pairwise(edges))
    status = source.status()
    assert status.flags & FLAG_RTC_ERROR
    assert not status.usable
    assert source.reading(clock[0]) is None


@pytest.mark.parametrize("reset_edge", [0, 1])
def test_time_setting_reports_only_edges_of_the_new_time(launch: Launcher, reset_edge: int) -> None:
    """Firmware 1.0.1: found by this emulation, invisible to the host-compiled core.

    While the command waits for its instant, an edge of the replaced time is captured by
    the interrupt. 1.0.0 then sent it with the new time; and when the first edge of the new
    time came more than 1.5 s after the last edge of the old one (chip that keeps its level
    at the reset of the chain), it also sent a "no signal" sentence.
    """
    clock = [0]
    module = launch(clock, rtc=RTC0, jumper=1, phase_us=400_000, reset_edge=reset_edge)
    clock[0] = 2_000 * MS
    at_us = 3_000_000  # the old edges fall at 0.4 s past each second: the last one at 2.4 s
    module.write(set_time_request(7, 851_700_000, at_us))
    clock[0] = 6_500 * MS
    assert [line.split("*")[0] for line in module.lines("$CLA")] == ["$CLA,T,7,OK,1"]
    state = module.ask("STATE")
    # The second began where it was asked, to the timing of the I2C write.
    assert abs((state["nextSecondMicros"] - at_us) % 1_000_000) <= 10
    edges = _edges(module)
    assert all(not edge.flags & FLAG_RTC_ERROR for edge in edges)
    after = [edge for edge in edges if edge.rtc_s >= 851_700_000]
    assert [edge.sequence for edge in edges] == list(range(1, len(edges) + 1))
    assert all(edge.rtc_s < RTC0 + 10 for edge in edges if edge not in after)
    assert [edge.rtc_s - 851_700_000 for edge in after if edge.edge_us > at_us + 10] == [1, 2, 3]
    for edge in after:
        # Second n of the new time begins n seconds after the requested instant.
        assert abs(edge.edge_us - (at_us + (edge.rtc_s - 851_700_000) * 1_000_000)) <= 20


class Case(NamedTuple):
    """One hardware situation for the whole cycle of the driver."""

    options: dict[str, object]
    eeprom: bool = True
    tolerance_ns: int = 100 * US
    ppm: float = 0.0
    full: bool = False


CASES = {
    "nominal": Case({}, full=True),
    "sans front à la remise à zéro": Case({"reset_edge": 0}),
    "USB irrégulier": Case(
        {"usb_latency_us": 100, "usb_jitter_us": 1500, "seed": 7}, tolerance_ns=2 * MS
    ),
    "EEPROM à l'adresse 0x50": Case({"eeprom_address": 0x50}),
    "sans EEPROM": Case({"eeprom": 0}, eeprom=False),
    "quartz rapide de 2 ppm": Case({"ppm": 2.0}, ppm=2.0),
}


def _run(source: RtcSource, clock: list[int], until: Callable[[], bool], limit_ns: int) -> None:
    end = clock[0] + limit_ns
    while not until():
        assert clock[0] < end, "état attendu non atteint"
        if not source.step():
            clock[0] += TIMEOUT_NS


def _for(source: RtcSource, clock: list[int], duration_ns: int) -> None:
    end = clock[0] + duration_ns
    _run(source, clock, lambda: clock[0] >= end, duration_ns + NS_PER_S)


@pytest.mark.parametrize("name", list(CASES))
def test_driver_cycle_with_power_cut(  # noqa: PLR0915 - one scenario, told in order
    launch: Launcher, tmp_path: Path, name: str
) -> None:
    """Detection, time setting, calibration, then three days without power or network."""
    case = CASES[name]
    clock = [MONO0]
    # The RTC of the module is 5 s behind UTC; its seconds begin 400 ms after those of UTC.
    phase_ns = (NS_PER_S - correct_rtc_ns(MONO0) % NS_PER_S + 400 * MS) % NS_PER_S
    rtc_s = correct_rtc_ns(MONO0 + phase_ns) // NS_PER_S - 6
    module = launch(
        clock, MONO0, rtc=rtc_s, phase_us=phase_ns // 1000, jumper=0 if case.full else 1,
        **case.options,
    )  # fmt: skip
    path = tmp_path / RTC_FILE_NAME
    source = RtcSource(path, lambda: ["COM5"], lambda device: module, lambda: clock[0])
    present = FLAG_EEPROM if case.eeprom else 0

    _run(source, clock, lambda: bool(source.status().flags & FLAG_OSF), 6 * NS_PER_S)
    assert source.status().firmware == "1.0.1"
    _for(source, clock, 2 * NS_PER_S)  # a few edges dated on the counter of the host
    assert source.reading(clock[0]) is None  # never calibrated

    if case.full:
        # A new DS3231 has its Oscillator Stop Flag raised: without the jumper nothing is
        # written, the flag stays and the time of the module stays doubtful (D-078).
        source.on_sync(ntp(clock[0] - NS_PER_S))
        _run(source, clock, lambda: source.status().event == EVENT_STOPPED, 3 * NS_PER_S)
        _for(source, clock, NS_PER_S)
        doubtful = source.reading(clock[0])
        assert doubtful is not None
        assert doubtful.doubtful
        state = module.ask("STATE")
        assert (state["status"] & 0x80, state["generation"], state["eepromWrites"]) == (0x80, 0, 0)
        module.ask("JUMPER 1")
        _run(source, clock, lambda: bool(source.status().flags & FLAG_JUMPER), 3 * NS_PER_S)
        _for(source, clock, 100 * MS)

    # With the jumper and an NTP synchronisation: the RTC is set, the calibration stored.
    source.on_sync(ntp(clock[0] - NS_PER_S))
    _run(source, clock, lambda: source.status().usable, 8 * NS_PER_S)
    status = source.status()
    assert (status.flags, status.event) == (FLAG_JUMPER | present, EVENT_SET)
    reading = source.reading(clock[0])
    assert reading is not None
    assert abs(reading.tai_ns - true_tai(clock[0])) <= case.tolerance_ns
    assert reading.error_ns <= 103 * MS
    state = module.ask("STATE")
    assert state["generation"] == 1
    assert (state["eepromWrites"] > 0, state["eepromRefused"]) == (case.eeprom, 0)
    # The seconds of the chip now begin with those of UTC (TAI0 is 250 ms into a UTC second).
    phase = (state["nextSecondMicros"] * 1000 + 250 * MS) % NS_PER_S
    assert min(phase, NS_PER_S - phase) <= case.tolerance_ns

    if case.full:
        # A second synchronisation, 20 s later: the calibration is kept, not restarted.
        _for(source, clock, 20 * NS_PER_S)
        source.on_sync(ntp(clock[0] - NS_PER_S))
        _for(source, clock, NS_PER_S)
        assert source.status().usable
        assert source.status().event == EVENT_SET
        reading = source.reading(clock[0])
        assert reading is not None
        assert abs(reading.tai_ns - true_tai(clock[0])) <= case.tolerance_ns

    # Power cut: module unplugged and PC off for three days; the DS3231 runs on its battery.
    # Then another start of the PC (unrelated counter), no network, no jumper. With an
    # EEPROM, on another PC as well: the file of this one is removed.
    module.ask("JUMPER 0")
    saved = tmp_path / "battery.json"
    saved.write_text(json.dumps(module.ask("DUMP")), encoding="ascii")
    restart_ns = 5 * 10**11
    tai_at_restart = true_tai(clock[0]) + OFF_S * NS_PER_S
    if case.eeprom:
        path.unlink()
    clock = [restart_ns]
    later = launch(clock, restart_ns, restore=saved, off_seconds=OFF_S, osf=0, **case.options)
    other = RtcSource(path, lambda: ["COM5"], lambda device: later, lambda: clock[0])
    _run(other, clock, lambda: other.reading(clock[0]) is not None, 8 * NS_PER_S)
    reading = other.reading(clock[0])
    assert reading is not None
    error_ns = reading.tai_ns - (tai_at_restart + clock[0] - restart_ns)
    # A crystal 2 ppm fast gains 0.518 s in three days: the module cannot know it after a
    # single synchronisation, but its error bound must cover it.
    expected_ns = round(case.ppm * 1e-6 * OFF_S * NS_PER_S)
    assert abs(error_ns - expected_ns) <= case.tolerance_ns + 400 * US * bool(case.ppm)
    assert abs(error_ns) <= reading.error_ns
    assert 1_900 * MS <= reading.error_ns <= 1_930 * MS
    assert all(b",T," not in data and b",W," not in data for data in later.written)
