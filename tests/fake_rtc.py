"""Simulated RTC module (firmware + DS3231 + EEPROM) on a simulated host counter.

``clock[0]`` is the host monotonic counter in ns; it is also the true time of
the simulation (the host counter does not drift). The module answers the
protocol of ``celestia.timesource.rtc_protocol`` version 1 the way the
firmware does (firmware/src/core.c), with the data sheet behaviour of the
DS3231: the falling edge of the 1 Hz output marks the seconds, writing the
seconds restarts the second, a positive aging value slows the oscillator by
about 0.1 ppm per unit.
"""

import bisect

from celestia.astro.constants import NS_PER_S
from celestia.timesource.rtc import READ_TIMEOUT_S
from celestia.timesource.rtc_protocol import (
    FLAG_EEPROM,
    FLAG_JUMPER,
    FLAG_OSF,
    FLAG_RTC_ERROR,
    MAX_RECORD_BYTES,
    encode,
    split,
)

TIMEOUT_NS = round(READ_TIMEOUT_S * NS_PER_S)
SET_HORIZON_US = 2_500_000
"""The firmware refuses a time setting further ahead than this."""


class FakeModule:
    """Serial port of a simulated module; every attribute can be changed by a test."""

    def __init__(  # noqa: PLR0913 - one argument per simulated property
        self,
        clock: list[int],
        rtc_ns: int,
        *,
        drift_ppm: float = 0.0,
        jumper: bool = False,
        eeprom: bool = True,
        osf: bool = False,
        generation: int = 0,
        latency_ns: int = 300_000,
        major: int = 1,
    ) -> None:
        self.clock = clock
        self.drift_ppm = drift_ppm
        self.jumper = jumper
        self.eeprom = eeprom
        self.osf = osf
        self.generation = generation
        self.latency_ns = latency_ns
        self.major = major
        self.aging = 0
        self.record = b""
        self.temperature_centi_c = 2725
        self.rtc_error = False
        self.refuse_writes = False
        self.mute_hello = False
        self.silent = False
        self.silent_after_set = False
        self.drop_set_answer = False
        self.ignore_set = False
        self.unplugged = False
        self.closed = False
        self.written: list[bytes] = []
        self.sequence = 0
        self._mono0 = clock[0]
        self._base_mono = clock[0]
        self._base_rtc = rtc_ns
        self._next_second = rtc_ns // NS_PER_S + 1
        self._out: list[tuple[int, bytes]] = []
        self._in = b""

    # Simulated physics --------------------------------------------------------------------

    def _rate(self) -> float:
        return (self.drift_ppm - 0.1 * self.aging) * 1e-6

    def rtc_ns(self, mono_ns: int) -> int:
        """RTC time at ``mono_ns``."""
        return self._base_rtc + round((mono_ns - self._base_mono) * (1.0 + self._rate()))

    def mcu_us(self, mono_ns: int) -> int:
        """Counter of the microcontroller at ``mono_ns``."""
        return 5_000_000 + (mono_ns - self._mono0) // 1000

    def _mono_of_mcu(self, mcu_us: int) -> int:
        return self._mono0 + (mcu_us - 5_000_000) * 1000

    def _rebase(self, mono_ns: int, rtc_ns: int | None = None) -> None:
        self._base_rtc = self.rtc_ns(mono_ns) if rtc_ns is None else rtc_ns
        self._base_mono = mono_ns
        self._next_second = self._base_rtc // NS_PER_S + 1

    def flags(self) -> int:
        return (
            (FLAG_OSF if self.osf else 0)
            | (FLAG_JUMPER if self.jumper else 0)
            | (FLAG_EEPROM if self.eeprom else 0)
            | (FLAG_RTC_ERROR if self.rtc_error else 0)
        )

    def _emit(self, at_ns: int, data: bytes) -> None:
        bisect.insort(self._out, (at_ns + self.latency_ns, data))

    def _edges(self, until_ns: int) -> None:
        """Queue the edges that occur up to ``until_ns`` (none while ``silent``: 1 Hz lost)."""
        while not self.silent:
            remaining = self._next_second * NS_PER_S - self._base_rtc
            edge_ns = self._base_mono + round(remaining / (1.0 + self._rate()))
            if edge_ns > until_ns:
                return
            self.sequence += 1
            self._emit(
                edge_ns,
                encode(
                    "E",
                    self.sequence,
                    self._next_second,
                    self.mcu_us(edge_ns),
                    self.temperature_centi_c,
                    self.flags(),
                ).replace(b"\n", b"\r\n"),
            )
            self._next_second += 1

    def skip(self, duration_ns: int) -> None:
        """Let ``duration_ns`` pass without traffic (PC asleep, test fast-forward)."""
        self._edges(self.clock[0])
        self._out.clear()
        self.clock[0] += duration_ns
        self._next_second = self.rtc_ns(self.clock[0]) // NS_PER_S + 1

    def glitch(self, shift_ns: int) -> None:
        """Shift the RTC time without telling anyone (disturbed oscillator)."""
        self._rebase(self.clock[0], self.rtc_ns(self.clock[0]) + shift_ns)

    # Firmware -----------------------------------------------------------------------------

    def _command(self, fields: list[str], at_ns: int) -> None:  # noqa: PLR0912
        if fields[0] != "Q" or len(fields) < 2:
            return
        command, arguments = fields[1], fields[2:]
        if command == "H" and self.mute_hello:
            return
        if command == "H":
            self._emit(
                at_ns,
                encode("H", self.major, 0, "1.0.0", "E661A4D1234567AB", self.flags(),
                       self.generation),
            )  # fmt: skip
            return
        token = arguments[0]

        def answer(status: str, *data: object, at: int = at_ns) -> None:
            self._emit(at, encode("A", command, token, status, *data))

        if command == "P":
            self._emit(
                at_ns + 50_000, encode("P", token, self.mcu_us(at_ns), self.mcu_us(at_ns + 50_000))
            )
        elif command == "G":
            answer("OK", self.aging)
        elif command == "R":
            if not self.eeprom:
                answer("NOEEPROM")
            elif not self.record:
                answer("EMPTY")
            else:
                answer("OK", self.record.hex().upper())
        elif command in "TAW" and (not self.jumper or self.refuse_writes):
            answer("NOJUMPER")
        elif command == "T" and self.ignore_set:
            return
        elif command == "T":
            rtc_s, at_us = int(arguments[1]), int(arguments[2])
            ahead = at_us - self.mcu_us(at_ns)
            if not 0 < ahead <= SET_HORIZON_US:
                answer("BADARG")
                return
            start_ns = self._mono_of_mcu(at_us)
            self._edges(start_ns)
            self._rebase(start_ns, rtc_s * NS_PER_S)
            self.osf = False
            self.generation += 1
            self.silent = self.silent_after_set
            if not self.drop_set_answer:
                answer("OK", self.generation, at=start_ns)
        elif command == "A":
            self._edges(at_ns)
            self._rebase(at_ns)
            self.aging = int(arguments[1])
            answer("OK", self.aging)
        elif command == "W":
            data = bytes.fromhex(arguments[1])
            if not self.eeprom:
                answer("NOEEPROM")
            elif len(data) > MAX_RECORD_BYTES:
                answer("BADARG")
            else:
                self.record = data
                answer("OK")

    # Serial port --------------------------------------------------------------------------

    @property
    def in_waiting(self) -> int:
        if self.unplugged:
            raise OSError("device removed")
        self._edges(self.clock[0])
        return sum(len(data) for at, data in self._out if at <= self.clock[0])

    def read(self, size: int = 1) -> bytes:
        if self.unplugged:
            raise OSError("device removed")
        self._edges(self.clock[0] + TIMEOUT_NS)
        if self._out and self._out[0][0] <= self.clock[0] + TIMEOUT_NS:
            at, data = self._out.pop(0)
            self.clock[0] = max(self.clock[0], at)
            return data
        self.clock[0] += TIMEOUT_NS
        return b""

    def write(self, data: bytes) -> int:
        if self.unplugged:
            raise OSError("device removed")
        self.written.append(data)
        self._edges(self.clock[0])
        *lines, self._in = (self._in + data).split(b"\n")
        for raw in lines:
            fields = split(raw.decode("ascii", "replace"))
            if fields is not None:
                self._command(fields, self.clock[0] + self.latency_ns)
        return len(data)

    def close(self) -> None:
        self.closed = True


class SilentPort:
    """Serial port of another device (a GPS receiver): NMEA only, records any write."""

    def __init__(self, clock: list[int]) -> None:
        self.clock = clock
        self.written: list[bytes] = []
        self.closed = False

    @property
    def in_waiting(self) -> int:
        return 0

    def read(self, size: int = 1) -> bytes:
        self.clock[0] += 20 * TIMEOUT_NS
        return b"$GNGGA,040000.00,1650.000,S,04955.000,E,1,08,1.0,5.0,M,0.0,M,,*6A\r\n"

    def write(self, data: bytes) -> int:
        self.written.append(data)
        return len(data)

    def close(self) -> None:
        self.closed = True
