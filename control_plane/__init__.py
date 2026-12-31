"""The factory's own code. It needs nothing but Python."""

import sys

OLDEST_PYTHON = (3, 12)

if sys.version_info < OLDEST_PYTHON:
    raise RuntimeError("the control plane needs Python 3.12 or newer")
