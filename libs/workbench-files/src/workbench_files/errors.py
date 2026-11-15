"""Why a file is refused, and a registry that cannot be built.

A refusal carries the facts (the file's name, the kind in question, the limit), so a host can
say no in its own words and codes; the English here is for a traceback, not for a person.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .kinds import Kind


class Reason(StrEnum):
    """Why a file is refused: a closed set a host maps to its own sentences."""

    # Neither its bytes nor its name say a kind the registry holds.
    NOT_ACCEPTED = "not_accepted"
    # It is a kind the registry holds, and that kind is not allowed here.
    NOT_ALLOWED = "not_allowed"
    # Larger than its kind's limit.
    TOO_LARGE = "too_large"
    # Nothing to read: no bytes, or text that is not base64.
    UNREADABLE = "unreadable"
    # Its name says a kind, and its bytes are not that kind nor any other one held.
    MISMATCH = "mismatch"
    # The bytes look right, and the kind's probe could not read them.
    PROBE_FAILED = "probe_failed"


class Refused(Exception):
    """A file a registry does not take: ``reason``, the file's ``name``, the ``kind`` it was
    judged as (None when it is none) and the ``limit`` in bytes it was held to (None when the
    refusal is not about size)."""

    def __init__(
        self, reason: Reason, name: str, kind: Kind | None = None, limit: int | None = None
    ) -> None:
        super().__init__(f"{name!r} is refused: {reason.value}")
        self.reason = reason
        self.name = name
        self.kind = kind
        self.limit = limit


class BadRegistry(ValueError):
    """A registry that contradicts itself (an id twice, a suffix two kinds claim), or a
    narrowing that names a kind it does not hold."""
