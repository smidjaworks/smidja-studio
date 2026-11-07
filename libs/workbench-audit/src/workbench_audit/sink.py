"""Where entries land: one sink, installed by the host.

Until a host installs one, recording does nothing, so a library can mark its methods
without caring whether anyone keeps the trail (the tests, a command-line run).
"""

from __future__ import annotations

from typing import Protocol

from .context import current
from .model import AuditEntry


class AuditSink(Protocol):
    """Anything audit entries can be kept in. ``record`` must not block for long."""

    def record(self, entry: AuditEntry) -> object: ...


_sink: AuditSink | None = None


def install(sink: AuditSink) -> None:
    global _sink
    _sink = sink


def uninstall(sink: AuditSink | None = None) -> None:
    """Take the sink away; given one, only if it is still the one installed."""
    global _sink
    if sink is None or _sink is sink:
        _sink = None


def installed() -> AuditSink | None:
    return _sink


def record(source: str, action: str, **fields) -> None:
    """Record one entry, filled in from the context; nothing happens without a sink.

    A sink that fails never fails the call it was recording.
    """
    sink = _sink
    if sink is None:
        return
    try:
        # Built inside the guard too: an unknown source or level is a bad entry, not a bad call.
        sink.record(AuditEntry(source=source, action=action, **{**current(), **fields}))
    except Exception:  # noqa: BLE001 -- the trail is never worth a failed request
        pass
