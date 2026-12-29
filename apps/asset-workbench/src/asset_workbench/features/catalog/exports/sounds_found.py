"""Which sounds the catalog has for a game: what its characters make on their actions, nobody's
sounds, and the lines recorded. Which of them go, and what their files are, is ``sounds.py``."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple, TypedDict, cast

from workbench_export import slug

from ....catalog import family
from ....catalog.repository.sounds import SoundRow, SoundTakeRow
from ....catalog.rows import CharacterRow, Snapshot
from ..catalog_service import SoundsRead
from ..voice_service import RecordedLine
from . import marks
from .families import Place
from .sounds_json import NOBODY, Member, Shelf

SOUND_FOLDER, VOICE_FOLDER = "sounds", "voices"


@dataclass(frozen=True)
class SoundSource:
    """What the catalog holds of sounds and lines, where a track's file is (None: it is gone), and
    the ids ticked; ``only`` None takes the plan's own ticks."""

    rows: list[SoundRow]
    takes: list[SoundTakeRow]
    file_of: Callable[[str], Path | None]
    only: Collection[str] | None = None
    # Every line there is, in the story's order, those with nothing recorded too.
    lines: list[RecordedLine] = field(default_factory=list[RecordedLine])


def source_of(
    read: SoundsRead,
    entry_of: Callable[[str], Mapping[str, object] | None],
    only: Collection[str] | None = None,
) -> SoundSource:
    """What an export takes of the sounds and lines ``read``, each track's file by its entry in the
    assets."""

    def file_of(track: str) -> Path | None:
        entry = entry_of(track)
        file = Path(str(entry["file"])) if entry and entry.get("file") else None
        return file if file is not None and file.is_file() else None

    return SoundSource(read.rows, read.takes, file_of, only, read.lines)


class ToPick(TypedDict):
    """How many sounds, and how many lines, have takes to pick from and use none."""

    sounds: int
    lines: int


class SheetSeen(NamedTuple):
    """A sheet of an animation, and how many frames it plays."""

    id: str
    frames: int


# The sheets that can be written of each character's animation.
Sheets = Mapping[tuple[str, str], list[SheetSeen]]


class _Made(TypedDict):
    """A row of ``character_sounds`` as the snapshot holds it."""

    anim_type_id: str | None
    voice: str | None
    track_ref: str
    frame: int | None
    gain_db: float


@dataclass(frozen=True)
class FoundSound:
    """One sound: whose, and its action or its dialog (``group``, a name a file can have) or what
    the game calls it by."""

    shelf: Shelf
    member: Member
    group: str
    name: str
    owner: str
    tracks: list[str]
    says: marks.Marks
    frame: int | None = None
    gain_db: float = 0.0
    sheets: list[SheetSeen] = field(default_factory=list[SheetSeen])
    # The line it is, for one somebody says, and by whom (``fox/fire``).
    line: RecordedLine | None = None
    speaker: str = ""

    @property
    def id(self) -> str:
        """Its path in the game's folder, no ending."""
        if self.shelf == "game":
            return f"{SOUND_FOLDER}/game/{self.name}"
        if self.shelf == "dialogs":
            return f"{VOICE_FOLDER}/dialogs/{self.group}/{self.name}"
        spoken = self.shelf == "lines"
        folder = f"{VOICE_FOLDER}/lines" if spoken else f"{SOUND_FOLDER}/characters"
        return "/".join(filter(None, (folder, *self.member, self.name)))


def member_of(place: Place) -> Member:
    return (
        slug(place["character"], "owner"),
        slug(place["variation"], "variation") if place["is_variation"] else "",
    )


def action_name(names: Mapping[str, str], type_id: str) -> str:
    return slug(names.get(type_id, ""), "sound")


def _tracks(tracks: list[str]) -> list[str]:
    return list(dict.fromkeys(tracks))


