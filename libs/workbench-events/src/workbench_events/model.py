"""What every event shares: its kind, the moment it happened, and its version.

An event is a flat object, the same in the log file and on the wire: ``kind``, a UTC
``at``, ``v`` (the version of that kind's shape) and the kind's own detail. A field a
model does not declare is kept, so a row written by newer code, or one given an extra
field by hand, comes back out exactly as it went in.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class Event(BaseModel):
    """One thing that happened. A kind is a subclass with a ``kind`` literal; its ``v``
    default is that kind's current version, raised with an upgrader beside it."""

    model_config = ConfigDict(extra="allow")

    kind: str
    at: datetime = Field(default_factory=now)
    v: int = 1

    @field_serializer("at")
    def _at(self, at: datetime) -> str:
        return at.isoformat(timespec="seconds")


class BuildEvent(Event):
    """An event of the build half: it names the frame set it belongs to."""

    set: str | None = None


class UnknownEvent(Event):
    """A row no registered kind can read (a kind from newer code, or a broken row). It is
    never dropped: it is written back exactly as it was found."""

    kind: str = ""
    raw: Any = Field(default=None, exclude=True)
