"""Tests of celestia.timesource.rtc against the simulated module (tests/fake_rtc.py)."""

from pathlib import Path

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.astro.timescales import utc_from_calendar, utc_to_tai_ns
from celestia.timesource import rtc as rtc_module
from celestia.timesource.ntp import Synchronisation
from celestia.timesource.rtc import (
    EVENT_AGING,
    EVENT_INCOMPATIBLE,
    EVENT_REFUSED,
    EVENT_RESTARTED,
    EVENT_SET,
    EVENT_STOPPED,
    FIX_MAX_AGE_NS,
    RETRY_NS,
    CounterLink,
    RtcSource,
    link_from_ping,
    rtc_seconds_of_tai,
    to_host,
    to_module,
)
from celestia.timesource.rtc_calibration import (
    RTC_FILE_NAME,
    deserialise,
    from_record,
    serialise,
)
from celestia.timesource.rtc_protocol import FLAG_EEPROM, FLAG_JUMPER, FLAG_OSF, Pong
from tests.fake_rtc import TIMEOUT_NS, FakeModule, SilentPort

MONO0 = 10**12
TAI0 = utc_to_tai_ns(utc_from_calendar(2026, 12, 26, 12, 0, 0, 250_000_000))
HOUR = 3600 * NS_PER_S
MS = 1_000_000
PORT_ERROR_NS = 400_000
"""Edges are known on the host counter to well under this (300 µs of simulated latency)."""


def true_tai(mono_ns: int) -> int:
    return TAI0 + (mono_ns - MONO0)


def correct_rtc_ns(mono_ns: int) -> int:
    second, fraction = rtc_seconds_of_tai(true_tai(mono_ns))
    return second * NS_PER_S + fraction


def ntp(mono_ns: int, error_ns: int = 100 * MS, bias_ns: int = 0) -> Synchronisation:
    return Synchronisation(mono_ns, true_tai(mono_ns) + bias_ns, error_ns, ("a", "b"), ())


def gps(mono_ns: int, error_ns: int = 260 * MS) -> Synchronisation:
    return Synchronisation(mono_ns, true_tai(mono_ns), error_ns, ("GPS COM7",), ())


class Bench:
    """One simulated module, its port and a source reading it."""

    def __init__(self, tmp_path: Path, rtc_error_ns: int = 0, **options: object) -> None:
        self.clock = [MONO0]
        self.path = tmp_path / RTC_FILE_NAME
        self.module = FakeModule(self.clock, correct_rtc_ns(MONO0) + rtc_error_ns, **options)  # type: ignore[arg-type]
        self.ports: dict[str, object] = {"COM5": self.module}
        self.opened: list[str] = []
        self.source = self.new_source()

    def new_source(self) -> RtcSource:
        def opener(device: str) -> rtc_module.RtcPort:
            self.opened.append(device)
            port = self.ports[device]
            if isinstance(port, Exception):
                raise port
            return port  # type: ignore[return-value]

        return RtcSource(self.path, lambda: list(self.ports), opener, lambda: self.clock[0])

    def run(self, duration_ns: int, source: RtcSource | None = None) -> None:
        source = self.source if source is None else source
        end = self.clock[0] + duration_ns
        while self.clock[0] < end:
            if not source.step():
                self.clock[0] += TIMEOUT_NS

    def sync(self, synchronisation: Synchronisation, settle_ns: int = 2 * NS_PER_S) -> None:
        self.source.on_sync(synchronisation)
        self.run(settle_ns)

    def error_ns(self, source: RtcSource | None = None) -> tuple[int, int]:
        """Return (true error of the reading, its bound)."""
        reading = (self.source if source is None else source).reading(self.clock[0])
        assert reading is not None
        return reading.tai_ns - true_tai(self.clock[0]), reading.error_ns


def test_counter_link_and_conversions() -> None:
    # Request sent at 1000 µs (host), held 40 µs by the module, answer back at 1700 µs.
    link = link_from_ping(1_000_000, 1_700_000, Pong(1, 500_000, 500_040))
    assert link == CounterLink(1_350_000, 500_020, 330_000 + 1_000)
    mono_ns, error_ns = to_host(link, 1_500_020)
    assert mono_ns == 1_350_000 + NS_PER_S
    assert error_ns == 331_000 + NS_PER_S * 200 // 1_000_000
    assert to_module(link, mono_ns) == 1_500_020
    # A module that reports holding the request longer than the round trip: transit floored at 0.
    assert link_from_ping(0, 10_000, Pong(1, 0, 50)).error_ns == 1_000


