"""The voice server's work in its turn on the render line: it is on the same graphics card as
ComfyUI, so the line is what keeps the two apart.

``cast`` makes voices to choose from for a character, ``record`` records lines, ``effect`` makes
sounds nobody says. What they do is ``features/catalog/voice_jobs.py`` and ``sound_jobs.py``; the
line only has to know that they make takes, not pictures,
and :func:`take_left` how one that was cut off goes on.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, TypedDict, cast

CAST = "cast"
RECORD = "record"
EFFECT = "effect"
VOICE_KINDS = (CAST, RECORD, EFFECT)
# What a voice job's item is, and the take it became.
TAKE_KEYS = ("line", "who", "words", "take")
# In a voice job's plan and then its body: the job of the server's it was cut off in.
LEFT_JOB = "left_job"


class MadeTake(TypedDict):
    """A take a job made: of which line (None: a voice to choose; for an effect, which of the
    sounds asked for), and its id."""

    line: str | None
    take: str


class Runner(Protocol):
    """What a line hands its jobs to (:meth:`Line.bind`)."""

    def validate(self, kind: str, body: dict[str, object]) -> None: ...

    def run(
        self, entry_id: str, kind: str, body: dict[str, object], keep: object
    ) -> dict[str, object]: ...


class ByKind:
    """A line's runner made of several: the kinds in ``own`` go to theirs, any other to ``rest``."""

    def __init__(self, rest: Runner, own: Mapping[str, Runner]) -> None:
        self._rest = rest
        self._own = own

    def validate(self, kind: str, body: dict[str, object]) -> None:
        self._own.get(kind, self._rest).validate(kind, body)

    def run(
        self, entry_id: str, kind: str, body: dict[str, object], keep: object
    ) -> dict[str, object]:
        return self._own.get(kind, self._rest).run(entry_id, kind, body, keep)


def takes_of(entry: Mapping[str, object]) -> list[MadeTake]:
    """What a voice job has made: before a restart (``made_takes``, in its body) and since."""
    body = cast("Mapping[str, object]", entry.get("body") or {})
    items = cast("Sequence[Mapping[str, object]]", entry.get("items") or [])
    earlier = cast("list[MadeTake]", body.get("made_takes") or [])
    since: list[MadeTake] = [
        {"line": cast("str | None", item.get("line")), "take": str(item["take"])}
        for item in items
        if item.get("take")
    ]
    return [*earlier, *since]


def take_left(entry: dict[str, object]) -> dict[str, object] | None:
    """Have a voice job that was cut off go on with what it had not made; its answer when nothing
    is left (as :meth:`Line.resume_as`)."""
    items = cast("Sequence[Mapping[str, object]]", entry.get("items") or [])
    made = takes_of(entry)
    if items and all(item.get("take") for item in items):
        return {"takes": [one["take"] for one in made]}
    plan = cast("Mapping[str, object]", entry.get("plan") or {})
    body = cast("dict[str, object]", entry["body"])
    entry["body"] = {**body, "made_takes": made, LEFT_JOB: plan.get(LEFT_JOB)}
    entry["items"] = []
    return None
