"""The game's sounds nobody says: which there are and what each still needs, and the person's (or an
agent's) choices about them. What makes them is ``sound_jobs.py`` (ADR 0015).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Invalid, Missing

from ...catalog import family
from ...catalog.repository import CatalogRepository
from ...catalog.repository.sounds import Processing, SoundRow, SoundSent, SoundTakeRow
from ...catalog.rows import Snapshot
from .all_or_none import why_none, written_each
from .sound_actions import (
    Action,
    ActionRow,
    Actions,
    Track,
    about,
    action_of,
    described,
    lasting,
)
from .sound_states import SOUND_STATES, SoundState, SoundWhy, sound_changed, sound_stands

SoundCounts = dict[SoundState, int]


class HeardRow(SoundRow):
    """A sound as its place lists it: whose it is and on what, by name, and where it is."""

    character: str | None
    animation: str | None
    state: SoundState
    why: list[SoundWhy]
    takes: list[SoundTakeRow]


class PlacedRow(HeardRow):
    """A sound with what its action has beside it."""

    # What its character makes on that action that is no take of a sound.
    tracks: list[Track]
    # How long its animation plays once; None for one on no animation.
    plays_seconds: float | None


class Hears(TypedDict):
    """A character as the sounds' place heads its own."""

    character_id: str
    name: str
    about: str


class Heard(TypedDict):
    sounds: list[PlacedRow]
    states: SoundCounts
    characters: list[Hears]
    # What characters do that no sound is written for.
    actions: list[ActionRow]


# What the assets call some tracks, by their ids; one that is gone is not in the answer.
Names = Callable[[list[str]], Mapping[str, str]]


class Use(TypedDict):
    """A take to use, and the frame of its animation it starts on (None: as it starts); left out,
    where the sound starts now."""

    take: str
    frame: NotRequired[int | None]


class _Read:
    """The sounds as they stand, read once."""

    def __init__(self, repo: CatalogRepository) -> None:
        characters = family.in_order(repo.every_character())
        self.characters = characters
        names = {each.id: each.name for each in characters}
        self.names = {
            each.id: family.full_name(each.name, names.get(each.variant_of or ""))
            for each in characters
        }
        self.animations = repo.anim_types_by_id()
        self.sounds = {sound["id"]: sound for sound in repo.sounds()}
        self.takes: dict[str, list[SoundTakeRow]] = {}
        for take in repo.sound_takes():
            self.takes.setdefault(take["sound_id"], []).append(take)

    def row(self, sound: SoundRow) -> HeardRow:
        takes = self.takes.get(sound["id"], [])
        return {
            **sound,
            "character": self.names.get(sound["character_id"] or ""),
            "animation": self.animations.get(sound["anim_type_id"] or ""),
            **sound_stands(sound, takes),
            "takes": takes,
        }

    def called(self, sound: SoundRow) -> str:
        who = self.names.get(sound["character_id"] or "")
        return f"{who} · {sound['name']}" if who else sound["name"]


