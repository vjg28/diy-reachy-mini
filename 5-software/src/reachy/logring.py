"""The last few log lines of the `reachy` loggers, in memory (for the app's Dev mode)."""

from __future__ import annotations

import logging
import time
from collections import deque


class LogRing(logging.Handler):
    def __init__(self, size: int = 200, level: int = logging.INFO):
        super().__init__(level)
        self.lines: deque = deque(maxlen=size)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = record.getMessage()
        except Exception:
            msg = str(record.msg)
        self.lines.append({"t": round(record.created, 3), "level": record.levelname,
                           "logger": record.name, "msg": msg})

    def last(self, n: int = 20) -> list[dict]:
        return list(self.lines)[-n:]


_ring: LogRing | None = None


def ring() -> LogRing:
    """The process's ring, attached to the `reachy` logger on first use."""
    global _ring
    if _ring is None:
        _ring = LogRing()
        logging.getLogger("reachy").addHandler(_ring)
    return _ring


__all__ = ["LogRing", "ring"]
