"""Minimal SNTP client timed by the monotonic counter (RFC 5905, client mode; D-039).

``ntplib`` stamps its requests with the wall clock of the ``time`` module (the Windows system
clock), which AGENTS.md §4 forbids. This client stamps the request (t1) and
the reply (t4) with the monotonic counter (``timesource.counter``); only differences t4 - t1 are
used, so the system clock is never read.

For one exchange, with server receive time t2 and transmit time t3 (UTC):

* round-trip delay: delta = (t4 - t1) - (t3 - t2);
* UTC at t4: t3 + delta / 2 (symmetric paths assumed);
* error bound (RFC 5905 root distance): delta / 2 + root_delay / 2 + root_dispersion.

The transmit timestamp of the request carries a random nonce, which the
server must echo in the origin field; a reply without it is rejected.

Limits: an NTP timestamp cannot express 23:59:60, so during an inserted leap
second the result may be off by up to 1 s; NTP era 0 ends in 2036 and is
resolved with a pivot valid until 2162.
"""

import ipaddress
import os
import socket
import struct
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Final, NamedTuple

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_posix_ns, utc_to_tai_ns
from celestia.calendar.gregorian import days_from_civil
from celestia.timesource.counter import monotonic_ns

NTP_PORT: Final = 123
PACKET_SIZE: Final = 48
NTP_UNIX_EPOCH_OFFSET_S: Final = 2_208_988_800
"""Seconds from 1900-01-01 (NTP era 0) to 1970-01-01 (RFC 868, RFC 5905)."""
_ERA_S: Final = 1 << 32
# NTP seconds of 2026-01-01: era-0 values below this pivot belong to era 1.
_ERA_PIVOT_S: Final = days_from_civil(2026, 1, 1) * 86_400 + NTP_UNIX_EPOCH_OFFSET_S
_REQUEST_FIRST_BYTE: Final = (0 << 6) | (4 << 3) | 3  # LI 0, version 4, mode 3 (client)
_SERVER_MODE: Final = 4
_LEAP_ALARM: Final = 3
_MAX_STRATUM: Final = 15
_FORMAT: Final = "!BBbbII4sQQQQ"
DEFAULT_TIMEOUT_S: Final = 1.5
"""Wait for a reply from one address, seconds."""
MAX_ADDRESSES_PER_QUERY: Final = 2
"""Addresses tried per query; bounds a query to 2 x DEFAULT_TIMEOUT_S."""


class SntpError(RuntimeError):
    """Raised for a missing, invalid or untrustworthy reply."""


class NtpSample(NamedTuple):
    """One validated exchange, referred to the monotonic counter.

    Attributes:
        server: Host name queried.
        mono_ns: Monotonic counter at reception (t4).
        tai_ns: TAI at t4 (ns since 1970-01-01T00:00:00 TAI).
        error_ns: Error bound (root distance).
        delay_ns: Round-trip delay.
        stratum: Server stratum (1 to 15).
        leap_indicator: NTP leap indicator (0 to 2).
        root_ns: Server's own contribution to the bound: root_delay / 2 + root_dispersion.
        root_delay_ns: Root delay announced by the server (diagnosis).
        address: IP address that sent this reply ("" if unknown).
    """

    server: str
    mono_ns: int
    tai_ns: int
    error_ns: int
    delay_ns: int
    stratum: int
    leap_indicator: int
    root_ns: int = 0
    root_delay_ns: int = 0
    address: str = ""

    @property
    def offset_ns(self) -> int:
        """TAI minus monotonic counter, ns."""
        return self.tai_ns - self.mono_ns


Exchange = Callable[[str, bytes, float], tuple[bytes, int, int]]
"""Send a request to a host and return (reply, t1_mono_ns, t4_mono_ns)."""


def build_request(nonce: bytes) -> bytes:
    """Return a client request whose transmit timestamp is the 8-byte ``nonce``."""
    if len(nonce) != 8:
        raise ValueError("nonce must be 8 bytes")
    return bytes([_REQUEST_FIRST_BYTE]) + bytes(39) + nonce


def ntp_timestamp_to_posix_ns(timestamp: int) -> int:
    """Convert a 64-bit NTP timestamp to POSIX nanoseconds (86 400 s per day)."""
    seconds, fraction = divmod(timestamp, 1 << 32)
    if seconds < _ERA_PIVOT_S:
        seconds += _ERA_S
    return (seconds - NTP_UNIX_EPOCH_OFFSET_S) * NS_PER_S + (fraction * NS_PER_S >> 32)


