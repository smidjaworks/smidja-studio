"""What a turn is recorded as, for a host that keeps agent sessions (docs/adr/0001): the turn's
rows, what it used, how long it took, how it ended and the run's messages. The library only hands
a :class:`TurnRecord` to the host's :class:`Recorder`; what is kept, and where, is the host's.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, TypedDict

from pydantic_ai.messages import ModelMessage
from pydantic_ai.usage import RequestUsage, RunUsage

from .shapes import CallRow


class UsageRow(TypedDict):
    """What a turn used, as a host keeps it."""

    requests: int
    tokens_in: int
    tokens_out: int
    cache_in: int
    searches: int
    cost: float | None


@dataclass(frozen=True)
class Usage:
    """What a turn (or one request) used: requests to the model, tokens in (cache reads among
    them) and out, the provider's own web searches, and PydanticAI's cost estimate in US dollars
    when it knows the model's prices (None when it does not)."""

    requests: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cache_in: int = 0
    searches: int = 0
    cost: float | None = None

    @classmethod
    def of(cls, usage: RunUsage | RequestUsage) -> Usage:
        """From PydanticAI's ``RunUsage`` or ``RequestUsage``."""
        cost = getattr(usage, "cost", None)
        return cls(
            requests=getattr(usage, "requests", 1),
            tokens_in=usage.input_tokens or 0,
            tokens_out=usage.output_tokens or 0,
            cache_in=usage.cache_read_tokens or 0,
            searches=getattr(usage, "web_searches", 0) or 0,
            cost=float(cost) if cost is not None else None,
        )

    def described(self) -> UsageRow:
        return {
            "requests": self.requests,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "cache_in": self.cache_in,
            "searches": self.searches,
            "cost": self.cost,
        }


@dataclass(frozen=True)
class TurnRecord:
    """One turn as it ended. ``ended`` is ``done``, ``stopped``, ``limited`` or ``failed``;
    ``messages`` are PydanticAI's messages of the run (dump them with
    ``ModelMessagesTypeAdapter``)."""

    model: str
    provider: str
    calls: list[CallRow]
    usage: Usage
    ms: int
    ended: str
    text: str = ""
    messages: list[ModelMessage] = field(default_factory=list[ModelMessage])


class Recorder(Protocol):
    """The host's record of a session's turns."""

    def turn(self, record: TurnRecord) -> None: ...
