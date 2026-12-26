"""Tests of celestia.timesource.rtc_protocol (firmware/PROTOCOL.md, version 1)."""

import pytest

from celestia.timesource.rtc_protocol import (
    MAX_RECORD_BYTES,
    Ack,
    Edge,
    Hello,
    Pong,
    checksum,
    encode,
    hello_request,
    parse,
    ping_request,
    read_aging_request,
    read_record_request,
    set_time_request,
    split,
    write_aging_request,
    write_record_request,
)


def _frame(body: str) -> str:
    return f"${body}*{checksum(body):02X}"


def test_framing() -> None:
    # XOR of the characters between $ and *:
    # 0x43 ^ 0x4C = 0x0F; ^ 0x51 = 0x5E; ^ 0x2C = 0x72; ^ 0x48 = 0x3A.
    assert checksum("CLQ,H") == 0x3A
    assert hello_request() == b"$CLQ,H*3A\n"
    assert split("$CLQ,H*3A\r\n") == ["Q", "H"]
    assert split("  $CLQ,H*3a") == ["Q", "H"]  # lower-case checksum accepted


@pytest.mark.parametrize(
    "line",
    [
        "",
        "CLQ,H*3A",  # no dollar
        "$CLQ,H*3B",  # wrong checksum
        "$CLQ,H*ZZ",  # checksum not hexadecimal
        "$CLQ,H3A",  # no star
        "$GNRMC,040000.00,A*00",  # another talker
        _frame("GNGGA,1"),  # well framed, not this protocol
        _frame("CLQQ,1"),  # type of two letters
    ],
)
def test_split_rejects(line: str) -> None:
    assert split(line) is None
    assert parse(line) is None


def test_requests() -> None:
    assert ping_request(7) == encode("Q", "P", 7)
    assert split(set_time_request(3, 851_601_606, 10_750_000).decode()) == [
        "Q", "T", "3", "851601606", "10750000",
    ]  # fmt: skip
    assert split(read_aging_request(4).decode()) == ["Q", "G", "4"]
    assert split(write_aging_request(5, -10).decode()) == ["Q", "A", "5", "-10"]
    assert split(read_record_request(6).decode()) == ["Q", "R", "6"]
    assert split(write_record_request(8, b"CL1;").decode()) == ["Q", "W", "8", "434C313B"]
    with pytest.raises(ValueError, match="limit 192"):
        write_record_request(9, bytes(MAX_RECORD_BYTES + 1))
    assert len(write_record_request(9, bytes(MAX_RECORD_BYTES))) <= 480


def test_parse_sentences() -> None:
    assert parse(_frame("CLH,1,0,1.0.0,E661A4D1234567AB,6,3")) == Hello(
        1, 0, "1.0.0", "E661A4D1234567AB", 6, 3
    )
    assert parse(_frame("CLE,12,851601606,10750000,2725,4")) == Edge(
        12, 851_601_606, 10_750_000, 2725, 4
    )
    assert parse(_frame("CLE,12,851601606,10750000,-350,4")) == Edge(
        12, 851_601_606, 10_750_000, -350, 4
    )
    assert parse(_frame("CLP,7,500000,500040")) == Pong(7, 500_000, 500_040)
    assert parse(_frame("CLA,G,4,OK,-10")) == Ack("G", 4, "OK", "-10")
    assert parse(_frame("CLA,W,8,NOJUMPER")) == Ack("W", 8, "NOJUMPER", "")


@pytest.mark.parametrize(
    "body",
    [
        "CLE,12,851601606,10750000,2725",  # field missing
        "CLE,12,x,10750000,2725,4",  # not a number
        "CLE,-1,851601606,10750000,2725,4",  # negative sequence
        "CLE,1,851601606,-5,2725,4",  # negative counter
        "CLE,1,851601606,5,2725,-1",  # negative flags
        "CLE,1,99999999999999999999,5,2725,0",  # beyond 64 bits
        "CLP,7,500000",
        "CLP,7,a,b",
        "CLH,1,0,1.0.0,,6,3",  # empty identifier
        "CLH,1,0,1.0.0,ID,6",  # generation missing
        "CLH,1,0,1.0.0,ID,x,3",
        "CLA,G,4",  # status missing
        "CLA,GG,4,OK",  # command of two letters
        "CLA,G,x,OK",
        "CLA,G,4,OK,1,2",
        "CLZ,1",  # unknown type
    ],
)
def test_parse_rejects(body: str) -> None:
    assert parse(_frame(body)) is None
