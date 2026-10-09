"""Tests of celestia.timesource.ntp (combination of several servers)."""

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_posix_ns, utc_to_tai_ns
from celestia.timesource import ntp, sntp
from celestia.timesource.constants import ASSUMED_MONO_DRIFT_PPM
from celestia.timesource.ntp import (
    DEFAULT_SERVERS,
    Pacing,
    SynchronisationError,
    combine,
    synchronise,
)
from tests.fake_ntp import FakeNetwork

POSIX_2026 = 1_791_504_000 * NS_PER_S
SERVERS = ("a", "b", "c", "d")


def _no_sleep(_: float) -> None:
    pass


def _true_tai(network: FakeNetwork, mono_ns: int) -> int:
    return utc_to_tai_ns(utc_from_posix_ns(network.posix_at_mono0_ns + mono_ns))


def test_default_servers_exclude_smearing() -> None:
    assert len(DEFAULT_SERVERS) == 9
    assert DEFAULT_SERVERS[0] == "time.cloudflare.com"
    assert len(set(DEFAULT_SERVERS)) == len(DEFAULT_SERVERS)
    assert not any(
        name in server for server in DEFAULT_SERVERS for name in ("google", "aws", "facebook")
    )


def test_agreeing_servers() -> None:
    network = FakeNetwork(POSIX_2026)
    result = synchronise(SERVERS, network.exchange, Pacing(2, 0.0, _no_sleep))
    assert set(result.accepted) == set(SERVERS)
    assert result.rejected == ()
    assert result.tai_ns == pytest.approx(_true_tai(network, result.mono_ns), abs=2)
    assert result.error_ns >= network.latency_ns


def test_false_ticker_rejected() -> None:
    network = FakeNetwork(POSIX_2026, offsets_ns={"d": 5 * NS_PER_S})
    result = synchronise(SERVERS, network.exchange, Pacing(1, 0.0, _no_sleep))
    assert "d" not in result.accepted
    assert ("d", "false ticker") in result.rejected
    assert abs(result.tai_ns - _true_tai(network, result.mono_ns)) <= result.error_ns


def test_failures_reported_and_tolerated() -> None:
    network = FakeNetwork(POSIX_2026, failing={"a", "b"})
    result = synchronise(SERVERS, network.exchange, Pacing(2, 0.0, _no_sleep))
    assert set(result.accepted) == {"c", "d"}
    assert {server for server, _ in result.rejected} == {"a", "b"}


def test_all_failing() -> None:
    network = FakeNetwork(POSIX_2026, failing=set(SERVERS))
    with pytest.raises(SynchronisationError, match="timed out") as raised:
        synchronise(SERVERS, network.exchange, Pacing(1, 0.0, _no_sleep))
    assert [r.server for r in raised.value.reports] == list(SERVERS)
    assert not any(r.accepted for r in raised.value.reports)
    with pytest.raises(SynchronisationError, match="no sample"):
        combine([])


def test_sample_spacing_and_drift_ageing() -> None:
    pauses: list[float] = []
    network = FakeNetwork(POSIX_2026)
    result = synchronise(("a",), network.exchange, Pacing(3, 2.0, pauses.append))
    assert pauses == [2.0, 2.0]
    assert network.calls == 3
    # The best sample is the most recent here (equal errors): no ageing.
    assert result.error_ns == 2 * network.latency_ns // 2 + 0
    assert ASSUMED_MONO_DRIFT_PPM > 0


def test_offset_error_bound_contains_truth_with_asymmetry() -> None:
    # Asymmetric server error of 3 ms is inside the 10 ms half-delay bound.
    network = FakeNetwork(POSIX_2026, offsets_ns={"a": 3_000_000, "b": -3_000_000})
    result = synchronise(("a", "b", "c"), network.exchange, Pacing(1, 0.0, _no_sleep))
    assert abs(result.tai_ns - _true_tai(network, result.mono_ns)) <= result.error_ns


def test_reports_cover_every_server() -> None:
    network = FakeNetwork(POSIX_2026, offsets_ns={"d": 5 * NS_PER_S}, failing={"b"})
    result = synchronise(SERVERS, network.exchange, Pacing(1, 0.0, _no_sleep))
    reports = {r.server: r for r in result.reports}
    assert [r.server for r in result.reports] == list(SERVERS)
    assert reports["a"].accepted
    assert reports["a"].reason is None
    assert reports["a"].delay_ns == 2 * network.latency_ns
    assert not reports["b"].accepted
    assert reports["b"].delay_ns is None
    assert reports["b"].reason is not None
    assert "timed out" in reports["b"].reason
    assert not reports["d"].accepted
    assert reports["d"].reason == "false ticker"
    assert reports["d"].deviation_ns is not None
    assert reports["d"].deviation_ns > 4 * NS_PER_S


def test_deadline_stops_sampling() -> None:
    now = [0.0]

    def fake_sleep(seconds: float) -> None:
        now[0] += seconds

    network = FakeNetwork(POSIX_2026)
    result = synchronise(
        ("a",),
        network.exchange,
        Pacing(10, 4.0, fake_sleep, lambda: now[0]),
    )
    # Deadline 10 s, spacing 4 s: requests at 0, 4 and 8 s only.
    assert network.calls == 3
    assert result.accepted == ("a",)


def test_max_duration_constant() -> None:
    assert (
        pytest.approx(ntp.SERVER_DEADLINE_S + sntp.MAX_ADDRESSES_PER_QUERY * sntp.DEFAULT_TIMEOUT_S)
        == ntp.MAX_SYNC_DURATION_S
    )


def test_network_of() -> None:
    assert sntp.network_of("162.159.200.123") == "162.159.200.0/24"
    assert sntp.network_of("2606:4700:f1::123") == "2606:4700:f1::/48"
    assert sntp.network_of(None) is None
    assert sntp.network_of("") is None
    assert sntp.network_of("not-an-ip") is None


def test_same_network_counts_once() -> None:
    addresses = {"a": "162.159.200.1", "b": "162.159.200.123", "c": "196.192.32.7", "d": ""}
    network = FakeNetwork(POSIX_2026)

    def exchange(server: str, request: bytes, timeout_s: float) -> tuple[bytes, int, int]:
        result = network.exchange(server, request, timeout_s)
        sntp._answered.address = addresses[server]
        return result

    result = synchronise(SERVERS, exchange, Pacing(1, 0.0, _no_sleep))
    assert set(result.accepted) == {"a", "c", "d"}
    assert ("b", "duplicate of a (same network)") in result.rejected
    report = next(r for r in result.reports if r.server == "b")
    assert not report.accepted
    assert report.address == "162.159.200.123"
    assert report.reason == "duplicate of a (same network)"
    assert report.deviation_ns is not None


def test_udp_synchronisation_spreads_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(ntp, "spread_addresses", lambda servers: calls.append(tuple(servers)))

    def no_address(_: str) -> list[object]:
        raise OSError("no address")

    monkeypatch.setattr(sntp, "_addresses", no_address)
    with pytest.raises(SynchronisationError):
        synchronise(("x",), sntp.udp_exchange, Pacing(1, 0.0, _no_sleep))
    assert calls == [("x",)]
