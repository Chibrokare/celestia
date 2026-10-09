"""Synchronisation against several NTP servers (D-005, D-039, D-040; Q-006).

Each server is queried SAMPLES_PER_SERVER times; its best sample (smallest
error bound) is kept. The best samples are combined:

1. offset of each server: TAI minus monotonic counter at reception;
2. reference: median of the offsets;
3. a server is accepted if its offset lies within its own error bound plus
   that of the median server; others are rejected as false tickers;
4. result: median of the accepted offsets; error bound: the largest
   ``|offset_k - result| + error_k`` over accepted servers (conservative),
   where error_k also covers the drift of the monotonic counter between the
   sample and the reference point (ASSUMED_MONO_DRIFT_PPM).

Servers (Q-006, D-040): fixed list, no leap-smearing servers (Google, Amazon
and Meta smear leap seconds and are excluded).
"""

import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Final, NamedTuple

from celestia.timesource.constants import ASSUMED_MONO_DRIFT_PPM
from celestia.timesource.sntp import (
    DEFAULT_TIMEOUT_S,
    MAX_ADDRESSES_PER_QUERY,
    Exchange,
    NtpSample,
    SntpError,
    answering_address,
    best_sample,
    query,
    udp_exchange,
)

DEFAULT_SERVERS: Final = (
    "0.fr.pool.ntp.org",
    "0.europe.pool.ntp.org",
    "0.africa.pool.ntp.org",
    "time.cloudflare.com",
    "ntp.obspm.fr",
)
"""Q-006. ntp.obspm.fr (LNE-OP, Observatoire de Paris) asks to be told about regular use."""

SAMPLES_PER_SERVER: Final = 4
SAMPLE_SPACING_S: Final = 2.0
"""Pause between two requests to the same server (courtesy towards public servers)."""
SERVER_DEADLINE_S: Final = 10.0
"""No new request to a server is started after this time; a synchronisation
therefore lasts at most SERVER_DEADLINE_S + one query (MAX_SYNC_DURATION_S)."""
MAX_SYNC_DURATION_S: Final = SERVER_DEADLINE_S + MAX_ADDRESSES_PER_QUERY * DEFAULT_TIMEOUT_S


class ServerReport(NamedTuple):
    """Outcome for one server, for diagnosis.

    Attributes:
        server: Host name.
        accepted: True if the server's sample was used.
        delay_ns: Round-trip delay of the best sample (None on failure).
        error_ns: Error bound of the best sample (None on failure).
        deviation_ns: Offset of the server minus the combined result (None on failure).
        reason: Why the server was not used (None if accepted).
        stratum: Server stratum (None on failure).
        root_ns: Server's own share of the bound (None on failure).
        address: IP address that answered (None if unknown).
    """

    server: str
    accepted: bool
    delay_ns: int | None
    error_ns: int | None
    deviation_ns: int | None
    reason: str | None
    stratum: int | None = None
    root_ns: int | None = None
    address: str | None = None


class Synchronisation(NamedTuple):
    """Combined result of one synchronisation.

    Attributes:
        mono_ns: Monotonic counter of the reference point.
        tai_ns: TAI at ``mono_ns``.
        error_ns: Error bound at the reference point.
        accepted: Servers whose sample was used.
        rejected: Servers that failed or were rejected, with the reason.
        reports: One report per server queried, in query order.
    """

    mono_ns: int
    tai_ns: int
    error_ns: int
    accepted: tuple[str, ...]
    rejected: tuple[tuple[str, str], ...]
    reports: tuple[ServerReport, ...] = ()


class SynchronisationError(RuntimeError):
    """Raised when no server gives a usable sample; ``reports`` explains each server."""

    def __init__(self, message: str, reports: tuple[ServerReport, ...] = ()) -> None:
        """Keep the per-server reports with the message."""
        super().__init__(message)
        self.reports = reports


def _median(values: list[int]) -> int:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) // 2


