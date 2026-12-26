"""Tests of celestia.timesource.rtc_calibration (D-012, D-023, Q-016)."""

import itertools
import json

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.timesource.rtc_calibration import (
    MAX_HISTORY,
    MIN_SPAN_NS,
    RECORD_OFFSET_BASE_NS,
    STABILITY_PPM,
    UNCALIBRATED_PPM,
    UNCALIBRATED_WIDE_PPM,
    Calibration,
    CalibrationError,
    Measurement,
    after_aging_change,
    aging_correction,
    deserialise,
    discipline,
    from_record,
    measured_drift,
    newest,
    predict,
    serialise,
    start,
    to_record,
    uncalibrated_ppm,
)
from celestia.timesource.rtc_protocol import MAX_RECORD_BYTES

MS = 1_000_000
HOUR = 3600 * NS_PER_S
DAY = 24 * HOUR
RTC0 = 851_601_600 * NS_PER_S
OFFSET0 = RECORD_OFFSET_BASE_NS + 37 * NS_PER_S
TEMPERATURE = 2725


def measure(rtc_ns: int, drift_ppm: float = 0.0, error_ns: int = MS, temp: int = TEMPERATURE,
            bias_ns: int = 0) -> Measurement:  # fmt: skip
    """Measurement of an RTC whose offset grows at ``drift_ppm`` from OFFSET0 at RTC0."""
    offset = OFFSET0 + round((rtc_ns - RTC0) * drift_ppm * 1e-6) + bias_ns
    return Measurement(rtc_ns, offset, error_ns, temp)


def calibrated(drift_ppm: float = 2.0, error_ns: int = MS, span_ns: int = DAY) -> Calibration:
    calibration = start("ID", 1, 0, measure(RTC0, drift_ppm, error_ns), 10)
    calibration, restarted = discipline(
        calibration, measure(RTC0 + span_ns, drift_ppm, error_ns), 20
    )
    assert not restarted
    return calibration


def test_uncalibrated_bound_follows_the_temperature() -> None:
    assert uncalibrated_ppm(0) == uncalibrated_ppm(4000) == UNCALIBRATED_PPM == 7.0
    assert uncalibrated_ppm(-1) == uncalibrated_ppm(4001) == UNCALIBRATED_WIDE_PPM == 8.5


def test_prediction_without_measured_drift() -> None:
    calibration = start("ID", 1, 0, measure(RTC0, error_ns=100 * MS), 10)
    assert measured_drift(calibration.history) is None
    later = predict(calibration, RTC0 + DAY, TEMPERATURE)
    # 7 ppm for one day: 604.8 ms, added to the 100 ms of the measurement.
    assert later == (OFFSET0, 100 * MS + 604_800_000, False)
    assert predict(calibration, RTC0 + DAY, 4500).error_ns == 100 * MS + 734_400_000
    assert predict(calibration, RTC0 - HOUR, TEMPERATURE).error_ns == 100 * MS + 25_200_000


def test_drift_needs_a_long_enough_and_precise_enough_pair() -> None:
    first = measure(RTC0, 2.0)
    assert measured_drift([first, measure(RTC0 + MIN_SPAN_NS - 1, 2.0)]) is None
    # 100 ms at both ends over 6 h: bound 9.3 ppm, worse than the uncalibrated 7 ppm.
    loose = [measure(RTC0, 2.0, 100 * MS), measure(RTC0 + MIN_SPAN_NS, 2.0, 100 * MS)]
    assert measured_drift(loose) is None
    estimate = measured_drift([first, measure(RTC0 + DAY, 2.0)])
    assert estimate is not None
    drift, start_point, end_point = estimate
    assert drift.rate == pytest.approx(2.0e-6, rel=1e-9)
    assert drift.bound_ppm == pytest.approx(2 * MS / DAY * 1e6)
    assert (start_point.rtc_ns, end_point.rtc_ns) == (RTC0, RTC0 + DAY)
    # Among several pairs the tightest wins (longest span here).
    many = [first, measure(RTC0 + DAY, 2.0), measure(RTC0 + 3 * DAY, 2.0)]
    best = measured_drift(many)
    assert best is not None
    assert best[2].rtc_ns == RTC0 + 3 * DAY