def _short_to_ns(value: int) -> int:
    """Convert an unsigned 16.16 fixed-point NTP short value to ns."""
    return value * NS_PER_S >> 16


def parse_reply(server: str, reply: bytes, nonce: bytes, t1_ns: int, t4_ns: int) -> NtpSample:
    """Validate a server reply and return the sample.

    Raises:
        SntpError: If the reply is malformed, not from a synchronised server,
            not an answer to this request, or inconsistent.
    """
    if len(reply) < PACKET_SIZE:
        raise SntpError(f"{server}: short reply ({len(reply)} bytes)")
    (first, stratum, _poll, _precision, root_delay, root_dispersion, ref_id, _ref, origin,
     receive, transmit) = struct.unpack(_FORMAT, reply[:PACKET_SIZE])  # fmt: skip
    leap, version, mode = first >> 6, (first >> 3) & 0x7, first & 0x7
    if mode != _SERVER_MODE or version not in (3, 4):
        raise SntpError(f"{server}: not a server reply (mode {mode}, version {version})")
    if stratum == 0:
        raise SntpError(f"{server}: kiss-o'-death {ref_id!r}")
    if stratum > _MAX_STRATUM or leap == _LEAP_ALARM:
        raise SntpError(f"{server}: server not synchronised")
    if origin.to_bytes(8, "big") != nonce:
        raise SntpError(f"{server}: reply does not match the request")
    if receive == 0 or transmit == 0 or t4_ns < t1_ns:
        raise SntpError(f"{server}: invalid timestamps")
    t2 = ntp_timestamp_to_posix_ns(receive)
    t3 = ntp_timestamp_to_posix_ns(transmit)
    delay = max(0, (t4_ns - t1_ns) - (t3 - t2))
    utc = utc_from_posix_ns(t3 + delay // 2)
    root_delay_ns = _short_to_ns(root_delay)
    root = root_delay_ns // 2 + _short_to_ns(root_dispersion)
    error = delay // 2 + root
    return NtpSample(
        server, t4_ns, utc_to_tai_ns(utc), error, delay, stratum, leap, root, root_delay_ns
    )


def _addresses(server: str) -> list[tuple[int, int, int, tuple[object, ...]]]:
    """Resolve ``server``; IPv4 addresses first (IPv6 is often announced but not routed)."""
    infos = socket.getaddrinfo(server, NTP_PORT, type=socket.SOCK_DGRAM)
    ordered = sorted(infos, key=lambda info: info[0] != socket.AF_INET)
    return [(family, kind, proto, address) for family, kind, proto, _, address in ordered]


_Address = tuple[int, int, int, tuple[object, ...]]
_preferred: dict[str, _Address] = {}
_preferred_lock = threading.Lock()
_answered = threading.local()
"""Address that answered the last exchange of the current thread (read by ``query``)."""


def network_of(address: str | None) -> str | None:
    """Return the network (IPv4 /24, IPv6 /48) of ``address``, or None if unknown."""
    if not address:
        return None
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    prefix = 24 if ip.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))


def spread_addresses(
    servers: Sequence[str],
    resolve: Callable[[str], list[_Address]] = _addresses,
) -> None:
    """Make each server start with an address on a network not yet used by another.

    Pool names often resolve to the same machines (the pool includes
    Cloudflare); without this, every name may pick the same first address and
    the synchronisation ends with a single independent source (D-048). Names
    are resolved in parallel; addresses are assigned greedily in list order.
    A name that cannot be resolved is skipped (``udp_exchange`` reports it).
    """

    def resolved(server: str) -> list[_Address]:
        try:
            return resolve(server)
        except OSError:
            return []

    with ThreadPoolExecutor(max_workers=max(1, len(servers))) as pool:
        candidates = list(pool.map(resolved, servers))
    used: set[str] = set()
    for server, addresses in zip(servers, candidates, strict=True):
        if not addresses:
            continue
        fresh = [a for a in addresses if network_of(str(a[3][0])) not in used]
        chosen = (fresh or addresses)[0]
        used.add(network_of(str(chosen[3][0])) or f"host:{server}")
        with _preferred_lock:
            _preferred[server] = chosen


