"""Tests of celestia.timesource.sntp (RFC 5905 client mode, fake server)."""

import socket
import threading

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import tai_ns_to_utc, utc_from_calendar, utc_to_tai_ns
from celestia.timesource import sntp
from celestia.timesource.sntp import (
    SntpError,
    best_sample,
    build_request,
    ntp_timestamp_to_posix_ns,
    parse_reply,
    query,
)
from tests.fake_ntp import FakeNetwork, posix_ns_to_ntp, reply

NONCE = bytes(range(1, 9))
POSIX_2026 = 1_791_504_000 * NS_PER_S  # 2026-10-09T00:00:00Z
UTC_2026 = utc_from_calendar(2026, 10, 9, 0, 0, 0)


def test_request_layout() -> None:
    request = build_request(NONCE)
    assert len(request) == 48
    assert request[0] == 0x23  # LI 0, VN 4, mode 3
    assert request[40:] == NONCE
    with pytest.raises(ValueError, match="8 bytes"):
        build_request(b"short")


@pytest.mark.parametrize(
    "posix_ns",
    [POSIX_2026, POSIX_2026 + 123_456_789, 2_085_978_496 * NS_PER_S + 5, 4_000_000_000 * NS_PER_S],
)
def test_timestamp_round_trip_across_era(posix_ns: int) -> None:
    # 2_085_978_496 s = 2036-02-07T06:28:16Z, start of NTP era 1.
    assert abs(ntp_timestamp_to_posix_ns(posix_ns_to_ntp(posix_ns)) - posix_ns) <= 1


def test_parse_reply_symmetric_path() -> None:
    t1, latency, processing = 5 * NS_PER_S, 20_000_000, 100_000
    t2 = POSIX_2026 + latency
    reply_bytes = reply(build_request(NONCE), t2, t2 + processing, root_delay_s=0.01,
                        root_dispersion_s=0.002)  # fmt: skip
    t4 = t1 + 2 * latency + processing
    sample = parse_reply("s", reply_bytes, NONCE, t1, t4)
    assert sample.delay_ns == pytest.approx(2 * latency, abs=2)
    expected_tai = utc_to_tai_ns(UTC_2026) + 2 * latency + processing
    assert sample.tai_ns == pytest.approx(expected_tai, abs=2)
    assert tai_ns_to_utc(sample.tai_ns).days == UTC_2026.days
    # 16.16 fixed point: resolution 15.3 µs per field.
    assert sample.error_ns == pytest.approx(latency + 5_000_000 + 2_000_000, abs=20_000)
    assert sample.mono_ns == t4
    assert sample.offset_ns == sample.tai_ns - t4


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"mode": 3}, "not a server reply"),
        ({"version": 2}, "not a server reply"),
        ({"stratum": 0}, "kiss-o'-death"),
        ({"stratum": 16}, "not synchronised"),
        ({"leap": 3}, "not synchronised"),
        ({"echo": False}, "does not match"),
    ],
)
def test_rejections(changes: dict[str, int], message: str) -> None:
    reply_bytes = reply(build_request(NONCE), POSIX_2026, POSIX_2026, **changes)  # type: ignore[arg-type]
    with pytest.raises(SntpError, match=message):
        parse_reply("s", reply_bytes, NONCE, 0, 1_000)


def test_rejects_short_and_inconsistent() -> None:
    with pytest.raises(SntpError, match="short reply"):
        parse_reply("s", b"\x24" * 20, NONCE, 0, 1)
    good = reply(build_request(NONCE), POSIX_2026, POSIX_2026)
    with pytest.raises(SntpError, match="invalid timestamps"):
        parse_reply("s", good, NONCE, 10, 5)


def test_query_uses_exchange_and_wraps_errors() -> None:
    network = FakeNetwork(POSIX_2026)
    sample = query("a", network.exchange)
    assert sample.server == "a"
    assert sample.delay_ns == 2 * network.latency_ns
    network.failing.add("b")
    with pytest.raises(SntpError, match="timed out"):
        query("b", network.exchange)


