"""Platform-normalised process measurements."""
from __future__ import annotations

import resource
import sys


def peak_rss_kb() -> int:
    """Maximum resident set size in KiB on Linux and macOS.

    ``ru_maxrss`` is KiB on Linux but bytes on macOS.  Normalising at the
    writer keeps committed effort diagnostics comparable by platform.
    """
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value // 1024 if sys.platform == "darwin" else value
