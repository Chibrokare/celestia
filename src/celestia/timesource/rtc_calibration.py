"""Calibration of the RTC module against the time standard (D-012, D-023; Q-016).

Pure functions, no I/O. Vocabulary:

* RTC scale: ``rtc_ns``, nanoseconds since 2000-01-01T00:00:00 as counted by
  the DS3231 (days of 86 400 s, no leap second);
* offset: ``TAI - RTC`` in nanoseconds (TAI as in ``astro.timescales``). TAI
  is continuous, so a leap second of UTC changes nothing here;
* measurement: offset observed at one instant with its error bound, from a
  synchronisation (NTP, or the USB GPS receiver when NTP is unreachable).

Model: ``offset(t) = anchor.offset + drift x (t - anchor.t)``.

* The drift is measured between the two measurements of the history that
  give the smallest bound ``(e_i + e_j) / span``; it is used once that bound
  is below the uncalibrated one and the span is at least MIN_SPAN_NS.
* Before that, the drift is taken as zero with the uncalibrated bound.
* Each new measurement disciplines the anchor (Q-016: the RTC gives the
  continuity, NTP or GPS bound the absolute error): the predicted interval
  and the measured one are intersected. If they do not intersect, the
  history is discarded and the calibration restarts from the measurement.

Bounds that are assumptions, not measurements of the user's module (to be
confronted with real hardware before any figure is published, AGENTS.md §6):

* UNCALIBRATED_PPM / UNCALIBRATED_WIDE_PPM: DS3231 data sheet, frequency
  stability ±2 ppm (0 to 40 °C) or ±3.5 ppm (-40 to 85 °C), plus crystal
  aging ±5 ppm (0 to 10 years);
* STABILITY_PPM: variation of the drift around its measured value while the
  temperature stays within TEMPERATURE_WINDOW_CENTI_C of the calibration.
"""

import hashlib
import hmac
import json
import zlib
from collections.abc import Sequence
from typing import Any, Final, NamedTuple

from celestia.astro.constants import NS_PER_S

RTC_FILE_NAME: Final = "celestia-rtc.json"
RTC_FILE_VERSION: Final = 1
RECORD_PREFIX: Final = "CL1"
"""Format tag of the EEPROM record; another tag is another, incompatible format."""

UNCALIBRATED_PPM: Final = 7.0
UNCALIBRATED_WIDE_PPM: Final = 8.5
COMMERCIAL_RANGE_CENTI_C: Final = (0, 4000)
"""Temperature range of the tighter data sheet figure."""
STABILITY_PPM: Final = 0.5
TEMPERATURE_WINDOW_CENTI_C: Final = 500
MIN_SPAN_NS: Final = 6 * 3600 * NS_PER_S
"""Shortest span between two measurements used to measure the drift."""
MAX_HISTORY: Final = 24
AGING_PPM_PER_LSB: Final = 0.1
"""Data sheet, typical at 25 °C; a positive register value slows the oscillator."""
AGING_MIN_DRIFT_PPM: Final = 0.2
AGING_MAX_BOUND_PPM: Final = 0.05
"""The aging register is corrected only for a drift this large, known this well."""
RECORD_OFFSET_BASE_NS: Final = 946_684_800 * NS_PER_S
"""Subtracted from offsets in the EEPROM record to keep it short (1970 to 2000 epochs)."""

_PPM: Final = 1_000_000
_HMAC_KEY: Final = hashlib.sha256(b"CELESTIA rtc calibration v1").digest()


class CalibrationError(ValueError):
    """Raised for an unreadable, modified or invalid calibration."""


class Measurement(NamedTuple):
    """Offset ``TAI - RTC`` observed at ``rtc_ns``, with its error bound."""

    rtc_ns: int
    offset_ns: int
    error_ns: int
    temperature_centi_c: int