def test_rtc_seconds_of_tai() -> None:
    assert rtc_seconds_of_tai(utc_to_tai_ns(utc_from_calendar(2000, 1, 1, 0, 0, 0))) == (0, 0)
    tai = utc_to_tai_ns(utc_from_calendar(2026, 12, 26, 12, 0, 1, 5))
    assert rtc_seconds_of_tai(tai) == ((9856 * 86_400) + 12 * 3600 + 1, 5)
    # 2016-12-31T23:59:60.5 UTC (leap second): the RTC is given 23:59:59 again.
    leap = utc_to_tai_ns(utc_from_calendar(2016, 12, 31, 23, 59, 59)) + NS_PER_S + NS_PER_S // 2
    assert rtc_seconds_of_tai(leap) == (6209 * 86_400 + 86_399, NS_PER_S // 2)


def test_detection_is_passive_and_skips_other_devices(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    receiver = SilentPort(bench.clock)
    bench.ports = {"COM3": receiver, "COM4": OSError("busy"), "COM5": bench.module}
    bench.run(8 * NS_PER_S)
    assert receiver.written == []  # a GPS receiver is never written to
    assert receiver.closed
    assert bench.opened[:3] == ["COM3", "COM4", "COM5"]
    status = bench.source.status()
    assert (status.device, status.firmware, status.module_id) == (
        "COM5",
        "1.0.0",
        "E661A4D1234567AB",
    )
    assert status.flags == FLAG_EEPROM
    assert status.temperature_centi_c == 2725
    assert (status.usable, status.calibrated, status.drift_ppm, status.aging) == (
        False,
        False,
        None,
        0,
    )
    assert bench.source.device == "COM5"
    assert bench.source.reading(bench.clock[0]) is None  # never calibrated: no time


def test_no_module_then_retry(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.ports = {}
    assert bench.source.step() is False
    assert bench.source.status().device is None
    bench.ports = {"COM5": bench.module}
    assert bench.source.step() is False  # waits RETRY_NS before searching again
    bench.clock[0] += RETRY_NS
    bench.run(5 * NS_PER_S)
    assert bench.source.device == "COM5"


def test_software_calibration_without_jumper(tmp_path: Path) -> None:
    # The RTC is 3 h 25 min wrong and may not be written (no jumper): the offset absorbs it.
    bench = Bench(tmp_path, rtc_error_ns=-12_300 * NS_PER_S)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - 3 * NS_PER_S))
    error, bound = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert 100 * MS <= bound <= 102 * MS
    reading = bench.source.reading(bench.clock[0])
    assert reading is not None
    assert reading.calibrated is False
    assert bench.module.generation == 0  # nothing written to the module
    assert bench.module.record == b""
    stored = deserialise(bench.path.read_text(encoding="utf-8"))
    assert (stored.module_id, stored.generation) == ("E661A4D1234567AB", 0)
    status = bench.source.status()
    assert (status.usable, status.calibrated, status.event) == (True, False, "")


def test_reading_needs_a_recent_edge(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    assert bench.source.reading(bench.clock[0]) is not None
    assert bench.source.reading(bench.clock[0] + FIX_MAX_AGE_NS + NS_PER_S) is None
    assert bench.source.reading(bench.clock[0] - 10 * NS_PER_S) is None


def test_jumper_and_ntp_set_the_rtc(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=-12_300 * NS_PER_S, jumper=True, osf=True)
    bench.run(5 * NS_PER_S)
    assert bench.source.status().event == EVENT_STOPPED
    bench.sync(ntp(bench.clock[0] - 2 * NS_PER_S), settle_ns=6 * NS_PER_S)
    now = bench.clock[0]
    # The RTC now reads UTC to the precision of the counters' correspondence.
    assert abs(bench.module.rtc_ns(now) - correct_rtc_ns(now)) <= PORT_ERROR_NS
    assert bench.module.generation == 1
    assert bench.module.osf is False
    status = bench.source.status()
    assert (status.event, status.usable) == (EVENT_SET, True)
    assert status.flags == FLAG_JUMPER | FLAG_EEPROM
    error, bound = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert bound <= 102 * MS
    # Same calibration on the PC and in the EEPROM, under the new generation.
    stored = deserialise(bench.path.read_text(encoding="utf-8"))
    record = from_record(bench.module.record)
    assert stored.generation == record.generation == 1
    assert record.anchor == stored.anchor


def test_gps_never_writes_to_the_module(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=-5 * NS_PER_S, jumper=True)
    bench.run(5 * NS_PER_S)
    bench.sync(gps(bench.clock[0] - NS_PER_S))
    assert bench.module.generation == 0
    assert bench.module.record == b""
    assert all(b",T," not in data and b",W," not in data for data in bench.module.written)
    error, bound = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert 260 * MS <= bound <= 262 * MS


def test_gps_disciplines_the_rtc_between_ntp_synchronisations(tmp_path: Path) -> None:
    # Q-016: the RTC gives the continuity, the GPS bounds the absolute error.
    bench = Bench(tmp_path, drift_ppm=1.0)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0], error_ns=100 * MS))
    bench.module.skip(40 * 24 * HOUR)  # 40 days offline: the uncalibrated bound grows
    bench.run(5 * NS_PER_S)
    error, bound = bench.error_ns()
    assert abs(error) <= bound
    assert bound > 20 * NS_PER_S
    assert abs(error) > 3 * NS_PER_S  # the RTC has really drifted (1 ppm for 40 days)
    bench.sync(gps(bench.clock[0] - NS_PER_S))
    error, bound = bench.error_ns()
    assert abs(error) <= bound <= 262 * MS
    assert bench.source.status().event == ""  # consistent with the prediction: no restart


