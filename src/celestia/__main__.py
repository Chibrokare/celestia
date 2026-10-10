"""Entry point: ``python -m celestia``.

Without arguments: the Dear PyGui interface (D-020). With ``--console``,
``--once``, ``--ntp-test`` or a setting option: the console prototype.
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

    return gui.main()


if __name__ == "__main__":
    sys.exit(main())
