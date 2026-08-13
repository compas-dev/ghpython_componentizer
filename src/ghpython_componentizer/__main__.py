"""Allow running the componentizer with ``python -m ghpython_componentizer``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