def test_drift_is_measured_then_used_offline(tmp_path: Path) -> None:
    bench = Bench(tmp_path, drift_ppm=1.5)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0], error_ns=2 * MS))
    for _ in range(3):
        bench.module.skip(12 * HOUR)
        bench.run(5 * NS_PER_S)
        bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=2 * MS))
    status = bench.source.status()
    assert status.calibrated
    assert status.drift_ppm is not None
    assert status.drift_bound_ppm is not None
    # The RTC runs fast by 1.5 ppm: the offset TAI - RTC decreases at that rate.
    assert status.drift_ppm == pytest.approx(-1.5, abs=status.drift_bound_ppm)
    assert status.drift_bound_ppm < 0.05
    bench.module.skip(30 * 24 * HOUR)  # 30 days without any synchronisation
    bench.run(5 * NS_PER_S)
    error, bound = bench.error_ns()
    reading = bench.source.reading(bench.clock[0])
    assert reading is not None
    assert reading.calibrated
    assert abs(error) <= bound
    assert abs(error) < 150 * MS  # uncorrected, 1.5 ppm over 30 days would be 3.9 s
    assert bound < 2 * NS_PER_S  # (0.05 + 0.5 ppm assumed stability) x 30 days + 2 ms


def test_calibration_survives_a_restart_without_network(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=7 * NS_PER_S)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    bench.module.skip(5 * 24 * HOUR)  # PC switched off for 5 days; the module runs on its battery
    restarted = bench.new_source()
    bench.run(6 * NS_PER_S, restarted)
    error, bound = bench.error_ns(restarted)
    assert abs(error) <= bound
    assert bound < 4 * NS_PER_S  # 100 ms + 7 ppm x 5 days
    assert restarted.status().usable


def test_eeprom_record_is_used_on_another_pc(tmp_path: Path) -> None:
    bench = Bench(tmp_path, jumper=True, rtc_error_ns=9 * NS_PER_S)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=6 * NS_PER_S)
    bench.path.unlink()  # another PC: no calibration file
    other = bench.new_source()
    bench.run(6 * NS_PER_S, other)
    error, bound = bench.error_ns(other)
    assert abs(error) <= bound <= 102 * MS
    # A file of another module is ignored; a corrupted EEPROM record too.
    bench.path.write_text("not json", encoding="utf-8")  # unreadable calibration file
    bench.module.record = b"garbage"
    third = bench.new_source()
    bench.run(6 * NS_PER_S, third)
    assert third.reading(bench.clock[0]) is None


def test_calibration_of_another_generation_or_module_is_stale(tmp_path: Path) -> None:
    bench = Bench(tmp_path, eeprom=False)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    assert bench.source.reading(bench.clock[0]) is not None
    bench.module.generation = 4  # the RTC was rewritten elsewhere since the calibration
    other = bench.new_source()
    bench.run(6 * NS_PER_S, other)
    assert other.reading(bench.clock[0]) is None
    assert other.status().usable is False
    bench.module.generation = 0
    text = bench.path.read_text(encoding="utf-8").replace("E661A4D1234567AB", "FFFF")
    bench.path.write_text(text, encoding="utf-8")  # modified file: signature mismatch
    third = bench.new_source()
    bench.run(6 * NS_PER_S, third)
    assert third.reading(bench.clock[0]) is None


