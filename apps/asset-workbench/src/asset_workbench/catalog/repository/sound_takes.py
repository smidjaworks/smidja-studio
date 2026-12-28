"""The sound effects made for characters' actions, as rows (``catalog/db/sound.py``).

Mixed into ``CatalogRepository``, whose ``add_sound`` and ``let_go_of_sound`` put a take among the
sounds a character makes and take it out again.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import TypedDict, cast

from sqlalchemy import literal_column
from sqlmodel import col, select

from ..db import AnimType, Character, CharacterSound, SoundTake
from .part import RepositoryPart

MAX_HEARD = 1000


class NewSoundTake(TypedDict):
    id: str
    character_id: str
    anim_type_id: str | None
    voice: str | None
    description: str
    asked_seconds: float
    seconds: float
    file: str
    seed: int | None
    checks: dict[str, object]


class SoundTakeRow(NewSoundTake):
    library_id: str | None
    # Whether it is one of the sounds its character makes on that action.
    in_use: bool
    dropped: bool
    created: str


class SoundTakeRepository(RepositoryPart):
    """The sound takes' part of the catalog repository (a mixin; see the module)."""

    def sound_takes(
        self, *, character_id: str | None = None, ids: Collection[str] | None = None
    ) -> list[SoundTakeRow]:
        """The takes, oldest first; a character's, or those of ``ids``, alone when given."""
        # Several are made within a second, so by when each was written down (SQLite's rowid).
        query = select(SoundTake).order_by(literal_column("sound_takes.rowid"))
        if character_id is not None:
            query = query.where(SoundTake.character_id == character_id)
        if ids is not None:
            query = query.where(col(SoundTake.id).in_(list(ids)))
        used = {
            (sound.character_id, sound.anim_type_id, sound.voice, sound.track_ref)
            for sound in self._s.exec(select(CharacterSound)).all()
        }
        return [
            cast(
                "SoundTakeRow",
                {
                    **take.model_dump(),
                    "in_use": (take.character_id, take.anim_type_id, take.voice, take.library_id)
                    in used,
                },
            )
            for take in self._s.exec(query).all()
        ]

    def sound_take(self, take_id: str) -> SoundTakeRow:
        self._get(SoundTake, take_id, "take")
        return self.sound_takes(ids=[take_id])[0]

    def add_sound_take(self, new: NewSoundTake) -> bool:
        """Set a take down; False when its character or its animation was taken out meanwhile."""
        belongs = ((Character, new["character_id"]), (AnimType, new["anim_type_id"]))
        if any(each is not None and self._s.get(table, each) is None for table, each in belongs):
            return False
        self._s.add(SoundTake(**new))
        self._s.flush()
        return True

    def mark_sound_take(
        self, take_id: str, *, dropped: bool | None = None, library_id: str | None = None
    ) -> None:
        take = self._get(SoundTake, take_id, "take")
        take.dropped = take.dropped if dropped is None else dropped
        take.library_id = library_id or take.library_id
        self._s.add(take)
        self._s.flush()