class Calibration(NamedTuple):
    """Calibration of one module.

    Attributes:
        module_id: Unique identifier of the microcontroller ("" in the EEPROM record).
        generation: Counter kept by the module, incremented at each hardware
            write of the time; a calibration of another generation is stale.
        aging: Aging register when the calibration was made.
        anchor: Best current estimate of the offset (disciplined).
        history: Raw measurements since the last hardware write, oldest first.
        stamp_tai_ns: TAI of the last update; the most recent of two
            calibrations of the same module prevails (D-023).
    """

    module_id: str
    generation: int
    aging: int
    anchor: Measurement
    history: tuple[Measurement, ...]
    stamp_tai_ns: int


class Drift(NamedTuple):
    """Measured drift of the offset: ``rate`` (dimensionless) known to ``bound_ppm``."""

    rate: float
    bound_ppm: float


class Prediction(NamedTuple):
    """Offset predicted at an instant; ``calibrated`` when the drift is measured."""

    offset_ns: int
    error_ns: int
    calibrated: bool


def uncalibrated_ppm(temperature_centi_c: int) -> float:
    """Return the drift bound of an uncalibrated module at this temperature."""
    low, high = COMMERCIAL_RANGE_CENTI_C
    return UNCALIBRATED_PPM if low <= temperature_centi_c <= high else UNCALIBRATED_WIDE_PPM


def measured_drift(history: Sequence[Measurement]) -> tuple[Drift, Measurement, Measurement] | None:
    """Return the best drift estimate and the two measurements it comes from, or None.

    None while no pair is at least MIN_SPAN_NS apart with a bound below the
    uncalibrated one.
    """
    best: tuple[Drift, Measurement, Measurement] | None = None
    for index, first in enumerate(history):
        for last in history[index + 1 :]:
            span = last.rtc_ns - first.rtc_ns
            if span < MIN_SPAN_NS:
                continue
            bound_ppm = (first.error_ns + last.error_ns) / span * _PPM
            if bound_ppm >= UNCALIBRATED_PPM or (
                best is not None and bound_ppm >= best[0].bound_ppm
            ):
                continue
            best = (Drift((last.offset_ns - first.offset_ns) / span, bound_ppm), first, last)
    return best


def predict(calibration: Calibration, rtc_ns: int, temperature_centi_c: int) -> Prediction:
    """Return the offset at ``rtc_ns`` and its error bound.

    The measured drift is used only while the temperature is within
    TEMPERATURE_WINDOW_CENTI_C of the two measurements it comes from;
    otherwise the uncalibrated bound applies, around the same estimate.
    """
    anchor = calibration.anchor
    elapsed = rtc_ns - anchor.rtc_ns
    estimate = measured_drift(calibration.history)
    loose_ppm = uncalibrated_ppm(temperature_centi_c)
    if estimate is None:
        return Prediction(
            anchor.offset_ns, anchor.error_ns + round(abs(elapsed) * loose_ppm / _PPM), False
        )
    drift, first, last = estimate
    temperatures = (first.temperature_centi_c, last.temperature_centi_c)
    in_window = (
        min(temperatures) - TEMPERATURE_WINDOW_CENTI_C
        <= temperature_centi_c
        <= max(temperatures) + TEMPERATURE_WINDOW_CENTI_C
    )
    offset = anchor.offset_ns + round(elapsed * drift.rate)
    if not in_window:
        loose = loose_ppm + abs(drift.rate) * _PPM
        return Prediction(offset, anchor.error_ns + round(abs(elapsed) * loose / _PPM), False)
    bound_ppm = min(loose_ppm + abs(drift.rate) * _PPM, drift.bound_ppm + STABILITY_PPM)
    return Prediction(offset, anchor.error_ns + round(abs(elapsed) * bound_ppm / _PPM), True)


def start(
    module_id: str, generation: int, aging: int, measurement: Measurement, stamp_tai_ns: int
) -> Calibration:
    """Return a calibration that begins with ``measurement``."""
    return Calibration(module_id, generation, aging, measurement, (measurement,), stamp_tai_ns)


def _thin(history: tuple[Measurement, ...]) -> tuple[Measurement, ...]:
    """Drop the middle measurement closest to its predecessor until MAX_HISTORY remain."""
    items = list(history)
    while len(items) > MAX_HISTORY:
        gaps = [items[i].rtc_ns - items[i - 1].rtc_ns for i in range(1, len(items) - 1)]
        del items[gaps.index(min(gaps)) + 1]
    return tuple(items)


