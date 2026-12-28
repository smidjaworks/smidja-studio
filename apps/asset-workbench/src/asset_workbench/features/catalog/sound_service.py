"""The sound effects of a character's actions: what one is described as at first, and a person's
choices about the takes made. What makes them is ``sound_jobs.py`` (ADR 0015).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import TypedDict

from sprite_workbench.web.errors import Invalid, Missing

from ... import model_prompts
from ...catalog.repository import CatalogRepository
from ...catalog.repository.sound_takes import SoundTakeRow

# How long an action's sound is asked to be at first: a jump, a hit, a step.
FIRST_SECONDS = 1.0


class Action(TypedDict):
    """What a sound is for: an animation by its type, or a sound called by a name."""

    anim_type_id: str | None
    voice: str | None


class Draft(Action):
    """What an action's sound is described as until somebody writes better."""

    action: str
    description: str
    seconds: float


class SoundService:
    def __init__(self, repo: CatalogRepository | None) -> None:
        self._repo = repo

    def takes(self, character_id: str | None = None) -> list[SoundTakeRow]:
        return [] if self._repo is None else self._repo.sound_takes(character_id=character_id)

    def take(self, take_id: str) -> SoundTakeRow:
        return self._kept().sound_take(take_id)

    def who_is(self, character_id: str) -> str:
        """A character's name."""
        found = {each.id: each.name for each in self._kept().every_character()}
        if character_id not in found:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return found[character_id]

    def named(self, actions: Iterable[Action]) -> list[str]:
        """What each action is called; refuses one that is none or gone."""
        types = self._kept().anim_types_by_id()
        return [_name_of(action, types) for action in actions]

    def drafts(self, character_id: str, actions: Sequence[Action]) -> list[Draft]:
        self.who_is(character_id)
        return [
            {
                "anim_type_id": action["anim_type_id"],
                "voice": action["voice"],
                "action": name,
                "description": model_prompts.render("sound.effect", action=name),
                "seconds": FIRST_SECONDS,
            }
            for action, name in zip(actions, self.named(actions), strict=True)
        ]

    # ---- takes -----------------------------------------------------------------------

    def label_of(self, take: SoundTakeRow) -> str:
        """What a used take is called among the assets: who makes it, and doing what."""
        (action,) = self.named([_action_of(take)])
        # It becomes a file's name, so it holds nothing a path would be cut at.
        return re.sub(r"[\\/]+", " ", f"{self.who_is(take['character_id'])} · {action}")

    def keep_as(self, take_id: str, library_id: str) -> None:
        """Note the track a take is among the assets, instead of one that was removed there."""
        repo = self._kept()
        take = repo.sound_take(take_id)
        if take["in_use"]:
            repo.let_go_of_sound(take["character_id"], _sound_of(take, None))
        repo.mark_sound_take(take_id, library_id=library_id)

    def mark(
        self,
        *,
        use: Mapping[str, int | None],
        unuse: Sequence[str] = (),
        drop: Sequence[str] = (),
        undrop: Sequence[str] = (),
    ) -> list[SoundTakeRow]:
        """Have the character make some takes, each from a frame of its animation or as it starts;
        put some aside, or take either back. An action may have several in use: the game varies
        between them. The takes as they are now."""
        repo = self._kept()
        for take_id in (*unuse, *drop):
            take = repo.sound_take(take_id)
            if take["in_use"]:
                repo.let_go_of_sound(take["character_id"], _sound_of(take, None))
        for take_id in undrop:
            repo.mark_sound_take(take_id, dropped=False)
        for take_id in drop:
            repo.mark_sound_take(take_id, dropped=True)
        for take_id, frame in use.items():
            take = repo.sound_take(take_id)
            repo.add_sound(take["character_id"], _sound_of(take, frame))
            repo.mark_sound_take(take_id, dropped=False)
        return repo.sound_takes(ids=[*use, *unuse, *drop, *undrop])

    def _kept(self) -> CatalogRepository:
        if self._repo is None:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return self._repo


def _action_of(take: SoundTakeRow) -> Action:
    return {"anim_type_id": take["anim_type_id"], "voice": take["voice"]}


def _sound_of(take: SoundTakeRow, frame: int | None) -> dict[str, object]:
    return {**_action_of(take), "track_ref": take["library_id"], "frame": frame}


def _name_of(action: Action, types: Mapping[str, str]) -> str:
    anim_type_id, voice = action["anim_type_id"], " ".join((action["voice"] or "").split())
    if (anim_type_id is None) == (not voice):
        raise Invalid("catalog.sound_action", "a sound is an animation's or a voice line's")
    if anim_type_id is None:
        return voice
    if anim_type_id not in types:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    return types[anim_type_id]
