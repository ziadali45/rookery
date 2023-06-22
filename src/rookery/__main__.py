"""Allow ``python -m rookery`` as an entry point."""

import sys

from rookery.cli import main

if __name__ == "__main__":
    sys.exit(main())