def test_calibration_file_of_another_module_is_ignored(tmp_path: Path) -> None:
    bench = Bench(tmp_path, eeprom=False)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    stored = deserialise(bench.path.read_text(encoding="utf-8"))
    bench.path.write_text(serialise(stored._replace(module_id="OTHER")), encoding="utf-8")
    other = bench.new_source()
    bench.run(6 * NS_PER_S, other)
    assert other.reading(bench.clock[0]) is None


def test_module_that_does_not_identify_itself_is_dropped(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.module.mute_hello = True
    bench.run(5 * NS_PER_S)
    assert bench.source.device is None
    assert bench.module.closed


def test_refused_aging_write_keeps_the_calibration(tmp_path: Path) -> None:
    bench = Bench(tmp_path, drift_ppm=-1.0, jumper=True, eeprom=False)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=MS))
    bench.module.skip(24 * HOUR)
    bench.run(5 * NS_PER_S)
    bench.module.refuse_writes = True
    bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=MS))
    status = bench.source.status()
    assert (bench.module.aging, status.aging, status.event) == (0, 0, EVENT_REFUSED)
    assert status.drift_ppm == pytest.approx(1.0, abs=0.05)  # still measured and corrected


def test_stopped_oscillator_gives_a_doubtful_time(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    trusted = bench.source.reading(bench.clock[0])
    assert trusted is not None
    assert not trusted.doubtful
    bench.module.osf = True  # backup battery failed while the PC was off
    bench.run(3 * NS_PER_S)
    # D-078: the time of the module is still given, marked as late by an unknown amount.
    doubtful = bench.source.reading(bench.clock[0])
    assert doubtful is not None
    assert (doubtful.doubtful, doubtful.calibrated) == (True, False)
    assert abs(doubtful.tai_ns - true_tai(bench.clock[0])) <= PORT_ERROR_NS + 100 * MS
    status = bench.source.status()
    assert (status.usable, status.event) == (False, EVENT_STOPPED)
    assert status.flags & FLAG_OSF
    # Without the jumper a synchronisation does not clear the flag: the time stays doubtful.
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    again = bench.source.reading(bench.clock[0])
    assert again is not None
    assert again.doubtful
    assert bench.module.generation == 0


def test_stopped_oscillator_before_its_calibration_gives_no_time(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    assert bench.source.reading(bench.clock[0]) is not None
    # Power lost on both sides: the chip restarts from its reset date, flag raised. A time
    # earlier than the calibration itself is not a late time, it is a lost one.
    bench.module.osf = True
    bench.module.glitch(-3600 * NS_PER_S)
    bench.run(3 * NS_PER_S)
    assert bench.source.reading(bench.clock[0]) is None


def test_silent_ds3231_gives_no_time_even_once_calibrated(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    assert bench.source.reading(bench.clock[0]) is not None
    bench.module.rtc_error = True  # the DS3231 no longer answers on the bus
    bench.run(3 * NS_PER_S)
    assert bench.source.reading(bench.clock[0]) is None


def test_rtc_bus_error_gives_no_time_and_no_measurement(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.module.rtc_error = True
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    assert bench.source.reading(bench.clock[0]) is None
    assert not bench.path.exists()


def test_disagreement_restarts_the_calibration(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    bench.module.glitch(3 * NS_PER_S)  # the RTC jumped: far outside every bound
    bench.run(5 * NS_PER_S)
    error, bound = bench.error_ns()
    assert abs(error) > bound  # not detectable before the next synchronisation
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    assert bench.source.status().event == EVENT_RESTARTED
    error, bound = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert bound <= 102 * MS


def test_aging_register_is_corrected_with_the_jumper(tmp_path: Path) -> None:
    bench = Bench(tmp_path, drift_ppm=-1.0, jumper=True)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=MS), settle_ns=6 * NS_PER_S)
    bench.module.skip(24 * HOUR)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=MS))
    # RTC slow by 1 ppm: the register is lowered by 10 units of 0.1 ppm, which cancels it.
    assert bench.module.aging == -10
    status = bench.source.status()
    assert (status.aging, status.event) == (-10, EVENT_AGING)
    assert status.drift_ppm is None  # the drift has changed: measured again from here
    assert from_record(bench.module.record).aging == -10
    bench.module.skip(24 * HOUR)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S, error_ns=MS))
    status = bench.source.status()
    assert status.drift_ppm == pytest.approx(0.0, abs=0.05)
    assert bench.module.aging == -10