def discipline(
    calibration: Calibration, measurement: Measurement, stamp_tai_ns: int
) -> tuple[Calibration, bool]:
    """Return the calibration updated by ``measurement``, and whether it had to restart.

    The predicted and measured intervals are intersected. Without
    intersection the RTC and the standard disagree beyond their bounds (RTC
    disturbed, or an assumed bound too tight): the history is discarded and
    the standard prevails.
    """
    if measurement.rtc_ns <= calibration.anchor.rtc_ns:
        return calibration, False
    predicted = predict(calibration, measurement.rtc_ns, measurement.temperature_centi_c)
    low = max(
        predicted.offset_ns - predicted.error_ns, measurement.offset_ns - measurement.error_ns
    )
    high = min(
        predicted.offset_ns + predicted.error_ns, measurement.offset_ns + measurement.error_ns
    )
    if low > high:
        restarted = start(
            calibration.module_id,
            calibration.generation,
            calibration.aging,
            measurement,
            stamp_tai_ns,
        )
        return restarted, True
    anchor = Measurement(
        measurement.rtc_ns,
        (low + high) // 2,
        (high - low + 1) // 2,
        measurement.temperature_centi_c,
    )
    history = _thin((*calibration.history, measurement))
    return calibration._replace(anchor=anchor, history=history, stamp_tai_ns=stamp_tai_ns), False


def aging_correction(calibration: Calibration) -> int | None:
    """Return the new aging register that cancels the measured drift, or None.

    A positive drift of the offset means the RTC runs slow; a lower register
    value removes capacitance and speeds the oscillator up (data sheet). None
    while the drift is small, poorly known, or the register is at its limit.
    """
    estimate = measured_drift(calibration.history)
    if estimate is None:
        return None
    drift = estimate[0]
    drift_ppm = drift.rate * _PPM
    if abs(drift_ppm) < AGING_MIN_DRIFT_PPM or drift.bound_ppm > AGING_MAX_BOUND_PPM:
        return None
    target = max(-128, min(127, calibration.aging - round(drift_ppm / AGING_PPM_PER_LSB)))
    return None if target == calibration.aging else target


def after_aging_change(calibration: Calibration, aging: int, stamp_tai_ns: int) -> Calibration:
    """Return the calibration after the aging register was written.

    The offset is continuous but the drift changes: the history restarts at
    the anchor.
    """
    return calibration._replace(
        aging=aging, history=(calibration.anchor,), stamp_tai_ns=stamp_tai_ns
    )


def newest(first: Calibration | None, second: Calibration | None) -> Calibration | None:
    """Return the most recent of two calibrations of the same module (D-023, R-16)."""
    if first is None or second is None:
        return first or second
    return second if second.stamp_tai_ns > first.stamp_tai_ns else first


# PC file: signed JSON ---------------------------------------------------------------------------


def _signature(content: dict[str, Any]) -> str:
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hmac.new(_HMAC_KEY, canonical.encode(), hashlib.sha256).hexdigest()


def serialise(calibration: Calibration) -> str:
    """Return the signed JSON text of ``calibration`` (PC file, like the state file)."""
    content: dict[str, Any] = {
        "version": RTC_FILE_VERSION,
        "module_id": calibration.module_id,
        "generation": calibration.generation,
        "aging": calibration.aging,
        "anchor": list(calibration.anchor),
        "history": [list(measurement) for measurement in calibration.history],
        "stamp_tai_ns": calibration.stamp_tai_ns,
    }
    return json.dumps({"content": content, "hmac": _signature(content)}, indent=2) + "\n"


def _measurement(values: object) -> Measurement:
    if (
        not isinstance(values, list)
        or len(values) != 4
        or any(isinstance(value, bool) or not isinstance(value, int) for value in values)
    ):
        raise CalibrationError("invalid measurement")
    measurement = Measurement(*values)
    if measurement.error_ns < 0:
        raise CalibrationError("negative error bound")
    return measurement