def test_best_sample() -> None:
    network = FakeNetwork(POSIX_2026)
    samples = [query("a", network.exchange) for _ in range(3)]
    worse = samples[0]._replace(error_ns=samples[0].error_ns + 1)
    assert best_sample([worse, samples[1]]) == samples[1]
    too_slow = samples[0]._replace(delay_ns=sntp.MAX_DELAY_NS + 1)
    with pytest.raises(SntpError, match="no usable"):
        best_sample([too_slow])


def test_udp_exchange_with_local_server() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]

    def serve() -> None:
        request, address = server.recvfrom(1024)
        server.sendto(reply(request, POSIX_2026, POSIX_2026 + 1000), address)

    thread = threading.Thread(target=serve)
    thread.start()
    original = sntp.NTP_PORT
    try:
        sntp.NTP_PORT = port  # type: ignore[misc]
        sample = query("127.0.0.1", timeout_s=2.0)
    finally:
        sntp.NTP_PORT = original  # type: ignore[misc]
        thread.join(5)
        server.close()
    assert sample.server == "127.0.0.1"
    assert sample.delay_ns >= 0
    assert sample.stratum == 2


def test_udp_exchange_falls_back_to_next_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sntp, "_preferred", {})
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]
    dead = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dead.bind(("127.0.0.1", 0))  # bound but never answers
    dead_port = dead.getsockname()[1]

    def fake_addresses(_: str) -> list[tuple[int, int, int, tuple[object, ...]]]:
        return [
            (socket.AF_INET, socket.SOCK_DGRAM, 0, ("127.0.0.1", dead_port)),
            (socket.AF_INET, socket.SOCK_DGRAM, 0, ("127.0.0.1", port)),
        ]

    def serve() -> None:
        request, address = server.recvfrom(1024)
        server.sendto(reply(request, POSIX_2026, POSIX_2026), address)

    monkeypatch.setattr(sntp, "_addresses", fake_addresses)
    thread = threading.Thread(target=serve)
    thread.start()
    try:
        sample = query("two-addresses", timeout_s=0.3)
    finally:
        thread.join(5)
        server.close()
        dead.close()
    assert sample.stratum == 2
    assert sample.address == "127.0.0.1"


def test_udp_exchange_raises_last_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sntp, "_addresses", lambda _: [])
    with pytest.raises(SntpError, match="no address"):
        query("nowhere", timeout_s=0.1)


def test_addresses_ipv4_first(monkeypatch: pytest.MonkeyPatch) -> None:
    infos = [
        (socket.AF_INET6, socket.SOCK_DGRAM, 17, "", ("::1", 123, 0, 0)),
        (socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("127.0.0.1", 123)),
    ]
    monkeypatch.setattr("socket.getaddrinfo", lambda *args, **kwargs: infos)
    assert [family for family, *_ in sntp._addresses("x")] == [socket.AF_INET, socket.AF_INET6]


def test_preferred_address_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    port = server.getsockname()[1]
    dead = [socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(2)]
    for sock in dead:
        sock.bind(("127.0.0.1", 0))
    good = (socket.AF_INET, socket.SOCK_DGRAM, 0, ("127.0.0.1", port))
    bad = [(socket.AF_INET, socket.SOCK_DGRAM, 0, ("127.0.0.1", s.getsockname()[1])) for s in dead]
    monkeypatch.setattr(sntp, "_addresses", lambda _: [*bad, good])
    monkeypatch.setattr(sntp, "_preferred", {})
    try:
        # Two dead addresses first: the third (good) one is beyond the limit.
        with pytest.raises(SntpError):
            query("limited", timeout_s=0.2)
        sntp._preferred["limited"] = good

        def serve() -> None:
            request, address = server.recvfrom(1024)
            server.sendto(reply(request, POSIX_2026, POSIX_2026), address)

        thread = threading.Thread(target=serve)
        thread.start()
        sample = query("limited", timeout_s=0.5)  # preferred address tried first
        thread.join(5)
        assert sample.stratum == 2
    finally:
        server.close()
        for sock in dead:
            sock.close()


