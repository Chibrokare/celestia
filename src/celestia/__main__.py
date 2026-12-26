"""Entry point: ``python -m celestia``.

Without arguments: the Dear PyGui interface (D-020). With ``--console``,
``--once``, ``--ntp-test``, ``--gps-test``, ``--rtc-test`` or a setting option:
the console prototype. ``--lang fr|en`` chooses the interface language for
this run in both (D-061).
"""

import sys
from collections.abc import Sequence
from typing import Final

CONSOLE_OPTIONS: Final = frozenset(
    {
        "--console",
        "--once",
        "--ntp-test",
        "--gps-test",
        "--rtc-test",
        "--latitude",
        "--longitude",
        "--offset",
        "-h",
        "--help",
    }
)


def main(argv: Sequence[str] | None = None) -> int:
    """Start the interface chosen by the command line; return the exit status."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if any(argument.split("=")[0] in CONSOLE_OPTIONS for argument in arguments):
        from celestia.app import console  # noqa: PLC0415 - loads only the chosen interface

        return console.main([argument for argument in arguments if argument != "--console"])
    from celestia.app import gui  # noqa: PLC0415 - loads only the chosen interface

    return gui.main(language_option(arguments))


def language_option(arguments: Sequence[str]) -> str | None:
    """Return the value of ``--lang`` (``--lang en`` or ``--lang=en``), or None."""
    for index, argument in enumerate(arguments):
        if argument.startswith("--lang="):
            return argument.split("=", 1)[1]
        if argument == "--lang" and index + 1 < len(arguments):
            return arguments[index + 1]
    return None


if __name__ == "__main__":
    sys.exit(main())
