"""The firmware core (C) and the host driver (Python) agree on the protocol.

The portable core of the firmware (firmware/src/core.c) is compiled for the
host with its simulated hardware (firmware/test/) and driven here:

* its own assertions (firmware/test/test_core.c) must pass;
* ``timesource.rtc`` is run against it through a serial port stand-in, so the
  sentences exchanged are produced and parsed by the real code of both sides.

Skipped on Windows and when no C compiler is available: the CI runs it on
Linux, where the firmware itself is compiled.
"""

import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.timesource.rtc import EVENT_SET, EVENT_STOPPED, RtcSource
from celestia.timesource.rtc_calibration import RTC_FILE_NAME, from_record
from celestia.timesource.rtc_protocol import FLAG_EEPROM, FLAG_JUMPER, FLAG_OSF, split
from tests.fake_rtc import TIMEOUT_NS
from tests.test_rtc import MONO0, MS, correct_rtc_ns, ntp, true_tai

FIRMWARE = Path(__file__).resolve().parents[1] / "firmware"
COMPILER = shutil.which("gcc") or shutil.which("cc")
pytestmark = pytest.mark.skipif(
    COMPILER is None or sys.platform == "win32", reason="firmware host tests run on Linux"
)
LATENCY_NS = 300_000


@pytest.fixture(scope="module")
def binary(tmp_path_factory: pytest.TempPathFactory) -> Path:
    assert COMPILER is not None
    output = tmp_path_factory.mktemp("firmware") / "test_core"
    sources = [FIRMWARE / "src" / "core.c", FIRMWARE / "test" / "hal_sim.c",
               FIRMWARE / "test" / "test_core.c"]  # fmt: skip
    subprocess.run(
        [COMPILER, "-std=c11", "-Wall", "-Wextra", "-Werror", "-O1",
         f"-I{FIRMWARE / 'src'}", f"-I{FIRMWARE / 'test'}", "-o", str(output),
         *(str(source) for source in sources)],
        check=True,
    )  # fmt: skip
    return output


