"""What a library sees of a host's activity log."""

from __future__ import annotations

from typing import Protocol

from .model import Event


class EventSink(Protocol):
    """Anything events can be recorded in."""

    def record(self, event: Event) -> object: ...