class Finding:
    """The sounds of the characters in ``places``, nobody's, and the lines of ``places`` and of
    every dialog: a dialog goes whole, whoever of the family (``kin``) speaks in it."""

    def __init__(
        self,
        snapshot: Snapshot,
        kin: Mapping[str, Place],
        places: Mapping[str, Place],
        source: SoundSource,
        sheets: Sheets,
    ) -> None:
        self._characters = {each["id"]: each for each in snapshot["characters"]}
        self._names = {each["id"]: each["name"] for each in snapshot["anim_types"]}
        self._kin = kin
        self._places = places
        self._source = source
        self._sheets = sheets
        self.dialogs = _dialogs(source.lines)

    def all(self) -> Iterator[FoundSound]:
        for character_id, character in self._characters.items():
            if character_id in self._places:
                yield from self._on_actions(character)
                yield from self._named(character)
        yield from self._nobodys()
        yield from self._lines()

    def to_pick(self) -> ToPick:
        live = {take["sound_id"] for take in self._source.takes if not take["dropped"]}
        used = {take["sound_id"] for take in self._source.takes if take["in_use"]}
        whose = [row["character_id"] for row in self._source.rows if row["id"] in live - used]
        sounds = sum(1 for each in whose if each is None or each in self._places)
        lines = [line for line in self._source.lines if line["to_pick"]]
        return {"sounds": sounds, "lines": sum(1 for line in lines if self._goes(line))}

    # ---- what a character makes ------------------------------------------------------

    def _on_actions(self, character: CharacterRow) -> Iterator[FoundSound]:
        place = self._places[character["id"]]
        by_action: dict[str, list[_Made]] = defaultdict(list)
        for made in _made_by(character):
            if made["anim_type_id"]:
                by_action[made["anim_type_id"]].append(made)
        for type_id, made in by_action.items():
            if type_id not in place.get("not_needed", []):
                yield from self._on_action(character, place, type_id, made)

    def _on_action(
        self, character: CharacterRow, place: Place, type_id: str, made: list[_Made]
    ) -> Iterator[FoundSound]:
        """A character's sounds on one animation: one for each frame they start on, the first of
        them named as the animation is."""
        action = action_name(self._names, type_id)
        by_frame: dict[int, list[_Made]] = defaultdict(list)
        for each in made:
            by_frame[each["frame"] or 0].append(each)
        first = min(by_frame)
        for frame, takes in sorted(by_frame.items()):
            yield FoundSound(
                "actions",
                member_of(place),
                action,
                action if frame == first else f"{action}_at_{frame}",
                self._full_name(character["id"]),
                _tracks([each["track_ref"] for each in takes]),
                {"character": character["id"], "action": type_id},
                frame=frame,
                # One file plays them all, so they are as loud as the first of them.
                gain_db=takes[0]["gain_db"],
                sheets=self._sheets_of(character["id"], place, type_id),
            )

    def _sheets_of(self, character_id: str, place: Place, type_id: str) -> list[SheetSeen]:
        """Its own sheets of the animation, else its base's where it follows that."""
        base = place.get("base_id") if type_id in place.get("follows", []) else None
        return self._sheets.get((character_id, type_id)) or self._sheets.get(
            (base or "", type_id), []
        )

    def _named(self, character: CharacterRow) -> Iterator[FoundSound]:
        """What the game calls for by name, on no animation."""
        by_name: dict[str, list[_Made]] = defaultdict(list)
        for made in _made_by(character):
            if made["voice"]:
                by_name[made["voice"]].append(made)
        for name, takes in by_name.items():
            yield FoundSound(
                "named",
                member_of(self._places[character["id"]]),
                "",
                slug(name, "sound"),
                self._full_name(character["id"]),
                _tracks([each["track_ref"] for each in takes]),
                {"character": character["id"]},
                gain_db=takes[0]["gain_db"],
            )

    def _full_name(self, character_id: str) -> str:
        name, place = self._characters[character_id]["name"], self._kin.get(character_id)
        if place is not None and place["is_variation"]:
            return family.full_name(name, place["character"])
        return name

    # ---- nobody's --------------------------------------------------------------------

    def _nobodys(self) -> Iterator[FoundSound]:
        used: dict[str, list[str]] = defaultdict(list)
        for take in self._source.takes:
            if take["in_use"] and take["library_id"]:
                used[take["sound_id"]].append(take["library_id"])
        for sound in self._source.rows:
            if sound["character_id"] is None and sound["id"] in used:
                name, tracks = slug(sound["name"], "sound"), _tracks(used[sound["id"]])
                yield FoundSound("game", NOBODY, "", name, "", tracks, {"sound": sound["id"]})

    # ---- the lines -------------------------------------------------------------------

    def _goes(self, line: RecordedLine) -> bool:
        whose = self._kin if line["dialog_id"] else self._places
        return line["character_id"] in whose

    def _lines(self) -> Iterator[FoundSound]:
        for line in self._source.lines:
            if not line["tracks"] or not self._goes(line):
                continue
            member = member_of(self._kin[line["character_id"]])
            dialog_id = line["dialog_id"]
            says = {"character": line["character_id"], "line": line["id"]}
            yield FoundSound(
                "dialogs" if dialog_id else "lines",
                NOBODY if dialog_id else member,
                self.dialogs[dialog_id] if dialog_id else "",
                line["id"] if dialog_id else slug(line["name"], "line"),
                self._full_name(line["character_id"]),
                _tracks(line["tracks"]),
                {**says, **({"dialog": dialog_id} if dialog_id else {})},
                line=line,
                speaker="/".join(filter(None, member)),
            )


def _made_by(character: CharacterRow) -> list[_Made]:
    return cast("list[_Made]", character["sounds"])


def _dialogs(lines: list[RecordedLine]) -> dict[str, str]:
    """Each dialog's folder, by its id: its name, with its id behind it where one before it in the
    story has that name."""
    found: dict[str, str] = {}
    for line in lines:
        dialog_id = line["dialog_id"]
        if dialog_id and dialog_id not in found:
            name = slug(line["dialog"], "dialog")
            found[dialog_id] = f"{name}_{dialog_id}" if name in found.values() else name
    return found
