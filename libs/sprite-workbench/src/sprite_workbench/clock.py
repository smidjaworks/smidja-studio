"""The one clock the stages stamp what they write with: UTC, ISO 8601, at a precision named."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

Precision = Literal["seconds", "milliseconds"]


def now(precision: Precision = "seconds") -> str:
    """Now in UTC, to the second (a version's ``at``) or the millisecond (a frame's work, which
    two saves in one second must tell apart)."""
    return datetime.now(UTC).isoformat(timespec=precision)