def combine(samples: Sequence[NtpSample]) -> tuple[int, int, list[NtpSample], list[NtpSample]]:
    """Return (offset_ns, error_ns, accepted, rejected) for one best sample per server.

    Raises:
        SynchronisationError: If ``samples`` is empty.
    """
    if not samples:
        raise SynchronisationError("no sample")
    median = _median([s.offset_ns for s in samples])
    reference = min(samples, key=lambda s: abs(s.offset_ns - median))
    accepted = [s for s in samples if abs(s.offset_ns - median) <= s.error_ns + reference.error_ns]
    rejected = [s for s in samples if s not in accepted]
    offset = _median([s.offset_ns for s in accepted])
    error = max(abs(s.offset_ns - offset) + s.error_ns for s in accepted)
    return offset, error, accepted, rejected


class Pacing(NamedTuple):
    """How each server is sampled (injectable for tests)."""

    samples: int = SAMPLES_PER_SERVER
    spacing_s: float = SAMPLE_SPACING_S
    sleep: Callable[[float], None] = time.sleep
    monotonic: Callable[[], float] = time.perf_counter


def _server_best(server: str, exchange: Exchange, pacing: Pacing, deadline: float) -> NtpSample:
    collected: list[NtpSample] = []
    errors: list[str] = []
    for index in range(pacing.samples):
        if index:
            if pacing.monotonic() + pacing.spacing_s > deadline:
                break
            pacing.sleep(pacing.spacing_s)
        try:
            collected.append(query(server, exchange))
        except SntpError as error:
            errors.append(str(error))
    if not collected:
        raise SntpError(errors[-1] if errors else f"{server}: no reply")
    return best_sample(collected)


def synchronise(
    servers: Sequence[str] = DEFAULT_SERVERS,
    exchange: Exchange = udp_exchange,
    pacing: Pacing | None = None,
) -> Synchronisation:
    """Query all servers in parallel and combine their best samples.

    Lasts at most about MAX_SYNC_DURATION_S: no new request is started after
    SERVER_DEADLINE_S.

    Raises:
        SynchronisationError: If no server gives a usable sample.
    """
    pacing = Pacing() if pacing is None else pacing
    deadline = pacing.monotonic() + SERVER_DEADLINE_S
    best: list[NtpSample] = []
    failures: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, len(servers))) as pool:
        futures = {
            server: pool.submit(_server_best, server, exchange, pacing, deadline)
            for server in servers
        }
        for server, future in futures.items():
            try:
                best.append(future.result())
            except SntpError as error:
                failures.append((server, str(error)))
    if not best:
        failed_reports = tuple(
            ServerReport(server, False, None, None, None, reason) for server, reason in failures
        )
        raise SynchronisationError(
            "; ".join(reason for _, reason in failures) or "no server", failed_reports
        )
    reference_mono = max(s.mono_ns for s in best)
    aged = [
        s._replace(
            error_ns=s.error_ns + (reference_mono - s.mono_ns) * ASSUMED_MONO_DRIFT_PPM // 10**6
        )
        for s in best
    ]
    offset, error_ns, accepted, rejected = combine(aged)
    by_server = {s.server: s for s in aged}
    failed = dict(failures)
    reports = []
    for server in servers:
        sample = by_server.get(server)
        if sample is None:
            reports.append(ServerReport(server, False, None, None, None, failed.get(server)))
        else:
            used = sample in accepted
            reports.append(
                ServerReport(
                    server,
                    used,
                    sample.delay_ns,
                    sample.error_ns,
                    sample.offset_ns - offset,
                    None if used else "false ticker",
                    sample.stratum,
                    sample.root_ns,
                    answering_address(server),
                )
            )
    return Synchronisation(
        reference_mono,
        reference_mono + offset,
        error_ns,
        tuple(s.server for s in accepted),
        tuple(failures) + tuple((s.server, "false ticker") for s in rejected),
        tuple(reports),
    )
