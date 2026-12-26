"""Last synchronisation kept across restarts of CELESTIA (D-054).

Without the external RTC, nothing on the PC counts time faithfully across a
reboot except the Windows system clock, which CELESTIA never reads
(AGENTS.md §4). Within one boot session, however, the system keeps a
counter that runs continuously from start-up, sleep and hibernation
included: the interrupt time (``QueryInterruptTime``, 100 ns units, one tick
≈ 15.6 ms) on Windows, ``CLOCK_BOOTTIME`` on Linux. It cannot be set by the
user.

After each synchronisation the anchor (boot session identifier, boot counter
and TAI at the same instant, error bound) is written next to the state file,
signed like it (HMAC-SHA256). At start-up, if the session is the same, the
clock resumes from the anchor with status NON VÉRIFIÉ and an uncertainty
growing at ASSUMED_MONO_DRIFT_PPM; after a reboot no current time can be
derived from it: the clock only shows that instant, frozen (D-059), until a
synchronisation (or the RTC module).

Limits: the HMAC key ships with the free software, so a determined user can
forge an anchor (it is only accepted within the same boot session); the boot
counter's drift is not measured (100 ppm assumed, ≈ 8.6 s per day).
"""

import hashlib
import hmac
import json
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final, NamedTuple

from celestia.timesource.counter import monotonic_ns
from celestia.timesource.ntp import Synchronisation

ANCHOR_FILE_NAME: Final = "celestia-sync.json"
ANCHOR_VERSION: Final = 1
BOOT_COUNTER_RESOLUTION_NS: Final = 16_000_000
"""Bound on the reading error of the boot counter (one Windows clock tick ≈ 15.6 ms)."""
_HMAC_KEY: Final = hashlib.sha256(b"CELESTIA sync anchor v1").digest()
_BOOT_ID_KEY: Final = (
    r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters"
)


class AnchorError(ValueError):
    """Raised for an unreadable, modified or invalid anchor file."""


class Anchor(NamedTuple):
    """Instant of the last synchronisation, on the boot counter.

    Attributes:
        boot_id: Identifier of the boot session.
        boot_ns: Boot counter at the synchronisation instant.
        tai_ns: TAI at that instant.
        error_ns: Error bound at that instant.
    """

    boot_id: str
    boot_ns: int
    tai_ns: int
    error_ns: int


def boot_session_id(platform: str = sys.platform) -> str | None:  # pragma: no cover
    """Return an identifier that changes at every boot, or None if unavailable.

    Windows: the ``BootId`` counter of the registry; Linux: the kernel boot id.
    """
    try:
        if platform == "win32":
            import winreg  # noqa: PLC0415 - Windows only

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _BOOT_ID_KEY) as key:  # type: ignore[attr-defined,unused-ignore]
                value, _ = winreg.QueryValueEx(key, "BootId")  # type: ignore[attr-defined,unused-ignore]
            return f"win:{value}"
        if platform.startswith("linux"):
            return "linux:" + Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return None
    return None


def boot_counter_ns(platform: str = sys.platform) -> int | None:  # pragma: no cover
    """Return the time since boot, sleep included, in ns, or None if unavailable."""
    if platform == "win32":
        import ctypes  # noqa: PLC0415 - Windows only

        value = ctypes.c_ulonglong()
        try:
            ctypes.windll.kernelbase.QueryInterruptTime(ctypes.byref(value))  # type: ignore[attr-defined,unused-ignore]
        except (AttributeError, OSError):
            return None
        return int(value.value) * 100
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    return None


def anchor_from(sync: Synchronisation, mono_now: int, boot_now: int, boot_id: str) -> Anchor:
    """Return the anchor of ``sync``, read on the boot counter now.

    The two counters are compared at the same moment (``mono_now``,
    ``boot_now``); the boot counter's tick is added to the error bound.
    """
    boot_at_sync = boot_now - (mono_now - sync.mono_ns)
    return Anchor(boot_id, boot_at_sync, sync.tai_ns, sync.error_ns + BOOT_COUNTER_RESOLUTION_NS)