class SoundService:
    """Reads and choices over one catalog session; ``repo`` is None while there is no catalog."""

    def __init__(self, repo: CatalogRepository | None) -> None:
        self._repo = repo

    def _kept(self) -> CatalogRepository:
        if self._repo is None:
            raise Missing("catalog.missing", "no such {what}", what="sound")
        return self._repo

    # ---- sounds ----------------------------------------------------------------------

    def heard(self, names: Names) -> Heard:
        """Everything the sounds' place shows; ``names`` says what the assets call a track."""
        states: SoundCounts = dict.fromkeys(SOUND_STATES, 0)
        if self._repo is None:
            return {"sounds": [], "states": states, "characters": [], "actions": []}
        read = _Read(self._repo)
        does = Actions(cast("Snapshot", self._repo.load()))
        tracks = _tracks(read, does, names)
        sounds: list[PlacedRow] = []
        written: set[Action] = set()
        for sound in read.sounds.values():
            action = action_of(sound)
            plays = does.plays(sound["character_id"], sound["anim_type_id"])
            placed: PlacedRow = {
                **read.row(sound),
                "tracks": tracks.get(action, []) if action else [],
                "plays_seconds": plays,
            }
            sounds.append(placed)
            states[placed["state"]] += 1
            if action:
                written.add(action)
        actions = does.unwritten(written, [each.id for each in read.characters])
        for row in actions:
            voice = None if row["anim_type_id"] else row["name"]
            row["tracks"] = tracks.get((row["character_id"], row["anim_type_id"], voice), [])
        return {
            "sounds": sounds,
            "states": states,
            "characters": [
                {
                    "character_id": each.id,
                    "name": read.names[each.id],
                    "about": about(each.role, each.description),
                }
                for each in read.characters
            ],
            "actions": actions,
        }

    def write(self, sounds: Sequence[SoundSent], remove: Sequence[str]) -> list[str]:
        """Add, change and take out sounds, all of them or none; the ids written."""
        repo = self._kept()
        does: Actions | None = None
        if any("id" not in sound and sound.get("character_id") for sound in sounds):
            does = Actions(cast("Snapshot", repo.load()))
        animations = repo.anim_types_by_id()
        written, problems = written_each(
            sounds, lambda sound: repo.save_sound(_filled(sound, animations, does)), "sounds"
        )
        for sound_id in remove:
            repo.remove_sound(sound_id)
        if problems:
            raise Invalid(
                "sound.refused",
                "nothing was written: {why}",
                errors=problems,
                why=why_none(problems),
            )
        return written

    def in_states(self, character_id: str | None, states: Collection[SoundState]) -> list[str]:
        """The sounds in some states, a character's alone when it is named, for a job that names
        no sound."""
        read = _Read(self._kept())
        if character_id is not None and character_id not in read.names:
            raise Missing("catalog.missing", "no such {what}", what="character")
        return [
            sound["id"]
            for sound in read.sounds.values()
            if character_id in (None, sound["character_id"]) and read.row(sound)["state"] in states
        ]

    def check_sounds(self, ids: Iterable[str]) -> None:
        """Refuse an id no sound has."""
        read = _Read(self._kept())
        if any(sound_id not in read.sounds for sound_id in ids):
            raise Missing("catalog.missing", "no such {what}", what="sound")

    def to_make(self, ids: Sequence[str]) -> list[HeardRow]:
        """Those of ``ids`` there still are; none is a refusal."""
        read = _Read(self._kept())
        found = [read.row(read.sounds[each]) for each in dict.fromkeys(ids) if each in read.sounds]
        if not found:
            raise Missing("catalog.missing", "no such {what}", what="sound")
        return found

    # ---- processing ------------------------------------------------------------------

    def behind(self, wanted: Mapping[str, Processing]) -> list[tuple[SoundTakeRow, Processing]]:
        """The takes of the sounds in ``wanted`` that were not processed as it says, each with how
        it is to be."""
        if self._repo is None or not wanted:
            return []
        return [
            (take, wanted[take["sound_id"]])
            for take in self._repo.sound_takes()
            if wanted.get(take["sound_id"], take["processing"]) != take["processing"]
        ]

    def processings(self, ids: Collection[str]) -> dict[str, Processing]:
        """How some sounds are to be processed, by their ids; one that is gone is left out."""
        rows = [] if self._repo is None else self._repo.sounds()
        return {row["id"]: row["processing"] for row in rows if row["id"] in ids}

    # ---- takes -----------------------------------------------------------------------

    def take(self, take_id: str) -> SoundTakeRow:
        return self._kept().sound_take(take_id)

    def label_of(self, take: SoundTakeRow) -> str:
        """What a used take is called among the assets: whose sound it is, and which."""
        read = _Read(self._kept())
        # It becomes a file's name, so it holds nothing a path would be cut at.
        return re.sub(r"[\\/]+", " ", read.called(read.sounds[take["sound_id"]]))

    def keep_as(self, take_id: str, library_id: str) -> None:
        """Note the track a take is among the assets."""
        self._kept().keep_sound_take(take_id, library_id)

    def mark(
        self,
        *,
        use: Sequence[Use] = (),
        unuse: Sequence[str] = (),
        drop: Sequence[str] = (),
        undrop: Sequence[str] = (),
    ) -> list[SoundTakeRow]:
        """Use some takes, put some aside, or take either back; the takes as they are now. A sound
        may have several in use, and the game varies between them; using one that fits lets go
        those that no longer do."""
        repo = self._kept()
        for take_id in unuse:
            repo.let_go_of_sound_take(take_id)
        for take_id in undrop:
            repo.drop_sound_take(take_id, dropped=False)
        for take_id in drop:
            repo.drop_sound_take(take_id, dropped=True)
        for each in use:
            self._use(repo, each)
        return repo.sound_takes([*(each["take"] for each in use), *unuse, *drop, *undrop])

    def _use(self, repo: CatalogRepository, use: Use) -> None:
        take = repo.sound_take(use["take"])
        read = _Read(repo)
        sound = read.sounds[take["sound_id"]]
        used = [each for each in read.takes[sound["id"]] if each["in_use"]]
        # Its own place first, when it is in use already; else that of the sound's others.
        starts = [each["frame"] for each in sorted(used, key=lambda each: each["id"] != take["id"])]
        frame = use["frame"] if "frame" in use else next(iter(starts), None)
        repo.use_sound_take(take["id"], frame)
        if not sound_changed(sound, take):
            for other in used:
                if other["id"] != take["id"] and sound_changed(sound, other):
                    repo.let_go_of_sound_take(other["id"])


def _tracks(read: _Read, does: Actions, names: Names) -> dict[Action, list[Track]]:
    """The tracks of each action that no take of a sound on it is."""
    made: dict[Action, set[str | None]] = {}
    for sound in read.sounds.values():
        if action := action_of(sound):
            takes = read.takes.get(sound["id"], [])
            made.setdefault(action, set()).update(take["library_id"] for take in takes)
    others = {
        action: [each for each in tracks if each[0] not in made.get(action, ())]
        for action, tracks in does.tracks.items()
    }
    called = names(list({track for tracks in others.values() for track, _ in tracks}))
    return {
        action: [
            {"library_id": track, "name": called.get(track, track), "frame": frame}
            for track, frame in tracks
        ]
        for action, tracks in others.items()
    }


def _filled(sound: SoundSent, animations: Mapping[str, str], does: Actions | None) -> SoundSent:
    """A new sound of a character's with what nobody said: named after its animation, described by
    what it does, and as long as the animation plays."""
    if "id" in sound or not sound.get("character_id") or does is None:
        return sound
    on = sound.get("anim_type_id")
    name = sound.get("name") or animations.get(on or "", "")
    said = sound.get("description")
    if not said and name:
        said = described(animations.get(on or "", name))
    seconds = sound.get("seconds", lasting(does.plays(sound.get("character_id"), on)))
    return {**sound, "name": name, "description": said or "", "seconds": seconds}
