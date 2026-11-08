"""One line of the audit trail."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TypedDict

LEVELS = ("info", "warn", "error")
# Where an entry comes from: a request the page made, a call out to ComfyUI or the
# writer's model, a job running in the background, or the server's own log.
SOURCES = ("request", "comfy", "llm", "job", "server")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class EntryFields(TypedDict, total=False):
    """What a mark says of an entry; the context's fields and the time are filled in."""

    level: str
    target: str | None
    status: str | None
    duration_ms: int | None
    detail: dict[str, object]


@dataclass(frozen=True)
class AuditEntry:
    """What happened, where, how it ended and how long it took.

    ``action`` names what ran (a route template, ``ComfyService.queue``); ``target`` is what it
    ran on, in a few words. ``project``, ``request_id`` and ``job_id`` come from the context the
    call ran in, so a ComfyUI call made by a render is filed under that render.
    """

    source: str
    action: str
    level: str = "info"
    target: str | None = None
    status: str | None = None
    duration_ms: int | None = None
    project: str | None = None
    request_id: str | None = None
    job_id: str | None = None
    detail: dict[str, object] = field(default_factory=dict[str, object])
    at: str = field(default_factory=now)

    def __post_init__(self) -> None:
        if self.level not in LEVELS:
            raise ValueError(f"level must be one of {', '.join(LEVELS)}")
        if self.source not in SOURCES:
            raise ValueError(f"source must be one of {', '.join(SOURCES)}")

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