def _exchange_address(
    candidate: _Address, request: bytes, timeout_s: float
) -> tuple[bytes, int, int]:
    """Send ``request`` to one resolved address; return (reply, t1, t4).

    Raises:
        OSError: On network failure or timeout.
    """
    family, kind, proto, address = candidate
    with socket.socket(family, kind, proto) as sock:
        sock.settimeout(timeout_s)
        t1 = monotonic_ns()
        sock.sendto(request, address)
        reply, _ = sock.recvfrom(1024)
        t4 = monotonic_ns()
    return reply, t1, t4


def udp_exchange(server: str, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
    """Send ``request`` to ``server`` over UDP; stamp with the monotonic counter.

    Name resolution happens before t1 so that it does not count in the delay.
    The address that answered last for this server is tried first, then the
    other resolved addresses (IPv4 first), at most MAX_ADDRESSES_PER_QUERY.

    Raises:
        OSError: On resolution failure, or when no address answers.
    """
    with _preferred_lock:
        preferred = _preferred.get(server)
    candidates = ([preferred] if preferred else []) + [
        candidate for candidate in _addresses(server) if candidate != preferred
    ]
    last_error: OSError = OSError(f"{server}: no address")
    for candidate in candidates[:MAX_ADDRESSES_PER_QUERY]:
        try:
            result = _exchange_address(candidate, request, timeout_s)
        except OSError as error:
            last_error = error
            continue
        with _preferred_lock:
            _preferred[server] = candidate
        _answered.address = str(candidate[3][0])
        return result
    raise last_error


class ProbeResult(NamedTuple):
    """Result of probing one resolved address of a server (diagnosis only).

    Attributes:
        server: Host name (or literal IP address) probed.
        address: Resolved IP address ("" if resolution failed).
        sample: Best valid sample (None if no valid reply).
        error: Last failure (None if every attempt succeeded).
        replies: Number of valid replies.
        attempts: Number of requests sent.
    """

    server: str
    address: str
    sample: NtpSample | None
    error: str | None
    replies: int = 0
    attempts: int = 1


PROBE_TIMEOUT_S: Final = 3.0
PROBE_ATTEMPTS: Final = 3
"""Requests per address: separates packet loss (some replies) from blocking (none)."""


def probe(
    server: str,
    timeout_s: float = PROBE_TIMEOUT_S,
    exchange: Callable[[_Address, bytes, float], tuple[bytes, int, int]] = _exchange_address,
    attempts: int = PROBE_ATTEMPTS,
) -> list[ProbeResult]:
    """Query every resolved address of ``server`` ``attempts`` times (diagnosis only)."""
    try:
        candidates = _addresses(server)
    except OSError as error:
        return [ProbeResult(server, "", None, f"{server}: {error}", 0, 0)]
    results = []
    for candidate in candidates:
        samples: list[NtpSample] = []
        last_error: str | None = None
        for _ in range(attempts):
            nonce = os.urandom(8)
            try:
                reply, t1, t4 = exchange(candidate, build_request(nonce), timeout_s)
                samples.append(parse_reply(server, reply, nonce, t1, t4))
            except (OSError, SntpError) as error:
                last_error = f"{server}: {error}"
        best = min(samples, key=lambda s: s.error_ns) if samples else None
        results.append(
            ProbeResult(server, str(candidate[3][0]), best, last_error, len(samples), attempts)
        )
    return results


def query(
    server: str,
    exchange: Exchange = udp_exchange,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    nonce: bytes | None = None,
) -> NtpSample:
    """Query one server once.

    Raises:
        SntpError: If the exchange fails or the reply is rejected.
    """
    nonce = os.urandom(8) if nonce is None else nonce
    _answered.address = ""
    try:
        reply, t1, t4 = exchange(server, build_request(nonce), timeout_s)
    except OSError as error:
        raise SntpError(f"{server}: {error}") from error
    sample = parse_reply(server, reply, nonce, t1, t4)
    return sample._replace(address=_answered.address)


MAX_DELAY_NS: Final = 2 * NS_PER_S
"""Replies with a round trip above 2 s are rejected by ``best_sample``."""


def best_sample(samples: list[NtpSample]) -> NtpSample:
    """Return the sample with the smallest error bound (RFC 5905 clock filter, simplified).

    Raises:
        SntpError: If no sample has a delay below MAX_DELAY_NS.
    """
    usable = [s for s in samples if s.delay_ns <= MAX_DELAY_NS]
    if not usable:
        raise SntpError("no usable sample")
    return min(usable, key=lambda s: s.error_ns)