def restore(
    anchor: Anchor, boot_id: str | None, boot_now: int | None, mono_now: int
) -> Synchronisation | None:
    """Return the anchor as a synchronisation on the monotonic counter, or None.

    None when the boot session differs (reboot), is unknown, or the boot
    counter went backwards (inconsistent anchor).
    """
    if (
        boot_id is None
        or boot_now is None
        or boot_id != anchor.boot_id
        or boot_now < anchor.boot_ns
    ):
        return None
    elapsed = boot_now - anchor.boot_ns
    return Synchronisation(mono_now - elapsed, anchor.tai_ns, anchor.error_ns, (), ())


def _signature(content: dict[str, Any]) -> str:
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hmac.new(_HMAC_KEY, canonical.encode(), hashlib.sha256).hexdigest()


def serialise(anchor: Anchor) -> str:
    """Return the signed JSON text of ``anchor``."""
    content: dict[str, Any] = {"version": ANCHOR_VERSION, **anchor._asdict()}
    return json.dumps({"content": content, "hmac": _signature(content)}, indent=2) + "\n"


def deserialise(text: str) -> Anchor:
    """Return the anchor of a signed JSON text.

    Raises:
        AnchorError: If the text is unreadable, modified, of another version or invalid.
    """
    try:
        document = json.loads(text)
        content, signature = document["content"], document["hmac"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise AnchorError("unreadable anchor file") from error
    if not isinstance(content, dict) or not isinstance(signature, str):
        raise AnchorError("unreadable anchor file")
    if not hmac.compare_digest(_signature(content), signature):
        raise AnchorError("signature mismatch: anchor file modified")
    if content.get("version") != ANCHOR_VERSION:
        raise AnchorError(f"unknown anchor version {content.get('version')!r}")
    try:
        anchor = Anchor(
            content["boot_id"], content["boot_ns"], content["tai_ns"], content["error_ns"]
        )
    except KeyError as error:
        raise AnchorError(f"missing field {error}") from error
    integers = (anchor.boot_ns, anchor.tai_ns, anchor.error_ns)
    if not isinstance(anchor.boot_id, str) or any(
        isinstance(value, bool) or not isinstance(value, int) for value in integers
    ):
        raise AnchorError("invalid anchor values")
    if anchor.error_ns < 0:
        raise AnchorError("negative error bound")
    return anchor


def load(path: Path) -> Anchor | None:
    """Return the anchor stored at ``path``, or None if absent or invalid."""
    try:
        return deserialise(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, AnchorError):
        return None


def save(path: Path, anchor: Anchor) -> None:
    """Write ``anchor`` atomically (temporary file, then replace).

    Raises:
        OSError: If the file cannot be written.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(serialise(anchor))
        temporary = Path(handle.name)
    temporary.replace(path)


class AnchorKeeper:
    """Saves the anchor after each synchronisation and restores it at start-up."""

    def __init__(
        self,
        path: Path,
        boot_id: Callable[[], str | None] = boot_session_id,
        boot_ns: Callable[[], int | None] = boot_counter_ns,
        monotonic_ns: Callable[[], int] = monotonic_ns,
    ) -> None:
        """Keep the file path and the counters (injectable for tests)."""
        self.path = path
        self._boot_id = boot_id
        self._boot_ns = boot_ns
        self._monotonic_ns = monotonic_ns

    def last(self) -> Anchor | None:
        """Return the stored anchor whatever its boot session, or None if absent or invalid."""
        return load(self.path)

    def restored(self) -> Synchronisation | None:
        """Return the stored synchronisation if it belongs to this boot session."""
        anchor = self.last()
        if anchor is None:
            return None
        return restore(anchor, self._boot_id(), self._boot_ns(), self._monotonic_ns())

    def record(self, sync: Synchronisation) -> bool:
        """Write the anchor of ``sync``; return False when it cannot be written."""
        boot_id, boot_now = self._boot_id(), self._boot_ns()
        mono_now = self._monotonic_ns()
        if boot_id is None or boot_now is None:
            return False
        try:
            save(self.path, anchor_from(sync, mono_now, boot_now, boot_id))
        except OSError:
            return False
        return True