def test_refused_writes_are_reported(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=5 * NS_PER_S, jumper=True)
    bench.module.refuse_writes = True  # the firmware has the last word
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=6 * NS_PER_S)
    assert bench.source.status().event == EVENT_REFUSED
    assert bench.module.generation == 0
    error, bound = bench.error_ns()  # the software calibration still works
    assert abs(error) <= bound
    # A refused time setting does not throw the calibration away: it keeps being disciplined.
    first = deserialise(bench.path.read_text(encoding="utf-8"))
    bench.module.skip(HOUR)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=6 * NS_PER_S)
    second = deserialise(bench.path.read_text(encoding="utf-8"))
    assert len(second.history) == len(first.history) + 1
    # Jumper removed: the refusal is no longer reported.
    bench.module.jumper = False
    bench.run(3 * NS_PER_S)
    assert bench.source.status().event == ""


def test_time_set_but_module_lost_before_it_is_seen_again(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=5 * NS_PER_S, jumper=True)
    bench.module.silent_after_set = True  # the 1 Hz signal stops right after the write
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=8 * NS_PER_S)
    assert bench.module.generation == 1
    # Written but not seen again: no calibration is built on the measurement made before.
    assert bench.source.reading(bench.clock[0]) is None
    assert not bench.path.exists()
    bench.module.silent = False
    bench.module.skip(NS_PER_S)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    error, bound = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert bound <= 102 * MS


def test_lost_answer_to_a_time_setting(tmp_path: Path) -> None:
    # The module wrote the time but its answer was lost: the generation reveals the write.
    bench = Bench(tmp_path, rtc_error_ns=5 * NS_PER_S, jumper=True)
    bench.module.drop_set_answer = True
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=12 * NS_PER_S)
    assert bench.module.generation == 1
    status = bench.source.status()
    assert (status.event, status.usable) == (EVENT_SET, True)
    error, _ = bench.error_ns()
    assert abs(error) <= PORT_ERROR_NS
    assert deserialise(bench.path.read_text(encoding="utf-8")).generation == 1


def test_unanswered_time_setting_that_did_not_happen(tmp_path: Path) -> None:
    bench = Bench(tmp_path, rtc_error_ns=5 * NS_PER_S, jumper=True)
    bench.module.ignore_set = True
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S), settle_ns=12 * NS_PER_S)
    assert bench.module.generation == 0
    assert bench.source.status().event == EVENT_REFUSED
    error, _ = bench.error_ns()  # same generation: the software calibration holds
    assert abs(error) <= PORT_ERROR_NS


def test_unanswered_time_setting_and_silent_module(tmp_path: Path) -> None:
    # Neither the answer nor the identity comes back: the old state is not trusted.
    bench = Bench(tmp_path, rtc_error_ns=5 * NS_PER_S, jumper=True)
    bench.module.ignore_set = True
    bench.run(5 * NS_PER_S)
    bench.source.on_sync(ntp(bench.clock[0] - NS_PER_S))
    bench.module.mute_hello = True
    bench.run(12 * NS_PER_S)
    assert bench.source.status().module_id == "E661A4D1234567AB"  # identity kept for display
    assert bench.source.status().event == EVENT_SET
    bench.module.mute_hello = False


def test_restart_note_is_cleared_once_the_calibration_agrees(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    bench.module.glitch(3 * NS_PER_S)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    assert bench.source.status().event == EVENT_RESTARTED
    bench.module.skip(HOUR)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    assert bench.source.status().event == ""


def test_incompatible_protocol_is_reported_and_left_alone(tmp_path: Path) -> None:
    bench = Bench(tmp_path, jumper=True, major=2)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - NS_PER_S))
    status = bench.source.status()
    assert (status.device, status.event, status.usable) == ("COM5", EVENT_INCOMPATIBLE, False)
    assert all(b",T," not in data for data in bench.module.written)


def test_unplugged_module_is_dropped_then_found_again(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0]))
    bench.module.unplugged = True
    assert bench.source.step() is True  # the error is absorbed
    assert bench.source.device is None
    assert bench.source.reading(bench.clock[0]) is None
    assert bench.module.closed
    bench.module.unplugged = False
    bench.run(RETRY_NS + 6 * NS_PER_S)
    assert bench.source.device == "COM5"
    assert bench.source.reading(bench.clock[0]) is not None  # calibration read back from the file


def test_synchronisation_far_from_any_edge_is_ignored(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.source.on_sync(ntp(MONO0))  # queued before the module is even found
    bench.run(5 * NS_PER_S)
    bench.sync(ntp(bench.clock[0] - 3600 * NS_PER_S))
    assert bench.source.reading(bench.clock[0]) is None


def test_thread_wrappers(tmp_path: Path) -> None:
    bench = Bench(tmp_path)
    bench.ports = {}
    bench.source.start()
    bench.source.stop()
