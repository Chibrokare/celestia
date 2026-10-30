"""Tests of celestia.timesource.anchor (last synchronisation kept across runs, D-054)."""

import json
from pathlib import Path

import pytest

from celestia.astro.constants import NS_PER_S
from celestia.timesource import anchor as anchor_module
from celestia.timesource.anchor import (
    BOOT_COUNTER_RESOLUTION_NS,
    Anchor,
    AnchorError,
    AnchorKeeper,
    anchor_from,
    deserialise,
    load,
    restore,
    save,
    serialise,
)
from celestia.timesource.clock import ClockStatus, ReferenceClock
from celestia.timesource.ntp import Synchronisation

TAI = 1_791_504_037 * NS_PER_S
SYNC = Synchronisation(50 * NS_PER_S, TAI, 120_000_000, ("a",), ())


def test_anchor_from_and_restore_round_trip() -> None:
    # Read 10 s after the sync: monotonic 60 s, boot counter 3600 s.
    anchor = anchor_from(SYNC, 60 * NS_PER_S, 3600 * NS_PER_S, "boot-1")
    assert anchor == Anchor(
        "boot-1", 3590 * NS_PER_S, TAI, 120_000_000 + BOOT_COUNTER_RESOLUTION_NS
    )
    # New run of the same session: 2 h later on the boot counter, monotonic restarted at 5 s.
    restored = restore(anchor, "boot-1", (3590 + 7200) * NS_PER_S, 5 * NS_PER_S)
    assert restored == Synchronisation((5 - 7200) * NS_PER_S, TAI, anchor.error_ns, (), ())


@pytest.mark.parametrize(
    ("boot_id", "boot_now"),
    [("boot-2", 4000 * NS_PER_S), (None, 4000 * NS_PER_S), ("boot-1", None), ("boot-1", 10)],
)
def test_restore_refused(boot_id: str | None, boot_now: int | None) -> None:
    anchor = Anchor("boot-1", 3590 * NS_PER_S, TAI, 1)
    assert restore(anchor, boot_id, boot_now, 0) is None


def test_serialisation_and_tampering(tmp_path: Path) -> None:
    anchor = Anchor("win:42", 123, TAI, 136_000_000)
    assert deserialise(serialise(anchor)) == anchor
    path = tmp_path / "celestia-sync.json"
    save(path, anchor)
    assert load(path) == anchor
    document = json.loads(path.read_text(encoding="utf-8"))
    document["content"]["tai_ns"] += NS_PER_S  # someone moves the time by 1 s
    path.write_text(json.dumps(document), encoding="utf-8")
    assert load(path) is None
    assert load(tmp_path / "absent.json") is None


def _signed(content: dict[str, object]) -> str:
    return json.dumps({"content": content, "hmac": anchor_module._signature(content)})


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "unreadable"),
        ('{"content": [], "hmac": "x"}', "unreadable"),
        (_signed({"version": 9}), "unknown anchor version"),
        (_signed({"version": 1, "boot_id": "b"}), "missing field"),
        (
            _signed({"version": 1, "boot_id": "b", "boot_ns": 1.5, "tai_ns": 1, "error_ns": 1}),
            "invalid",
        ),
        (
            _signed({"version": 1, "boot_id": "b", "boot_ns": True, "tai_ns": 1, "error_ns": 1}),
            "invalid",
        ),
        (
            _signed({"version": 1, "boot_id": 3, "boot_ns": 1, "tai_ns": 1, "error_ns": 1}),
            "invalid",
        ),
        (
            _signed({"version": 1, "boot_id": "b", "boot_ns": 1, "tai_ns": 1, "error_ns": -1}),
            "negative",
        ),
    ],
)
def test_invalid_files(text: str, message: str) -> None:
    with pytest.raises(AnchorError, match=message):
        deserialise(text)


def test_keeper_records_and_restores(tmp_path: Path) -> None:
    counters = {"boot": 3600 * NS_PER_S, "mono": 60 * NS_PER_S}
    keeper = AnchorKeeper(
        tmp_path / "celestia-sync.json",
        lambda: "boot-1",
        lambda: counters["boot"],
        lambda: counters["mono"],
    )
    assert keeper.restored() is None
    assert keeper.record(SYNC)
    # Restart 1 h later: the clock resumes, NON VÉRIFIÉ, uncertainty grown by 100 ppm.
    counters["boot"] += 3600 * NS_PER_S
    counters["mono"] = 2 * NS_PER_S
    restored = keeper.restored()
    assert restored is not None
    clock = ReferenceClock(lambda: counters["mono"])
    clock.restore(restored)
    reading = clock.read()
    assert reading.status is ClockStatus.UNVERIFIED
    assert reading.restored
    assert reading.tai_ns == TAI + (3600 + 10) * NS_PER_S
    assert reading.uncertainty_ns == 136_000_000 + 3610 * NS_PER_S * 100 // 1_000_000
    # A real synchronisation of this run takes over.
    clock.apply(Synchronisation(counters["mono"], TAI + 3610 * NS_PER_S, 100_000_000, ("a",), ()))
    assert clock.read().status is ClockStatus.SYNCHRONISED
    assert not clock.read().restored


def test_keeper_without_counters(tmp_path: Path) -> None:
    assert not AnchorKeeper(tmp_path / "a.json", lambda: None, lambda: 1, lambda: 1).record(SYNC)
    assert not AnchorKeeper(tmp_path / "a.json", lambda: "b", lambda: None, lambda: 1).record(SYNC)
    blocked = tmp_path / "file"
    blocked.write_text("x")
    keeper = AnchorKeeper(blocked / "a.json", lambda: "b", lambda: 1, lambda: 1)
    assert not keeper.record(SYNC)  # parent is a file: cannot write


def test_keeper_last_anchor_after_reboot(tmp_path: Path) -> None:
    keeper = AnchorKeeper(
        tmp_path / "celestia-sync.json", lambda: "boot-1", lambda: 3600 * NS_PER_S, lambda: 0
    )
    assert keeper.last() is None
    assert keeper.record(SYNC)
    rebooted = AnchorKeeper(keeper.path, lambda: "boot-2", lambda: 60 * NS_PER_S, lambda: 0)
    assert rebooted.restored() is None
    last = rebooted.last()
    assert last is not None
    assert (last.tai_ns, last.error_ns) == (TAI, 120_000_000 + BOOT_COUNTER_RESOLUTION_NS)
