"""Entry point: ``python -m celestia`` (console prototype until the Dear PyGui interface)."""

import sys

from celestia.app.console import main

if __name__ == "__main__":
    sys.exit(main())
