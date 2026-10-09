"""Guard for AGENTS.md §4: the application never reads the system clock."""

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
FORBIDDEN = re.compile(
    r"\btime\.(time|time_ns|localtime|gmtime|ctime|strftime)\s*\("
    r"|\b(datetime|date)\.(now|utcnow|today)\s*\("
    r"|\bfrom\s+time\s+import\s+.*\b(time|time_ns|localtime|gmtime)\b"
)


def test_no_system_clock_reads() -> None:
    offenders = [
        f"{path.relative_to(SRC)}:{number}: {line.strip()}"
        for path in SRC.rglob("*.py")
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if FORBIDDEN.search(line)
    ]
    assert offenders == []
