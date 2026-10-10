"""Simulated USB GPS receiver: NMEA bursts on a simulated monotonic counter."""

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import UtcTime, utc_to_tai_ns
from celestia.timesource.gps import READ_TIMEOUT_S

MONO0 = 10**12
"""Monotonic counter at the UTC second of the first burst."""
TIMEOUT_NS = round(READ_TIMEOUT_S * NS_PER_S)


def nmea(body: str) -> str:
    """Return ``$body*hh`` with its checksum."""
    value = 0
    for character in body:
        value ^= ord(character)
    return f"${body}*{value:02X}"


def rmc(utc: UtcTime, status: str = "A", talker: str = "GN") -> str:
    """Return an RMC sentence for ``utc`` (centiseconds)."""
    c = utc.calendar()
    clock = f"{c.hour:02d}{c.minute:02d}{c.second:02d}.{c.nanosecond // 10_000_000:02d}"
    date = f"{c.day:02d}{c.month:02d}{c.year % 100:02d}"
    return nmea(f"{talker}RMC,{clock},{status},1650.000,S,04955.000,E,0.0,,{date},,,A")


GGA = nmea("GNGGA,040000.00,1650.000,S,04955.000,E,1,08,1.0,5.0,M,0.0,M,,")


class FakePort:
    """Serial port delivering timed chunks; ``clock[0]`` is the monotonic counter."""

    def __init__(self, chunks: list[tuple[int, bytes]], clock: list[int]) -> None:
        self.chunks = sorted(chunks)
        self.clock = clock
        self.closed = False

    @property
    def in_waiting(self) -> int:
        if self.chunks and self.chunks[0][0] <= self.clock[0]:
            return len(self.chunks[0][1])
        return 0

    def read(self, size: int = 1) -> bytes:
        if self.chunks and self.chunks[0][0] <= self.clock[0] + TIMEOUT_NS:
            at, data = self.chunks.pop(0)
            self.clock[0] = max(self.clock[0], at)
            return data
        self.clock[0] += TIMEOUT_NS
        return b""

    def close(self) -> None:
        self.closed = True


def bursts(
    first: UtcTime, count: int, latency_ns: int, status: str = "A", jitter: tuple[int, ...] = ()
) -> list[tuple[int, bytes]]:
    """Return ``count`` one-second bursts (GGA then RMC, 5 ms apart) after ``first``."""
    chunks = []
    for k in range(count):
        utc = UtcTime(first.days, first.tod_ns + k * NS_PER_S)
        extra = jitter[k] if k < len(jitter) else 0
        start = MONO0 + k * NS_PER_S + latency_ns + extra
        chunks.append((start, (GGA + "\r\n").encode()))
        chunks.append((start + 5_000_000, (rmc(utc, status) + "\r\n").encode()))
    return chunks


def true_tai(first: UtcTime, mono_ns: int) -> int:
    """True TAI at ``mono_ns`` (the counter does not drift in the simulation)."""
    return utc_to_tai_ns(first) + (mono_ns - MONO0)
