"""The game's sounds nobody says and their takes, as rows (``catalog/db/sound.py``).

Mixed into ``CatalogRepository``. What a sound's state is, is worked out from these in
``features/catalog/sound_states.py``; nothing here decides it.

A take in use of a character's sound is one of the sounds that character makes
(``character_sounds``), so there is where it is written and read; one of nobody's sound is marked on
its own row. A sound that changes hands takes its used takes along.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import NotRequired, TypedDict, cast

from sqlalchemy import literal_column
from sqlmodel import col, select

from sprite_workbench.web.errors import Exists, Invalid

from ..db import AnimType, Character, CharacterSound, Sound, SoundTake
from ..db.base import now
from .mapper import next_position
from .part import RepositoryPart
from .story import within

MAX_SOUND_NAME = 48
# What the voice server takes of one sound.
MAX_HEARD = 1000
MAX_SOUNDS = 2000


class Processing(TypedDict, total=False):
    """What is done to a sound once it is made (``workbench_voice.Processing``), as far as somebody
    chose it."""

    trim: bool
    loop: bool
    fade_in: float
    fade_out: float
    level: float


class ProcessingSent(TypedDict, total=False):
    """A change of it: what is left out stays, and None is nobody's choice any more."""

    trim: bool | None
    loop: bool | None
    fade_in: float | None
    fade_out: float | None
    level: float | None


def processing_after(kept: Processing, sent: ProcessingSent) -> Processing:
    """``kept`` with the change ``sent`` made to it."""
    now_chosen = {name: value for name, value in {**kept, **sent}.items() if value is not None}
    return cast("Processing", now_chosen)


class SoundRow(TypedDict):
    id: str
    character_id: str | None
    anim_type_id: str | None
    name: str
    description: str
    seconds: float
    processing: Processing


class SoundSent(TypedDict):
    """A sound to make or, by its ``id``, to change, keeping what is left out. With no
    ``character_id`` it is nobody's."""

    id: NotRequired[str]
    character_id: NotRequired[str | None]
    anim_type_id: NotRequired[str | None]
    name: NotRequired[str]
    description: NotRequired[str]
    seconds: NotRequired[float]
    processing: NotRequired[ProcessingSent]


class NewSoundTake(TypedDict):
    id: str
    sound_id: str
    description: str
    asked_seconds: float
    seconds: float
    file: str
    original: str
    original_level_db: float | None
    processing: Processing
    seed: int | None
    checks: dict[str, object]


class SoundTakeRow(NewSoundTake):
    library_id: str | None
    in_use: bool
    # The frame of its animation it starts on, while it is in use; None: as the animation starts.
    frame: int | None
    dropped: bool
    created: str


# A character's sound as ``character_sounds`` names it: whose, on which animation or by which name.
_Action = tuple[str, str | None, str | None]


def _action_of(sound: Sound) -> _Action | None:
    if sound.character_id is None:
        return None
    return (sound.character_id, sound.anim_type_id, None if sound.anim_type_id else sound.name)


def _one_line(value: str, most: int, what: str) -> str:
    return within(" ".join(value.split()), most, what)


