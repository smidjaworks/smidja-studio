"""What a character does that can sound: the animations it has or needs, and what the game already calls
for by name. Read off the loaded catalog; nothing here writes."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from functools import cached_property
from typing import TypedDict, cast

from workbench_voice import LEAST_SECONDS, MOST_SECONDS

from ... import model_prompts
from ...catalog.coverage import coverage
from ...catalog.repository.sounds import SoundRow
from ...catalog.rows import Snapshot

# A character's action: whose, on which animation or, with none, called for by which name.
Action = tuple[str, str | None, str | None]


class Track(TypedDict):
    """A track a character makes on an action that no take of a sound is: from a file, or picked
    among the assets."""

    library_id: str
    # What the assets call it; its id when it is gone from there.
    name: str
    frame: int | None


class ActionRow(TypedDict):
    """An action no sound is written for, with what one would be when nobody says better."""

    character_id: str
    anim_type_id: str | None
    name: str
    description: str
    seconds: float
    plays_seconds: float | None
    tracks: list[Track]


def action_of(sound: SoundRow) -> Action | None:
    if sound["character_id"] is None:
        return None
    on = sound["anim_type_id"]
    return (sound["character_id"], on, None if on else sound["name"])


def about(role: str, description: str, most: int = 80) -> str:
    """Who somebody is, on one line."""
    said = " · ".join(filter(None, (role.strip(), " ".join(description.split()))))
    return said if len(said) <= most else said[: most - 1].rsplit(" ", 1)[0] + "…"


def described(action: str) -> str:
    """What is heard in an action, where nobody said better."""
    return model_prompts.render("sound.effect", action=action)


def lasting(plays: float | None) -> float:
    """How long a sound is asked to be on an animation that plays so long."""
    return 1.0 if plays is None else min(max(plays, LEAST_SECONDS), MOST_SECONDS)


class Actions:
    def __init__(self, snapshot: Snapshot) -> None:
        self._snapshot = snapshot
        self._types = {each["id"]: each for each in snapshot["anim_types"]}
        self._base = {each["id"]: each["variant_of"] for each in snapshot["characters"]}
        self._plays: dict[tuple[str, str], float] = {}
        for row in snapshot["animations"]:
            if row["character_id"] and row["frames"] and row["fps"]:
                key = (row["character_id"], row["anim_type_id"])
                self._plays.setdefault(key, round(row["frames"] / row["fps"], 2))

    def plays(self, character_id: str | None, anim_type_id: str | None) -> float | None:
        """How long an animation plays once: the character's own, its base's, or as its type
        suggests."""
        if character_id is None or anim_type_id is None:
            return None
        for whose in (character_id, self._base.get(character_id)):
            if whose is not None and (whose, anim_type_id) in self._plays:
                return self._plays[whose, anim_type_id]
        suggested = self._types.get(anim_type_id)
        if suggested is None or not suggested["frames"] or not suggested["fps"]:
            return None
        return round(suggested["frames"] / suggested["fps"], 2)

    @cached_property
    def tracks(self) -> dict[Action, list[tuple[str, int | None]]]:
        """The tracks characters make, by the action, each with the frame it starts on."""
        found: dict[Action, list[tuple[str, int | None]]] = {}
        for character in self._snapshot["characters"]:
            for sound in character["sounds"]:
                action = (
                    character["id"],
                    cast("str | None", sound["anim_type_id"]),
                    cast("str | None", sound["voice"]),
                )
                track = (str(sound["track_ref"]), cast("int | None", sound["frame"]))
                found.setdefault(action, []).append(track)
        return found

    def _needed(self) -> Iterable[Action]:
        """The animations each character has or requires itself; what a variation only follows its
        base in sounds as its base does."""
        for base in coverage(self._snapshot)["rows"]:
            for row in (base, *base["variations"]):
                for type_id in self._types:
                    cell = row["cells"].get(type_id)
                    if cell and not cell.get("follows") and not cell.get("not_needed"):
                        yield (row["character_id"], type_id, None)

    def unwritten(self, written: Collection[Action], order: Iterable[str]) -> list[ActionRow]:
        """The actions no sound is written for, the characters in ``order``; ``tracks`` left empty."""
        # By the order of the animations, then the names; each once.
        actions = dict.fromkeys([*self._needed(), *self.tracks])
        place = {character_id: at for at, character_id in enumerate(order)}
        words: dict[str, str] = {}
        rows: list[ActionRow] = []
        for character_id, type_id, voice in sorted(actions, key=lambda each: place[each[0]]):
            if (character_id, type_id, voice) in written:
                continue
            name = self._types[type_id]["name"] if type_id else str(voice)
            plays = self.plays(character_id, type_id)
            rows.append(
                {
                    "character_id": character_id,
                    "anim_type_id": type_id,
                    "name": name,
                    "description": words.setdefault(name, "") or described(name),
                    "seconds": lasting(plays),
                    "plays_seconds": plays,
                    "tracks": [],
                }
            )
            words[name] = rows[-1]["description"]
        return rows
