"""The time stamps the app writes into its JSON files, and the day one fell on.

The catalog's rows are stamped by ``catalog.db.base.now`` instead (``...Z``); both read
back with ``datetime.fromisoformat``.
"""

from __future__ import annotations

from datetime import datetime, timezone


def now() -> str:
    """An ISO-8601 UTC stamp to the second (``...+00:00``)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def day_of(stamp: str) -> str | None:
    """The local calendar day of a UTC timestamp, as YYYY-MM-DD; None when it is no timestamp."""
    try:
        return datetime.fromisoformat(stamp).astimezone().date().isoformat()
    except (TypeError, ValueError):
        return None
