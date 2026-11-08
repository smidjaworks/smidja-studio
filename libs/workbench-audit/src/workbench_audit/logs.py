"""The server's own log lines (warnings and worse) as entries of the trail."""

from __future__ import annotations

import logging

from .sink import record as write_entry


class AuditHandler(logging.Handler):
    """A ``logging`` handler that records each line as a ``server`` entry."""

    def __init__(self, level: int = logging.WARNING) -> None:
        super().__init__(level)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            detail: dict[str, object] = {"logger": record.name}
            if record.exc_info:
                detail["traceback"] = logging.Formatter().formatException(record.exc_info)[-6000:]
            write_entry(
                "server",
                record.name,
                level="error" if record.levelno >= logging.ERROR else "warn",
                target=record.getMessage()[:300],
                detail=detail,
            )
        except Exception:  # noqa: BLE001
            self.handleError(record)
