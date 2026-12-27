"""Tests of celestia.timesource.gps (NMEA parsing, burst timing, combination, fallback)."""

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import UtcTime, utc_from_calendar, utc_to_tai_ns
from celestia.timesource import gps
from celestia.timesource.gps import (
    GPS_LATENCY_MAX_NS,
    MIN_FIXES,
    POSITION_NO_DATA,
    POSITION_NO_FIX,
    POSITION_NO_RECEIVER,
    READ_RESOLUTION_NS,
    GpsFix,
    GpsPosition,
    PositionError,
    SerialPort,
    checksum_ok,
    combine_fixes,
    gps_port,
    parse_rmc,
    parse_rmc_position,
    read_fixes,
    read_position,
    synchronise_gps,
    with_gps_fallback,
)
from celestia.timesource.ntp import ServerReport, Synchronisation, SynchronisationError
from tests.fake_gps import GGA, MONO0, FakePort, bursts, nmea, rmc, true_tai

FIRST = utc_from_calendar(2026, 10, 10, 4, 0, 0)
LATENCY_NS = 120_000_000


def _clock() -> list[int]:
    return [MONO0 - NS_PER_S // 2]


# --- NMEA ---------------------------------------------------------------------------------------


def test_checksum() -> None:
    # Published example (NMEA 0183 RMC, checksum 6A).
    assert checksum_ok("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A")
    assert not checksum_ok("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6B")
    assert not checksum_ok("GPRMC*00")
    assert not checksum_ok("$*0")
    assert not checksum_ok("$GPRMC,1*ZZ")
    assert not checksum_ok("$GPRMC,123519")


def test_parse_rmc_valid() -> None:
    utc = utc_from_calendar(2026, 10, 10, 4, 5, 6, 250_000_000)
    assert parse_rmc(rmc(utc)) == utc
    assert parse_rmc(rmc(utc, talker="GP")) == utc
    whole = nmea("GPRMC,040506,A,1650.000,S,04955.000,E,0.0,,101026,,,A")
    assert parse_rmc(whole) == utc_from_calendar(2026, 10, 10, 4, 5, 6)


@pytest.mark.parametrize(
    "sentence",
    [
        rmc(FIRST, status="V"),
        GGA,
        rmc(FIRST)[:-1] + "0",
        nmea("GNRMC,0400,A,1650.000,S,04955.000,E,0.0,,101026,,,A"),
        nmea("GNRMC,040000.00,A,1650.000,S,04955.000,E,0.0,,1010,,,A"),
        nmea("GNRMC,04x000.00,A,1650.000,S,04955.000,E,0.0,,101026,,,A"),
        nmea("GNRMC,040000.00,A,1650.000,S,04955.000,E,0.0,,321026,,,A"),
        nmea("GNRMC,040000.00,A,1650.000"),
    ],
)
def test_parse_rmc_rejects(sentence: str) -> None:
    assert parse_rmc(sentence) is None


# --- Bursts -------------------------------------------------------------------------------------


def test_read_fixes_discards_first_burst() -> None:
    clock = _clock()
    port = FakePort(bursts(FIRST, 5, LATENCY_NS), clock)
    fixes, sentences = read_fixes(port, lambda: clock[0])
    assert len(fixes) == MIN_FIXES
    assert sentences == 8  # GGA + RMC of the first four bursts
    assert fixes[0] == GpsFix(
        MONO0 + NS_PER_S + LATENCY_NS, UtcTime(FIRST.days, FIRST.tod_ns + NS_PER_S)
    )


def test_read_fixes_one_fix_per_burst_and_noise() -> None:
    clock = _clock()
    chunks = bursts(FIRST, 4, LATENCY_NS)
    # A duplicated RMC inside the third burst, line noise and a partial line.
    chunks.append((MONO0 + 2 * NS_PER_S + LATENCY_NS + 8_000_000, (rmc(FIRST) + "\r\n").encode()))
    chunks.append((MONO0 + 2 * NS_PER_S + LATENCY_NS + 9_000_000, b"\xff\xfegarbage\r\n$GNG"))
    port = FakePort(chunks, clock)
    fixes, _ = read_fixes(port, lambda: clock[0], wanted=10, duration_ns=6 * NS_PER_S)
    assert [fix.utc.tod_ns - FIRST.tod_ns for fix in fixes] == [
        NS_PER_S,
        2 * NS_PER_S,
        3 * NS_PER_S,
    ]


def test_read_fixes_silent_port() -> None:
    clock = _clock()
    assert read_fixes(FakePort([], clock), lambda: clock[0], duration_ns=NS_PER_S) == ([], 0)


# --- Combination --------------------------------------------------------------------------------


@pytest.mark.parametrize("latency_ns", [0, LATENCY_NS, GPS_LATENCY_MAX_NS])
def test_combine_contains_truth(latency_ns: int) -> None:
    clock = _clock()
    fixes, _ = read_fixes(FakePort(bursts(FIRST, 6, latency_ns), clock), lambda: clock[0])
    mono, tai, error = combine_fixes(fixes)
    assert mono == fixes[-1].mono_ns
    assert abs(tai - true_tai(FIRST, mono)) <= error
    assert error <= (GPS_LATENCY_MAX_NS + READ_RESOLUTION_NS) // 2 + 1_000_000


def test_combine_jitter_narrows_nothing_but_stays_consistent() -> None:
    clock = _clock()
    chunks = bursts(FIRST, 6, LATENCY_NS, jitter=(0, 0, 30_000_000, 0, 10_000_000))
    fixes, _ = read_fixes(FakePort(chunks, clock), lambda: clock[0])
    mono, tai, error = combine_fixes(fixes)
    assert abs(tai - true_tai(FIRST, mono)) <= error + 30_000_000


def test_combine_rejects_inconsistent_and_old_dates() -> None:
    one = GpsFix(MONO0, FIRST)
    skipped = GpsFix(MONO0 + NS_PER_S, UtcTime(FIRST.days, FIRST.tod_ns + 3 * NS_PER_S))
    with pytest.raises(ValueError, match="inconsistent"):
        combine_fixes([one, skipped])
    rollover = utc_from_calendar(2007, 2, 24, 4, 0, 0)  # 1024 weeks earlier
    with pytest.raises(ValueError, match="week rollover"):
        combine_fixes([GpsFix(MONO0, rollover)])


# --- Synchronisation ----------------------------------------------------------------------------


def _opener(ports: dict[str, list[tuple[int, bytes]] | OSError], clock: list[int]):  # type: ignore[no-untyped-def]
    opened: list[FakePort] = []

    def opener(device: str) -> SerialPort:
        content = ports[device]
        if isinstance(content, OSError):
            raise content
        clock[0] = _clock()[0]  # each simulated receiver starts its bursts after the opening
        port = FakePort(content, clock)
        opened.append(port)
        return port

    return opener, opened


def test_synchronise_gps_second_port() -> None:
    clock = _clock()
    ports: dict[str, list[tuple[int, bytes]] | OSError] = {
        "COM1": OSError("busy"),
        "COM2": [],
        "COM3": bursts(FIRST, 5, LATENCY_NS, status="V"),
        "COM4": bursts(FIRST, 5, LATENCY_NS),
    }
    opener, opened = _opener(ports, clock)
    result = synchronise_gps(lambda: list(ports), opener, lambda: clock[0])
    assert result.accepted == ("GPS COM4",)
    assert abs(result.tai_ns - true_tai(FIRST, result.mono_ns)) <= result.error_ns
    assert dict(result.rejected) == {
        "GPS COM1": "cannot open port: busy",
        "GPS COM2": "no NMEA data",
        "GPS COM3": "no valid GPS fix",
    }
    assert result.reports[-1] == ServerReport("GPS COM4", True, 0, result.error_ns, 0, None)
    assert all(port.closed for port in opened)
    assert gps_port(result) == "COM4"


def test_synchronise_gps_failures() -> None:
    with pytest.raises(SynchronisationError, match="no GPS receiver"):
        synchronise_gps(list, lambda device: FakePort([], [0]), lambda: 0)
    clock = _clock()
    opener, _ = _opener({"COM5": []}, clock)
    with pytest.raises(SynchronisationError, match="GPS COM5: no NMEA data") as caught:
        synchronise_gps(lambda: ["COM5"], opener, lambda: clock[0])
    assert caught.value.reports[0].reason == "no NMEA data"


def test_gps_port_of_ntp_result() -> None:
    assert gps_port(Synchronisation(0, 0, 0, ("time.cloudflare.com",), ())) is None
    assert gps_port(Synchronisation(0, 0, 0, (), ())) is None


def test_fallback() -> None:
    ntp_ok = Synchronisation(1, 2, 3, ("ntp",), ())
    gps_ok = Synchronisation(
        4, 5, 6, ("GPS COM3",), (), (ServerReport("GPS COM3", True, 0, 6, 0, None),)
    )
    ntp_report = ServerReport("ntp", False, None, None, None, "ntp: timed out")

    def ntp_bad() -> Synchronisation:
        raise SynchronisationError("ntp: timed out", (ntp_report,))

    def gps_bad() -> Synchronisation:
        raise SynchronisationError("no GPS receiver")

    assert with_gps_fallback(lambda: ntp_ok, gps_bad) == ntp_ok
    merged = with_gps_fallback(ntp_bad, lambda: gps_ok)
    assert merged.accepted == ("GPS COM3",)
    assert merged.reports == (ntp_report, *gps_ok.reports)
    with pytest.raises(SynchronisationError, match="ntp: timed out; no GPS receiver") as caught:
        with_gps_fallback(ntp_bad, gps_bad)
    assert caught.value.reports == (ntp_report,)


def test_module_never_writes_to_the_port() -> None:
    source = gps.__file__
    with open(source, encoding="utf-8") as handle:
        text = handle.read()
    assert ".write(" not in text
    assert utc_to_tai_ns(FIRST) > 0


# --- Position (D-072) ---------------------------------------------------------------------------


def _position_sentence(latitude: str, longitude: str, status: str = "A") -> str:
    return nmea(f"GNRMC,040000.00,{status},{latitude},{longitude},0.0,,101026,,,A")


def _position_port(sentences: list[str], clock: list[int]) -> FakePort:
    chunks = [(MONO0 + k * NS_PER_S, (text + "\r\n").encode()) for k, text in enumerate(sentences)]
    return FakePort(chunks, clock)


def test_parse_rmc_position() -> None:
    # Published example (NMEA 0183 RMC): 48 deg 07.038' N, 11 deg 31.000' E.
    published = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A"
    latitude, longitude = parse_rmc_position(published) or (0.0, 0.0)
    assert latitude == pytest.approx(48 + 7.038 / 60, abs=1e-12)
    assert longitude == pytest.approx(11 + 31.0 / 60, abs=1e-12)
    south_west = parse_rmc_position(_position_sentence("1650.000,S", "04955.000,W"))
    assert south_west is not None
    assert south_west[0] == pytest.approx(-16 - 50 / 60, abs=1e-12)
    assert south_west[1] == pytest.approx(-49 - 55 / 60, abs=1e-12)
    assert parse_rmc_position(_position_sentence("9000.000,N", "18000.000,E")) == (90.0, 180.0)


@pytest.mark.parametrize(
    "sentence",
    [
        _position_sentence("1650.000,S", "04955.000,E", status="V"),
        GGA,
        _position_sentence("1650.000,S", "04955.000,E")[:-1] + "0",
        nmea("GNRMC,040000.00,A,1650.000"),
        _position_sentence(",", ","),
        _position_sentence("1650.000,X", "04955.000,E"),
        _position_sentence("1650.000,S", "04955.000,N"),
        _position_sentence("1660.000,S", "04955.000,E"),
        _position_sentence("9000.001,N", "04955.000,E"),
        _position_sentence("1650.000,S", "18000.001,E"),
        _position_sentence("16x0.000,S", "04955.000,E"),
        _position_sentence("1650.0x0,S", "04955.000,E"),
        _position_sentence("50.000,S", "04955.000,E"),
    ],
)
def test_parse_rmc_position_rejects(sentence: str) -> None:
    assert parse_rmc_position(sentence) is None


def test_read_position_median_of_three() -> None:
    clock = _clock()
    port = _position_port(
        [
            GGA,
            "noise",
            _position_sentence("1650.000,S", "04955.000,E"),
            _position_sentence("1650.006,S", "04955.012,E"),
            _position_sentence("1650.003,S", "04955.006,E"),
            _position_sentence("0000.000,N", "00000.000,E"),  # never read: three are enough
        ],
        clock,
    )
    position = read_position(lambda: ["COM7"], lambda _: port, lambda: clock[0])
    assert isinstance(position, GpsPosition)
    assert position.latitude_deg == pytest.approx(-(16 + 50.003 / 60), abs=1e-12)
    assert position.longitude_deg == pytest.approx(49 + 55.006 / 60, abs=1e-12)
    assert position.port == "COM7"
    assert port.closed


def test_read_position_across_the_antimeridian() -> None:
    clock = _clock()
    port = _position_port(
        [
            _position_sentence("0000.000,N", "17959.999,E"),
            _position_sentence("0000.000,N", "17959.999,W"),
            _position_sentence("0000.000,N", "18000.000,E"),
        ],
        clock,
    )
    position = read_position(lambda: ["COM7"], lambda _: port, lambda: clock[0])
    assert abs(position.longitude_deg) == pytest.approx(180.0)


def test_read_position_failures() -> None:
    def refuse(_: str) -> SerialPort:
        raise OSError("busy")

    with pytest.raises(PositionError) as none:
        read_position(list, refuse, lambda: 0)
    assert none.value.kind == POSITION_NO_RECEIVER

    clock = _clock()
    with pytest.raises(PositionError) as silent:
        read_position(lambda: ["COM1", "COM2"], refuse, lambda: clock[0])
    assert silent.value.kind == POSITION_NO_DATA

    clock = _clock()
    invalid = _position_port([_position_sentence("1650.000,S", "04955.000,E", "V")] * 8, clock)
    with pytest.raises(PositionError) as unfixed:
        read_position(lambda: ["COM1"], lambda _: invalid, lambda: clock[0])
    assert unfixed.value.kind == POSITION_NO_FIX
    assert invalid.closed


@pytest.mark.parametrize(
    "third",
    [("1651.000,S", "04955.000,E"), ("1650.000,S", "04956.000,E")],
)
def test_read_position_rejects_unstable_fix(third: tuple[str, str]) -> None:
    clock = _clock()
    port = _position_port(
        [
            _position_sentence("1650.000,S", "04955.000,E"),
            _position_sentence("1650.000,S", "04955.000,E"),
            _position_sentence(*third),
        ],
        clock,
    )
    with pytest.raises(PositionError) as unstable:
        read_position(lambda: ["COM1"], lambda _: port, lambda: clock[0])
    assert unstable.value.kind == POSITION_NO_FIX


def test_read_position_survives_an_unplugged_receiver() -> None:
    class Unplugged:
        in_waiting = 0
        closed = False

        def read(self, size: int = 1) -> bytes:
            raise OSError("device removed")

        def close(self) -> None:
            self.closed = True

    clock = _clock()
    broken = Unplugged()
    good = _position_port([_position_sentence("1650.000,S", "04955.000,E")] * 3, clock)
    ports: dict[str, SerialPort] = {"COM1": broken, "COM2": good}
    position = read_position(lambda: ["COM1", "COM2"], ports.__getitem__, lambda: clock[0])
    assert position.port == "COM2"
    assert broken.closed