def test_probe_every_address(monkeypatch: pytest.MonkeyPatch) -> None:
    addresses = [
        (socket.AF_INET, socket.SOCK_DGRAM, 0, ("192.0.2.1", 123)),
        (socket.AF_INET, socket.SOCK_DGRAM, 0, ("192.0.2.2", 123)),
    ]
    monkeypatch.setattr(sntp, "_addresses", lambda _: addresses)

    calls = {"second": 0}

    def exchange(candidate: object, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
        if candidate == addresses[0]:
            raise TimeoutError("timed out")
        calls["second"] += 1
        if calls["second"] == 2:
            raise TimeoutError("timed out")
        return (
            reply(request, POSIX_2026, POSIX_2026, root_delay_s=0.1, root_dispersion_s=0.05),
            0,
            40_000_000,
        )

    results = sntp.probe("x", exchange=exchange)
    assert [r.address for r in results] == ["192.0.2.1", "192.0.2.2"]
    assert results[0].sample is None
    assert results[0].error == "x: timed out"
    assert (results[0].replies, results[0].attempts) == (0, sntp.PROBE_ATTEMPTS)
    assert (results[1].replies, results[1].attempts) == (2, 3)
    sample = results[1].sample
    assert sample is not None
    assert sample.root_delay_ns == pytest.approx(100_000_000, abs=20_000)
    assert sample.root_ns == pytest.approx(50_000_000 + 50_000_000, abs=40_000)
    assert sample.error_ns == sample.root_ns + sample.delay_ns // 2


def test_probe_resolution_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_: str) -> list[object]:
        raise socket.gaierror("Name or service not known")

    monkeypatch.setattr(sntp, "_addresses", fail)
    results = sntp.probe("nowhere")
    assert results[0].address == ""
    assert results[0].attempts == 0
    assert "Name or service not known" in (results[0].error or "")


def test_sample_address_is_that_of_its_own_reply() -> None:
    """Regression (2026-10-09): the address must come from the reply, not a later one."""

    def exchange(server: str, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
        sntp._answered.address = "198.51.100.1"
        return reply(request, POSIX_2026, POSIX_2026), 0, 1_000_000

    def silent(server: str, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
        return reply(request, POSIX_2026, POSIX_2026), 0, 1_000_000

    assert query("x", exchange).address == "198.51.100.1"
    assert query("x", silent).address == ""


def test_spread_addresses_prefers_unused_networks(monkeypatch: pytest.MonkeyPatch) -> None:
    def address(ip: str) -> tuple[int, int, int, tuple[object, ...]]:
        return (socket.AF_INET, socket.SOCK_DGRAM, 0, (ip, 123))

    cloudflare = [address("162.159.200.1"), address("162.159.200.123")]
    pool = [address("162.159.200.123"), address("196.192.32.7"), address("41.204.120.137")]
    table = {"cf": cloudflare, "p0": pool, "p1": pool, "p2": pool, "p3": pool}

    def resolve(server: str) -> list[tuple[int, int, int, tuple[object, ...]]]:
        if server == "dead":
            raise OSError("no name")
        return table[server]

    monkeypatch.setattr(sntp, "_preferred", {})
    sntp.spread_addresses(("cf", "p0", "dead", "p1", "p2", "p3"), resolve)
    chosen = {server: str(entry[3][0]) for server, entry in sntp._preferred.items()}
    assert chosen == {
        "cf": "162.159.200.1",
        "p0": "196.192.32.7",
        "p1": "41.204.120.137",
        "p2": "162.159.200.123",
        "p3": "162.159.200.123",
    }