def test_prediction_with_measured_drift() -> None:
    calibration = calibrated(drift_ppm=2.0)
    after = predict(calibration, RTC0 + 11 * DAY, TEMPERATURE)
    assert after.calibrated
    truth = OFFSET0 + round(11 * DAY * 2.0e-6)
    assert abs(after.offset_ns - truth) <= after.error_ns
    drift_bound_ppm = 2 * MS / DAY * 1e6
    assert after.error_ns == pytest.approx(
        calibration.anchor.error_ns + 10 * DAY * (drift_bound_ppm + STABILITY_PPM) / 1e6, abs=2
    )
    # Outside the temperature window of the calibration: uncalibrated bound around the estimate.
    hot = predict(calibration, RTC0 + 11 * DAY, TEMPERATURE + 501)
    assert not hot.calibrated
    assert hot.offset_ns == after.offset_ns
    assert hot.error_ns == pytest.approx(
        calibration.anchor.error_ns + 10 * DAY * (7.0 + 2.0) / 1e6, abs=2
    )
    assert predict(calibration, RTC0 + 11 * DAY, TEMPERATURE - 500).calibrated


def test_discipline_intersects_intervals() -> None:
    calibration = start("ID", 1, 0, measure(RTC0, error_ns=100 * MS), 10)
    # One hour later a GPS measurement, biased by +200 ms, bound 260 ms.
    gps = measure(RTC0 + HOUR, error_ns=260 * MS, bias_ns=200 * MS)
    updated, restarted = discipline(calibration, gps, 20)
    assert not restarted
    predicted_error = 100 * MS + 25_200_000  # 7 ppm for one hour
    low, high = OFFSET0 + 200 * MS - 260 * MS, OFFSET0 + predicted_error
    assert updated.anchor == Measurement(
        RTC0 + HOUR, (low + high) // 2, (high - low + 1) // 2, TEMPERATURE
    )
    assert updated.anchor.error_ns < predicted_error  # tighter than either alone
    assert abs(updated.anchor.offset_ns - OFFSET0) <= updated.anchor.error_ns  # truth inside
    assert updated.history == (calibration.anchor, gps)
    assert updated.stamp_tai_ns == 20
    # A measurement not later than the anchor changes nothing.
    assert discipline(updated, measure(RTC0 + HOUR), 30) == (updated, False)


def test_discipline_restarts_on_disagreement() -> None:
    calibration = start("ID", 3, -4, measure(RTC0, error_ns=100 * MS), 10)
    jumped = measure(RTC0 + HOUR, error_ns=100 * MS, bias_ns=2 * NS_PER_S)
    restarted_calibration, restarted = discipline(calibration, jumped, 20)
    assert restarted
    assert restarted_calibration == Calibration("ID", 3, -4, jumped, (jumped,), 20)


def test_history_is_thinned() -> None:
    calibration = start("ID", 1, 0, measure(RTC0), 0)
    for index in range(1, MAX_HISTORY + 6):
        # Irregular spacing: every third measurement comes only one hour after the previous one.
        step = HOUR if index % 3 == 0 else 12 * HOUR
        previous = calibration.history[-1].rtc_ns
        calibration, _ = discipline(calibration, measure(previous + step), index)
    assert len(calibration.history) == MAX_HISTORY
    assert calibration.history[0].rtc_ns == RTC0  # the ends are kept
    assert calibration.history[-1].rtc_ns == calibration.anchor.rtc_ns
    history = calibration.history
    gaps = [b.rtc_ns - a.rtc_ns for a, b in itertools.pairwise(history)]
    assert gaps.count(HOUR) < 5  # the closest neighbours were dropped first


def test_aging_correction() -> None:
    # Offset growing by 1 ppm: the RTC is slow; lower the register by 10 units of 0.1 ppm.
    assert aging_correction(calibrated(drift_ppm=1.0)) == -10
    assert aging_correction(calibrated(drift_ppm=-0.74)) == 7
    assert aging_correction(calibrated(drift_ppm=0.19)) is None  # too small to bother
    assert aging_correction(calibrated(drift_ppm=1.0, error_ns=5 * MS)) is None  # bound 0.12 ppm
    assert aging_correction(start("ID", 1, 0, measure(RTC0), 0)) is None  # drift unknown
    limit = calibrated(drift_ppm=5.0)._replace(aging=-128)
    assert aging_correction(limit) is None  # register already at its limit
    assert aging_correction(calibrated(drift_ppm=5.0)._replace(aging=-100)) == -128
    changed = after_aging_change(calibrated(drift_ppm=1.0), -10, 99)
    assert (changed.aging, changed.history, changed.stamp_tai_ns) == (-10, (changed.anchor,), 99)


def test_newest() -> None:
    old, recent = calibrated()._replace(stamp_tai_ns=5), calibrated()._replace(stamp_tai_ns=9)
    assert newest(old, recent) is recent
    assert newest(recent, old) is recent
    assert newest(old, old) is old
    assert newest(None, old) is old
    assert newest(old, None) is old
    assert newest(None, None) is None