def deserialise(text: str) -> Calibration:
    """Return the calibration of a signed JSON text.

    Raises:
        CalibrationError: If the text is unreadable, modified, of another version or invalid.
    """
    try:
        document = json.loads(text)
        content, signature = document["content"], document["hmac"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise CalibrationError("unreadable calibration file") from error
    if not isinstance(content, dict) or not isinstance(signature, str):
        raise CalibrationError("unreadable calibration file")
    if not hmac.compare_digest(_signature(content), signature):
        raise CalibrationError("signature mismatch: calibration file modified")
    if content.get("version") != RTC_FILE_VERSION:
        raise CalibrationError(f"unknown calibration version {content.get('version')!r}")
    try:
        module_id, generation, aging = content["module_id"], content["generation"], content["aging"]
        stamp = content["stamp_tai_ns"]
        anchor = _measurement(content["anchor"])
        raw_history = content["history"]
    except KeyError as error:
        raise CalibrationError(f"missing field {error}") from error
    integers = (generation, aging, stamp)
    if (
        not isinstance(module_id, str)
        or not isinstance(raw_history, list)
        or any(isinstance(value, bool) or not isinstance(value, int) for value in integers)
    ):
        raise CalibrationError("invalid calibration values")
    history = tuple(_measurement(values) for values in raw_history)
    return Calibration(module_id, generation, aging, anchor, history, stamp)


# EEPROM record: short ASCII, CRC-32 -------------------------------------------------------------


def _pack(measurement: Measurement) -> str:
    return (
        f"{measurement.rtc_ns},{measurement.offset_ns - RECORD_OFFSET_BASE_NS},"
        f"{measurement.error_ns},{measurement.temperature_centi_c}"
    )


def _unpack(text: str) -> Measurement:
    try:
        rtc_ns, offset_ns, error_ns, temperature = (int(part) for part in text.split(","))
    except ValueError as error:
        raise CalibrationError("invalid record measurement") from error
    if error_ns < 0:
        raise CalibrationError("negative error bound")
    return Measurement(rtc_ns, offset_ns + RECORD_OFFSET_BASE_NS, error_ns, temperature)


def to_record(calibration: Calibration) -> bytes:
    """Return the EEPROM record: anchor and the two measurements that give the drift.

    The record stays valid on another PC: it carries what ``predict`` needs.
    Without a measured drift only the anchor is stored.
    """
    estimate = measured_drift(calibration.history)
    kept = (calibration.anchor,) if estimate is None else (calibration.anchor, *estimate[1:])
    body = ";".join(
        [
            RECORD_PREFIX,
            str(calibration.stamp_tai_ns // NS_PER_S),
            str(calibration.generation),
            str(calibration.aging),
            *(_pack(measurement) for measurement in kept),
        ]
    )
    return f"{body};{zlib.crc32(body.encode('ascii')):08X}".encode("ascii")


def from_record(record: bytes) -> Calibration:
    """Return the calibration of an EEPROM record (``module_id`` empty).

    Raises:
        CalibrationError: If the record is not a valid CELESTIA record.
    """
    try:
        text = record.decode("ascii")
    except UnicodeDecodeError as error:
        raise CalibrationError("record is not ASCII") from error
    body, _, crc = text.rpartition(";")
    parts = body.split(";")
    if parts[0] != RECORD_PREFIX or len(parts) not in (5, 7):
        raise CalibrationError("not a CELESTIA calibration record")
    try:
        expected = int(crc, 16)
        stamp_s, generation, aging = int(parts[1]), int(parts[2]), int(parts[3])
    except ValueError as error:
        raise CalibrationError("invalid record header") from error
    if expected != zlib.crc32(body.encode("ascii")):
        raise CalibrationError("record checksum mismatch")
    anchor = _unpack(parts[4])
    history = (anchor,) if len(parts) == 5 else (_unpack(parts[5]), _unpack(parts[6]))
    return Calibration("", generation, aging, anchor, history, stamp_s * NS_PER_S)
