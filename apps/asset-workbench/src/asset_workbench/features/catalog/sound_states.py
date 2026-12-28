"""Where a sound is, worked out from what it asks for and the takes made of it, as a spoken line's
state is (``voice_lines.py``)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, TypedDict

from ...catalog.repository.sounds import SoundRow, SoundTakeRow

# Nothing is made of it, there are takes and none that fits is in use, one is, or what it has was
# made from another description or for another length.
SoundState = Literal["to_make", "to_pick", "ready", "stale"]
SoundWhy = Literal["description", "seconds"]
SOUND_STATES: tuple[SoundState, ...] = ("to_make", "to_pick", "ready", "stale")


class SoundStands(TypedDict):
    state: SoundState
    # What changed since what it has was made.
    why: list[SoundWhy]


def sound_changed(sound: SoundRow, take: SoundTakeRow) -> list[SoundWhy]:
    """What of ``sound`` is no longer what ``take`` was made from."""
    found: list[SoundWhy] = []
    if sound["description"] != take["description"]:
        found.append("description")
    if sound["seconds"] != take["asked_seconds"]:
        found.append("seconds")
    return found


def sound_stands(sound: SoundRow, takes: Sequence[SoundTakeRow]) -> SoundStands:
    live = [take for take in takes if not take["dropped"]]
    if not live:
        return {"state": "to_make", "why": []}
    differs = {take["id"]: sound_changed(sound, take) for take in live}
    used = [take["id"] for take in live if take["in_use"]]
    fitting = {take_id for take_id, why in differs.items() if not why}
    # What fits waits to be heard also while an older take, which no longer does, is in use.
    if fitting and not fitting.intersection(used):
        return {"state": "to_pick", "why": []}
    why: list[SoundWhy] = [w for take_id in used or differs for w in differs[take_id]]
    if why:
        return {"state": "stale", "why": list(dict.fromkeys(why))}
    return {"state": "ready", "why": []}
