"""Serial protocol of the RTC module, version 1 (firmware/PROTOCOL.md; D-016, D-017).

USB-CDC, ASCII, one sentence per line, NMEA-like framing::

    $CL<type>,<field>,...*hh

``hh`` is the XOR of every character between ``$`` and ``*``, in upper-case
hexadecimal. Both directions use the same framing. This module only encodes
and decodes sentences (pure functions, no I/O); ``timesource.rtc`` talks to
the port.

Module to host:

* ``H`` hello: protocol major and minor, firmware version, unique identifier,
  flags, generation (counter kept in the RTC's battery-backed registers and
  incremented at each write of the time: a calibration made under another
  generation is stale);
* ``E`` edge: one per 1 Hz edge of the DS3231 (falling edge of SQW, which
  marks the seconds): sequence number, RTC time of the second that begins
  at the edge (seconds since 2000-01-01T00:00:00 on the RTC scale), counter
  of the microcontroller at the edge (µs), temperature (hundredths of °C),
  flags;
* ``P`` pong: token, counter at reception of the ping, counter at emission;
* ``A`` acknowledgement of a command: command letter, token, status, data.

Host to module (sentence type ``Q``): ``H`` hello, ``P`` ping, ``T`` set the
time, ``G`` read and ``A`` write the aging register, ``R`` read and ``W``
write the calibration record of the EEPROM. ``T``, ``A`` and ``W`` are
refused by the firmware without the jumper (status ``NOJUMPER``).

Any incompatible change increments PROTOCOL_MAJOR (AGENTS.md §4).
"""

from collections.abc import Callable
from typing import Final, NamedTuple

PROTOCOL_MAJOR: Final = 1
PROTOCOL_MINOR: Final = 0

FLAG_OSF: Final = 1
"""Oscillator Stop Flag: the RTC stopped at some point (backup battery), its time is lost."""
FLAG_JUMPER: Final = 2
"""Write-enable jumper present (D-017)."""
FLAG_EEPROM: Final = 4
"""AT24C32 EEPROM detected (D-023)."""
FLAG_RTC_ERROR: Final = 8
"""The DS3231 did not answer on the I2C bus for this second."""

STATUS_OK: Final = "OK"
STATUS_NO_JUMPER: Final = "NOJUMPER"
STATUS_BAD_ARGUMENT: Final = "BADARG"
STATUS_I2C: Final = "I2C"
STATUS_NO_EEPROM: Final = "NOEEPROM"
STATUS_EMPTY: Final = "EMPTY"

MAX_RECORD_BYTES: Final = 192
"""Largest calibration record the firmware stores in the EEPROM."""
MAX_LINE_BYTES: Final = 480
"""Longest sentence in either direction (a ``W`` command with a full record)."""
_PREFIX: Final = "CL"
_INT64_MAX: Final = 2**63 - 1


class Hello(NamedTuple):
    """Identity of the module."""

    major: int
    minor: int
    firmware: str
    unique_id: str
    flags: int
    generation: int


class Edge(NamedTuple):
    """One 1 Hz edge of the RTC, timestamped by the microcontroller."""

    sequence: int
    rtc_s: int
    edge_us: int
    temperature_centi_c: int
    flags: int


class Pong(NamedTuple):
    """Answer to a ping: counters of the microcontroller at reception and emission (µs)."""

    token: int
    rx_us: int
    tx_us: int


class Ack(NamedTuple):
    """Outcome of a command."""

    command: str
    token: int
    status: str
    data: str


Sentence = Hello | Edge | Pong | Ack


def checksum(body: str) -> int:
    """Return the XOR of the characters of ``body``."""
    value = 0
    for character in body:
        value ^= ord(character)
    return value & 0xFF


def encode(kind: str, *fields: object) -> bytes:
    """Return the framed sentence ``$CL<kind>,<fields>*hh`` followed by a line feed."""
    body = ",".join([_PREFIX + kind, *(str(field) for field in fields)])
    return f"${body}*{checksum(body):02X}\n".encode("ascii")


def split(line: str) -> list[str] | None:
    """Return the fields of a well-framed sentence (type first), or None.

    None for a bad frame, a bad checksum or another prefix (an NMEA sentence
    of a GPS receiver, for instance).
    """
    text = line.strip()
    if len(text) < 7 or text[0] != "$" or text[-3] != "*":
        return None
    body = text[1:-3]
    try:
        if int(text[-2:], 16) != checksum(body):
            return None
    except ValueError:
        return None
    fields = body.split(",")
    if len(fields[0]) != 3 or not fields[0].startswith(_PREFIX):
        return None
    return [fields[0][2], *fields[1:]]


def _integers(fields: list[str], count: int) -> list[int] | None:
    if len(fields) != count:
        return None
    try:
        values = [int(field) for field in fields]
    except ValueError:
        return None
    if any(abs(value) > _INT64_MAX for value in values):
        return None
    return values


def _edge(rest: list[str]) -> Edge | None:
    values = _integers(rest, 5)
    if values is None or values[0] < 0 or values[2] < 0 or values[4] < 0:
        return None
    return Edge(*values)


def _pong(rest: list[str]) -> Pong | None:
    values = _integers(rest, 3)
    return None if values is None else Pong(*values)


def _hello(rest: list[str]) -> Hello | None:
    if len(rest) != 6 or not rest[3]:
        return None
    numbers = _integers([rest[0], rest[1], rest[4], rest[5]], 4)
    if numbers is None:
        return None
    return Hello(numbers[0], numbers[1], rest[2], rest[3], numbers[2], numbers[3])


def _ack(rest: list[str]) -> Ack | None:
    if len(rest) not in (3, 4) or len(rest[0]) != 1:
        return None
    token = _integers([rest[1]], 1)
    if token is None:
        return None
    return Ack(rest[0], token[0], rest[2], rest[3] if len(rest) == 4 else "")


_PARSERS: Final[dict[str, Callable[[list[str]], Sentence | None]]] = {
    "E": _edge,
    "P": _pong,
    "H": _hello,
    "A": _ack,
}


def parse(line: str) -> Sentence | None:
    """Return the sentence of a line sent by the module, or None if it is not one."""
    fields = split(line)
    if fields is None or fields[0] not in _PARSERS:
        return None
    return _PARSERS[fields[0]](fields[1:])


def hello_request() -> bytes:
    """Ask the module for its identity."""
    return encode("Q", "H")


def ping_request(token: int) -> bytes:
    """Ask for the counters of the microcontroller (mapping to the host counter)."""
    return encode("Q", "P", token)


def set_time_request(token: int, rtc_s: int, at_us: int) -> bytes:
    """Ask that the RTC second ``rtc_s`` begin when the module counter reads ``at_us``."""
    return encode("Q", "T", token, rtc_s, at_us)


def read_aging_request(token: int) -> bytes:
    """Ask for the aging register."""
    return encode("Q", "G", token)


def write_aging_request(token: int, aging: int) -> bytes:
    """Ask to write the aging register (-128 to 127)."""
    return encode("Q", "A", token, aging)


def read_record_request(token: int) -> bytes:
    """Ask for the calibration record of the EEPROM."""
    return encode("Q", "R", token)


def write_record_request(token: int, record: bytes) -> bytes:
    """Ask to store ``record`` in the EEPROM.

    Raises:
        ValueError: If the record is longer than MAX_RECORD_BYTES.
    """
    if len(record) > MAX_RECORD_BYTES:
        raise ValueError(f"record of {len(record)} bytes, limit {MAX_RECORD_BYTES}")
    return encode("Q", "W", token, record.hex().upper())
