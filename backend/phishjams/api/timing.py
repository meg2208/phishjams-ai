"""Phase timers for request tracing.

Usage:
    with phase("dense_search"):
        ...

Logs one line per phase: `phase=dense_search elapsed_ms=123.4`.
"""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager

logger = logging.getLogger("phishjams.timing")


@contextmanager
def phase(name: str) -> Iterator[None]:
    t0 = time.perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.info("phase=%s elapsed_ms=%.1f", name, elapsed_ms)
