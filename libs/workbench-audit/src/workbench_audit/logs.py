"""The server's own log lines (warnings and worse) as entries of the trail."""

from __future__ import annotations

import logging

from .sink import record


class AuditHandler(logging.Handler):
    """A ``logging`` handler that records each line as a ``server`` entry."""

    def __init__(self, level: int = logging.WARNING) -> None:
        super().__init__(level)

    def emit(self, line: logging.LogRecord) -> None:
        try:
            detail = {"logger": line.name}
            if line.exc_info:
                detail["traceback"] = logging.Formatter().formatException(line.exc_info)[-6000:]
            record(
                "server",
                line.name,
                level="error" if line.levelno >= logging.ERROR else "warn",
                target=line.getMessage()[:300],
                detail=detail,
            )
        except Exception:  # noqa: BLE001
            self.handleError(line)