class SoundRepository(RepositoryPart):
    """The sounds' part of the catalog repository (a mixin; see the module)."""

    # ---- sounds ----------------------------------------------------------------------

    def sounds(self) -> list[SoundRow]:
        """Every sound, in the order they were written."""
        query = select(Sound).order_by(col(Sound.position), literal_column("sounds.rowid"))
        return [
            {
                "id": sound.id,
                "character_id": sound.character_id,
                "anim_type_id": sound.anim_type_id,
                "name": sound.name,
                "description": sound.description,
                "seconds": sound.seconds,
                "processing": cast("Processing", sound.processing),
            }
            for sound in self._s.exec(query).all()
        ]

    def save_sound(self, sent: SoundSent) -> str:
        """Make a sound or change one; its id. One that is changed to be another's, or on another
        action, is made there by the takes it uses."""
        sound = self._sound_to_write(sent.get("id"))
        character_id = sent.get("character_id", sound.character_id)
        anim_type_id = sent.get("anim_type_id", sound.anim_type_id if character_id else None)
        self._refuse_action(character_id, anim_type_id)
        name = _one_line(sent.get("name", sound.name), MAX_SOUND_NAME, "a sound's name")
        said = _one_line(sent.get("description", sound.description), MAX_HEARD, "a description")
        if not name or not said:
            raise Invalid("sound.incomplete", "a sound needs a name and what is heard in it")
        self._refuse_sound_name(sound.id, character_id, name)
        # Only once nothing of it is refused: a row left changed would be written with the next.
        used = [] if not sent.get("id") else self._used(sound)
        for take, _ in used:
            self._let_go(sound, take)
        moved = sound.anim_type_id != anim_type_id
        sound.character_id, sound.anim_type_id = character_id, anim_type_id
        sound.name, sound.description = name, said
        sound.seconds = sent.get("seconds", sound.seconds)
        if "processing" in sent:
            kept = cast("Processing", sound.processing)
            sound.processing = dict(processing_after(kept, sent["processing"]))
        sound.updated = now()
        self._s.add(sound)
        self._s.flush()
        for take, frame in used:
            self._use(sound, take, None if moved else frame)
        return sound.id

    def _sound_to_write(self, sound_id: str | None) -> Sound:
        if sound_id is not None:
            return self._get(Sound, sound_id, "sound")
        held = self._s.exec(select(Sound)).all()
        if len(held) >= MAX_SOUNDS:
            raise Invalid(
                "story.too_many", "at most {max} {things}", max=MAX_SOUNDS, things="sounds"
            )
        return Sound(position=next_position(held), name="", description="", seconds=1.0)

    def _refuse_action(self, character_id: str | None, anim_type_id: str | None) -> None:
        if character_id is not None:
            self._get(Character, character_id, "character")
        if anim_type_id is not None:
            self._get(AnimType, anim_type_id, "animation type")
            if character_id is None:
                raise Invalid(
                    "sound.no_character", "a sound on an animation needs the character it is of"
                )

    def _refuse_sound_name(self, sound_id: str, character_id: str | None, name: str) -> None:
        others = self._s.exec(select(Sound).where(Sound.character_id == character_id)).all()
        if name.casefold() in {each.name.casefold() for each in others if each.id != sound_id}:
            raise Exists("sound.exists", "there is already a sound named {name} there", name=name)

    def remove_sound(self, sound_id: str) -> None:
        """Take a sound out with its takes, and off its character; the files and the tracks stay."""
        sound = self._get(Sound, sound_id, "sound")
        for take, _ in self._used(sound):
            self._let_go(sound, take)
        self._s.delete(sound)
        self._s.flush()

    # ---- takes -----------------------------------------------------------------------

    def sound_takes(self, ids: Collection[str] | None = None) -> list[SoundTakeRow]:
        """The takes, oldest first; those of ``ids`` alone when given."""
        # Several are made within a second, so by when each was written down (SQLite's rowid).
        query = (
            select(SoundTake, Sound)
            .where(SoundTake.sound_id == Sound.id)
            .order_by(literal_column("sound_takes.rowid"))
        )
        if ids is not None:
            query = query.where(col(SoundTake.id).in_(list(ids)))
        made = self._made_by_characters()
        rows: list[SoundTakeRow] = []
        for take, sound in self._s.exec(query).all():
            action = _action_of(sound)
            is_made = (action, take.library_id) in made if action else take.picked
            row: dict[str, object] = take.model_dump(exclude={"picked"})
            row["in_use"] = is_made
            row["frame"] = made.get((action, take.library_id)) if action else None
            rows.append(cast("SoundTakeRow", row))
        return rows

    def sound_take(self, take_id: str) -> SoundTakeRow:
        self._get(SoundTake, take_id, "take")
        return self.sound_takes([take_id])[0]

    def _made_by_characters(self) -> Mapping[tuple[_Action | None, str | None], int | None]:
        """The sounds characters make: whose and which, by which track, from which frame."""
        return {
            ((each.character_id, each.anim_type_id, each.voice), each.track_ref): each.frame
            for each in self._s.exec(select(CharacterSound)).all()
        }

    def add_sound_take(self, new: NewSoundTake) -> bool:
        """Set a take down; False when its sound was taken out meanwhile."""
        if self._s.get(Sound, new["sound_id"]) is None:
            return False
        self._s.add(SoundTake(**{**new, "processing": dict(new["processing"])}))
        self._s.flush()
        return True

    def process_sound_take(
        self, take_id: str, processing: Processing, checks: Mapping[str, object]
    ) -> None:
        """Note that a take's file was made anew from its original; one that is gone is no error."""
        take = self._s.get(SoundTake, take_id)
        if take is None:
            return
        take.processing, take.checks = dict(processing), dict(checks)
        take.seconds = cast("float", checks["seconds"])
        self._s.add(take)
        self._s.flush()

    def keep_sound_take(self, take_id: str, library_id: str) -> None:
        """Note the track a take is among the assets, instead of one that was removed there."""
        take = self._get(SoundTake, take_id, "take")
        sound = self._get(Sound, take.sound_id, "sound")
        frames = [frame for used, frame in self._used(sound) if used.id == take_id]
        self._let_go(sound, take)
        take.library_id = library_id
        for frame in frames:
            self._use(sound, take, frame)
        self._s.add(take)
        self._s.flush()

    def drop_sound_take(self, take_id: str, dropped: bool) -> None:
        """Put a take aside, or take that back; one put aside is not used any more."""
        take = self._get(SoundTake, take_id, "take")
        if dropped:
            self._let_go(self._get(Sound, take.sound_id, "sound"), take)
        take.dropped = dropped
        self._s.add(take)
        self._s.flush()

    def use_sound_take(self, take_id: str, frame: int | None) -> None:
        """Have the game play a take, which has its track; from ``frame`` of its animation."""
        take = self._get(SoundTake, take_id, "take")
        sound = self._get(Sound, take.sound_id, "sound")
        if frame is not None and sound.anim_type_id is None:
            raise Invalid(
                "catalog.sound_frame", "a sound starts on a frame of its animation, from 0"
            )
        self._let_go(sound, take)
        self._use(sound, take, frame)
        take.dropped = False
        self._s.add(take)
        self._s.flush()

    def let_go_of_sound_take(self, take_id: str) -> None:
        """Have the game play a take no more; its track stays."""
        take = self._get(SoundTake, take_id, "take")
        self._let_go(self._get(Sound, take.sound_id, "sound"), take)
        self._s.flush()

    # ---- in use ----------------------------------------------------------------------

    def _rows_of(self, sound: Sound) -> Sequence[CharacterSound]:
        """What its character makes on that action, whatever made each."""
        action = _action_of(sound)
        if action is None:
            return []
        character_id, anim_type_id, voice = action
        return self._s.exec(
            select(CharacterSound).where(
                CharacterSound.character_id == character_id,
                CharacterSound.anim_type_id == anim_type_id,
                CharacterSound.voice == voice,
            )
        ).all()

    def _used(self, sound: Sound) -> list[tuple[SoundTake, int | None]]:
        """The takes a sound uses, each with the frame it starts on."""
        takes = self._s.exec(select(SoundTake).where(SoundTake.sound_id == sound.id)).all()
        if sound.character_id is None:
            return [(take, None) for take in takes if take.picked]
        frames = {row.track_ref: row.frame for row in self._rows_of(sound)}
        return [(take, frames[take.library_id]) for take in takes if take.library_id in frames]

    def _use(self, sound: Sound, take: SoundTake, frame: int | None) -> None:
        action = _action_of(sound)
        if action is None:
            take.picked = True
            self._s.add(take)
        else:
            character_id, anim_type_id, voice = action
            held = select(CharacterSound).where(CharacterSound.character_id == character_id)
            self._s.add(
                CharacterSound(
                    character_id=character_id,
                    anim_type_id=anim_type_id,
                    voice=voice,
                    track_ref=str(take.library_id),
                    frame=frame,
                    position=next_position(self._s.exec(held).all()),
                )
            )
        self._s.flush()

    def _let_go(self, sound: Sound, take: SoundTake) -> None:
        take.picked = False
        self._s.add(take)
        for row in self._rows_of(sound):
            if row.track_ref == take.library_id:
                self._s.delete(row)
        self._s.flush()