def test_core_assertions(binary: Path) -> None:
    result = subprocess.run([str(binary)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip().endswith("0 failures")


class CorePort:
    """Serial port whose other end is the compiled firmware core, on the simulated clock."""

    def __init__(self, binary: Path, clock: list[int], rtc_s: int, edge_ns: int) -> None:
        self.clock = clock
        self.process = subprocess.Popen(
            [str(binary), "script"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )
        self.next_edge_ns = edge_ns
        self.out: list[tuple[int, bytes]] = []
        self.pending = b""
        self.written: list[bytes] = []
        self.closed = False
        self._run(f"T {self._us(edge_ns - NS_PER_S)}", f"S {rtc_s - 1}")

    def _us(self, mono_ns: int) -> int:
        return (mono_ns - MONO0) // 1000 + 5_000_000

    def _mono(self, mcu_us: int) -> int:
        return MONO0 + (mcu_us - 5_000_000) * 1000

    def _run(self, *directives: str) -> list[str]:
        assert self.process.stdin is not None
        assert self.process.stdout is not None
        self.process.stdin.write("\n".join([*directives, "?"]) + "\n")
        self.process.stdin.flush()
        lines = []
        while (line := self.process.stdout.readline().rstrip("\r\n")) != "#":
            if line:
                lines.append(line)
        return lines

    def _queue(self, at_ns: int, lines: list[str]) -> None:
        self.out += [(at_ns + LATENCY_NS, (line + "\r\n").encode()) for line in lines]
        self.out.sort()

    def _edges(self, until_ns: int) -> None:
        while self.next_edge_ns <= until_ns:
            edge = self.next_edge_ns
            self._queue(edge, self._run(f"T {self._us(edge)}", "E"))
            self.next_edge_ns += NS_PER_S

    def jumper(self, fitted: bool) -> None:
        self._run(f"J {int(fitted)}")

    @property
    def in_waiting(self) -> int:
        self._edges(self.clock[0])
        return sum(len(data) for at, data in self.out if at <= self.clock[0])

    def read(self, size: int = 1) -> bytes:
        self._edges(self.clock[0] + TIMEOUT_NS)
        if self.out and self.out[0][0] <= self.clock[0] + TIMEOUT_NS:
            at, data = self.out.pop(0)
            self.clock[0] = max(self.clock[0], at)
            return data
        self.clock[0] += TIMEOUT_NS
        return b""

    def write(self, data: bytes) -> int:
        self.written.append(data)
        self._edges(self.clock[0])
        *lines, self.pending = (self.pending + data).split(b"\n")
        for raw in lines:
            text = raw.decode("ascii")
            received = self.clock[0] + LATENCY_NS
            answers = self._run(f"T {self._us(received)}", f"L {text}")
            fields = split(text)
            answered = received
            if fields is not None and fields[:2] == ["Q", "T"] and answers[0].split(",")[3] == "OK":
                # The core waited for the requested instant: the second restarts there.
                answered = self._mono(int(fields[4]))
                self.next_edge_ns = answered + NS_PER_S
                self.out = [item for item in self.out if item[0] <= answered]
            self._queue(answered, answers)
        return len(data)

    def close(self) -> None:
        self.closed = True

    def stop(self) -> None:
        assert self.process.stdin is not None
        self.process.stdin.close()
        self.process.wait(timeout=5)


@pytest.fixture
def core(binary: Path) -> Iterator[tuple[CorePort, list[int]]]:
    clock = [MONO0]
    # The module's RTC is 5 s behind UTC; its seconds begin 400 ms after those of UTC.
    rtc_s = correct_rtc_ns(MONO0) // NS_PER_S - 5
    port = CorePort(binary, clock, rtc_s, MONO0 + 1_150 * MS)
    yield port, clock
    port.stop()


def _run(source: RtcSource, clock: list[int], duration_ns: int) -> None:
    end = clock[0] + duration_ns
    while clock[0] < end:
        if not source.step():
            clock[0] += TIMEOUT_NS


def test_driver_against_the_firmware_core(core: tuple[CorePort, list[int]], tmp_path: Path) -> None:
    port, clock = core
    path = tmp_path / RTC_FILE_NAME

    def new_source() -> RtcSource:
        return RtcSource(path, lambda: ["COM5"], lambda device: port, lambda: clock[0])

    source = new_source()
    _run(source, clock, 6 * NS_PER_S)
    status = source.status()
    assert (status.device, status.firmware, status.module_id) == (
        "COM5", "1.0.1", "E661A4D1234567AB",
    )  # fmt: skip
    assert status.temperature_centi_c == 2725
    assert status.aging == 0
    assert source.reading(clock[0]) is None  # never calibrated

    # A DS3231 powers on with its Oscillator Stop Flag raised: without the jumper nothing is
    # written, so the flag stays and the time of the module stays doubtful (D-078); first
    # use needs the jumper.
    source.on_sync(ntp(clock[0] - NS_PER_S))
    _run(source, clock, 3 * NS_PER_S)
    doubtful = source.reading(clock[0])
    assert doubtful is not None
    assert doubtful.doubtful
    assert source.status().event == EVENT_STOPPED
    assert all(b",T," not in data and b",W," not in data for data in port.written)

    # With the jumper and an NTP synchronisation: the RTC is set, the EEPROM written.
    port.jumper(True)
    _run(source, clock, 2 * NS_PER_S)
    assert source.status().flags == FLAG_JUMPER | FLAG_EEPROM | FLAG_OSF
    source.on_sync(ntp(clock[0] - NS_PER_S))
    _run(source, clock, 6 * NS_PER_S)
    status = source.status()
    assert status.flags == FLAG_JUMPER | FLAG_EEPROM  # OSF cleared by the time setting
    assert (status.usable, status.event) == (True, EVENT_SET)
    reading = source.reading(clock[0])
    assert reading is not None
    assert abs(reading.tai_ns - true_tai(clock[0])) <= 400_000
    assert reading.error_ns <= 102 * MS
    # The seconds of the RTC now begin with those of UTC, to the timing of the exchange
    # (TAI0 is 250 ms into a UTC second).
    phase = (port.next_edge_ns - MONO0 + 250 * MS) % NS_PER_S
    assert min(phase, NS_PER_S - phase) <= 400_000

    # Another PC (no file): the record stored by the firmware is read back and used.
    path.unlink()
    port.jumper(False)
    other = new_source()
    _run(other, clock, 6 * NS_PER_S)
    reading = other.reading(clock[0])
    assert reading is not None
    assert abs(reading.tai_ns - true_tai(clock[0])) <= 400_000
    stored = [data for data in port.written if b",W," in data][-1]
    record = from_record(bytes.fromhex(split(stored.decode())[3]))  # type: ignore[index]
    assert record.generation == 1
