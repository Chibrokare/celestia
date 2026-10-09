"""Fake NTP server for tests: builds RFC 5905 replies from a simulated true time."""

import struct
import threading
from dataclasses import dataclass, field

from celestia.astro.constants import NS_PER_S
from celestia.timesource.sntp import NTP_UNIX_EPOCH_OFFSET_S


def posix_ns_to_ntp(posix_ns: int) -> int:
    """POSIX ns -> 64-bit NTP timestamp (era wrapped to 32-bit seconds)."""
    seconds, nanoseconds = divmod(posix_ns, NS_PER_S)
    ntp_seconds = (seconds + NTP_UNIX_EPOCH_OFFSET_S) % (1 << 32)
    return (ntp_seconds << 32) | ((nanoseconds << 32) // NS_PER_S)


def reply(  # noqa: PLR0913 - one argument per NTP field
    request: bytes,
    receive_posix_ns: int,
    transmit_posix_ns: int,
    *,
    stratum: int = 2,
    leap: int = 0,
    mode: int = 4,
    version: int = 4,
    root_delay_s: float = 0.0,
    root_dispersion_s: float = 0.0,
    echo: bool = True,
) -> bytes:
    """Build a server reply to ``request``."""
    origin = int.from_bytes(request[40:48], "big") if echo else 0
    return struct.pack(
        "!BBbbII4sQQQQ",
        (leap << 6) | (version << 3) | mode,
        stratum,
        6,
        -20,
        round(root_delay_s * 65536),
        round(root_dispersion_s * 65536),
        b"GPS\x00",
        0,
        origin,
        posix_ns_to_ntp(receive_posix_ns),
        posix_ns_to_ntp(transmit_posix_ns),
    )


@dataclass
class FakeNetwork:
    """Simulated servers: true POSIX time = posix_at_mono0 + mono (ns).

    ``offsets_ns[server]`` adds a server error; ``latency_ns`` is one-way.
    """

    posix_at_mono0_ns: int
    latency_ns: int = 10_000_000
    processing_ns: int = 50_000
    offsets_ns: dict[str, int] = field(default_factory=dict)
    failing: set[str] = field(default_factory=set)
    mono_ns: int = 1_000_000_000_000
    calls: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def exchange(self, server: str, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
        with self.lock:
            return self._exchange(server, request)

    def _exchange(self, server: str, request: bytes) -> tuple[bytes, int, int]:
        self.calls += 1
        if server in self.failing:
            raise TimeoutError("timed out")
        t1 = self.mono_ns
        offset = self.offsets_ns.get(server, 0)
        t2 = self.posix_at_mono0_ns + t1 + self.latency_ns + offset
        t3 = t2 + self.processing_ns
        t4 = t1 + 2 * self.latency_ns + self.processing_ns
        self.mono_ns = t4 + 1_000_000
        return reply(request, t2, t3), t1, t4
