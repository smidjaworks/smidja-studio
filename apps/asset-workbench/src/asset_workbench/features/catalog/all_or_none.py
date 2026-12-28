"""Several things written in one request, all of them or none: every one that cannot be is said, by its
place in what was sent."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

from sprite_workbench.web.errors import Refusal

SentT = TypeVar("SentT")


def written_each(
    sent: Sequence[SentT], write: Callable[[SentT], str], field: str
) -> tuple[list[str], list[dict[str, object]]]:
    """The ids ``write`` gave, and a problem for each thing it refused (``lines.3``). The caller
    refuses the whole when there is a problem, inside the request's session, which then writes
    nothing."""
    written: list[str] = []
    problems: list[dict[str, object]] = []
    for at, each in enumerate(sent):
        try:
            written.append(write(each))
        except Refusal as refused:
            problems.append({**refused.body(), "field": f"{field}.{at}"})
    return written, problems


def why_none(problems: Sequence[dict[str, object]]) -> str:
    return "; ".join(f"{each['field']}: {each['message']}" for each in problems)