def test_file_round_trip_and_tampering() -> None:
    calibration = calibrated()
    text = serialise(calibration)
    assert deserialise(text) == calibration
    with pytest.raises(CalibrationError, match="signature mismatch"):
        deserialise(text.replace('"aging": 0', '"aging": 1'))
    for broken in ("", "[]", '{"content": 1, "hmac": "x"}', '{"content": {}}'):
        with pytest.raises(CalibrationError, match="unreadable"):
            deserialise(broken)


def _signed(content: dict[str, object]) -> str:
    from celestia.timesource import rtc_calibration  # noqa: PLC0415

    return json.dumps({"content": content, "hmac": rtc_calibration._signature(content)})


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"version": 2}, "unknown calibration version"),
        ({"module_id": 5}, "invalid calibration values"),
        ({"generation": True}, "invalid calibration values"),
        ({"history": "x"}, "invalid calibration values"),
        ({"anchor": [1, 2, 3]}, "invalid measurement"),
        ({"anchor": [1, 2, 3, 4.5]}, "invalid measurement"),
        ({"anchor": [1, 2, -3, 4]}, "negative error bound"),
        ({"history": [[1, 2, 3, True]]}, "invalid measurement"),
    ],
)
def test_invalid_signed_content(change: dict[str, object], message: str) -> None:
    content = json.loads(serialise(calibrated()))["content"]
    with pytest.raises(CalibrationError, match=message):
        deserialise(_signed({**content, **change}))


def test_missing_field() -> None:
    content = json.loads(serialise(calibrated()))["content"]
    del content["aging"]
    with pytest.raises(CalibrationError, match="missing field"):
        deserialise(_signed(content))


def test_eeprom_record_round_trip() -> None:
    calibration = calibrated(drift_ppm=-1.3)
    record = to_record(calibration)
    assert len(record) <= MAX_RECORD_BYTES
    assert record.startswith(b"CL1;")
    restored = from_record(record)
    assert restored.module_id == ""
    assert (restored.generation, restored.aging, restored.anchor) == (1, 0, calibration.anchor)
    assert restored.stamp_tai_ns == 0  # stamp kept to the second: 20 ns rounds down to 0 s
    # What predict needs survives: same prediction, same bound.
    instant = RTC0 + 20 * DAY
    assert predict(restored, instant, TEMPERATURE) == predict(calibration, instant, TEMPERATURE)
    # Without a measured drift only the anchor is stored.
    single = start("ID", 2, -3, measure(RTC0, error_ns=100 * MS), 1_798_286_441 * NS_PER_S)
    restored = from_record(to_record(single))
    assert restored == single._replace(module_id="")
    # Worst case of the largest plausible numbers still fits the firmware limit.
    wide = Measurement(4_102_444_800 * NS_PER_S, OFFSET0 - 10**12, 999_999_999_999, -4000)
    big = Calibration("ID", 65_535, -128, wide, (wide, wide._replace(rtc_ns=wide.rtc_ns + DAY)), 0)
    big = big._replace(stamp_tai_ns=4_102_444_800 * NS_PER_S)
    assert len(to_record(big)) <= MAX_RECORD_BYTES


@pytest.mark.parametrize(
    ("record", "message"),
    [
        (b"\xff\xfe", "not ASCII"),
        (b"", "not a CELESTIA"),
        (b"XX1;1;1;0;1,2,3,4;00000000", "not a CELESTIA"),
        (b"CL1;1;1;0;00000000", "not a CELESTIA"),
        (b"CL1;1;1;0;1,2,3,4;00000000", "checksum mismatch"),
        (b"CL1;1;1;0;1,2,3,4;ZZ", "invalid record header"),
    ],
)
def test_invalid_records(record: bytes, message: str) -> None:
    with pytest.raises(CalibrationError, match=message):
        from_record(record)


def _record(body: str) -> bytes:
    import zlib  # noqa: PLC0415

    return f"{body};{zlib.crc32(body.encode()):08X}".encode()


def test_invalid_record_fields() -> None:
    with pytest.raises(CalibrationError, match="invalid record header"):
        from_record(_record("CL1;x;1;0;1,2,3,4"))
    with pytest.raises(CalibrationError, match="invalid record measurement"):
        from_record(_record("CL1;1;1;0;1,2,3"))
    with pytest.raises(CalibrationError, match="negative error bound"):
        from_record(_record("CL1;1;1;0;1,2,-3,4"))
