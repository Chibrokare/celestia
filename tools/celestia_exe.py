"""Entry script of the frozen executable (PyInstaller): same dispatch as ``python -m celestia``."""

import sys

from celestia.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
