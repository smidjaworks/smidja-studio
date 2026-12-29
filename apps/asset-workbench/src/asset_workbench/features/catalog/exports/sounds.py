"""The game's sounds, written into its folder beside the sheets: what its characters make on their
actions, and nobody's sounds by name.

Only what is in use goes. A sound is a folder's worth of takes the game picks between, always
numbered, and the engine's file of them where it has one:

    sounds/characters/fox/jump.tres, jump_1.wav, jump_2.wav     on an animation, or by its name
    sounds/characters/fox/fire/jump...                          a variation's own
    sounds/game/door_creak...                                   nobody's

So the game loads ``jump.tres``, and another take changes nothing it says. Takes that start on
another frame of the same animation are another sound, ``walk_at_6``.

``sounds.json`` says what no sound's file can (``export_model.GameSounds``): which action a sound is
on, from which frame, with which sheets. It is kept as the catalog is: a sound of these characters
the catalog no longer has is taken off it, one that was not ticked stays as it was written. No file
is taken out of the game.

A take that loops carries its loop points in its wav (``workbench_export.with_loop``); the track in
the assets is not touched. A track no engine imports goes as a wav.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, NamedTuple, NotRequired, TypedDict, cast

from PIL import UnidentifiedImageError

from export_model import (
    Cue,
    GameSound,
    GameSounds,
    SoundWriter,
)
from workbench_core.jsonstore import read_json
from workbench_export import FileSet, GameFolder, Wrote, slug, with_loop

from .... import thumbs
from ....catalog import family
from ....catalog.repository.sounds import SoundRow, SoundTakeRow
from ....catalog.rows import CharacterRow, Snapshot
from ..sound_states import sound_changed
from . import marks
from .engines import ENGINES, PLAIN
from .families import Place
from .sounds_json import NOBODY, SOUNDS, Entry, Member, filed, follow, read_sounds, sounds_text
from .told import Skipped, ToldRow, WrittenFiles, claim_id, hold_back, plan_files, written_of

FOLDER = "sounds"
# What Godot and Unity both import as it is.
COPIED = (".wav", ".ogg", ".mp3")

# What a sound is written with a word about: it starts past the end of its animation, was made from
# another description or for another length, or some of its takes are gone from the assets.
SoundWarning = Literal["frame_past_end", "stale", "takes_gone"]


class ExportedTake(TypedDict):
    """A track, and the file it is in the game."""

    track: str
    path: str


class SoundExportRow(ToldRow):
    """One sound of a plan. ``frame`` is None for one on no animation; ``sheets`` are the ids of
    its animation's sheets."""

    owner: str
    variation: str | None
    name: str
    frame: int | None
    loop: bool
    gain_db: float
    takes: list[ExportedTake]
    file: NotRequired[str]
    sheets: list[str]
    warnings: list[SoundWarning]


class SoundsPlanned(TypedDict):
    rows: list[SoundExportRow]
    # The ``sounds.json`` text the ticked rows would give.
    manifest: str
    # How many sounds have takes and use none, so are not among the rows.
    to_pick: int


class SoundsExported(TypedDict):
    written: list[WrittenFiles]
    skipped: list[Skipped]
    # The path of the ``sounds.json`` written.
    manifest: str | None


@dataclass(frozen=True)
class SoundSource:
    """What the catalog holds of sounds, where a track's file is (None: it is gone), and the ids
    ticked; ``only`` None takes the plan's own ticks."""

    rows: list[SoundRow]
    takes: list[SoundTakeRow]
    file_of: Callable[[str], Path | None]
    only: Collection[str] | None = None


class SheetSeen(NamedTuple):
    """A sheet of an animation, and how many frames it plays."""

    id: str
    frames: int


class _Made(TypedDict):
    """A row of ``character_sounds`` as the snapshot holds it."""

    anim_type_id: str | None
    voice: str | None
    track_ref: str
    frame: int | None
    gain_db: float


@dataclass(frozen=True)
class _Sound:
    """One sound to write: whose, on which action (or, with none, called for by ``name``)."""

    member: Member
    name: str
    action: str | None
    owner: str
    tracks: list[str]
    frame: int | None
    gain_db: float
    sheets: list[SheetSeen]
    says: marks.Marks

    @property
    def id(self) -> str:
        if self.member == NOBODY:
            return f"{FOLDER}/game/{self.name}"
        return "/".join(filter(None, (FOLDER, "characters", *self.member, self.name)))


class _Tracks:
    """What is known of the tracks the sounds play."""

    def __init__(self, source: SoundSource) -> None:
        self._sounds = {row["id"]: row for row in source.rows}
        self._takes = {take["library_id"]: take for take in source.takes if take["library_id"]}
        self.file = source.file_of

    def loops(self, track: str) -> bool:
        take = self._takes.get(track)
        return take is not None and take["processing"].get("loop") is True

    def stale(self, track: str) -> bool:
        take = self._takes.get(track)
        sound = self._sounds.get(take["sound_id"]) if take else None
        return bool(take and sound and sound_changed(sound, take))


class _Planned(NamedTuple):
    row: SoundExportRow
    sound: _Sound
    files: list[Path]


class SoundExport:
    """The sounds an export writes: planned as it is made, then packed and said to be written.

    ``places`` are the characters whose sounds go (``families``), ``sheets`` the sheets of each
    one's animations, ``game`` the game's folder where there is one to plan against."""

    def __init__(
        self,
        snapshot: Snapshot,
        places: Mapping[str, Place],
        source: SoundSource,
        sheets: Mapping[tuple[str, str], list[SheetSeen]],
        engine: str,
        game: GameFolder | None,
    ) -> None:
        self._engine = engine
        self._only = source.only
        self._names = {each["id"]: each["name"] for each in snapshot["anim_types"]}
        self._places = places
        self._to_pick = _to_pick(source, places)
        self._skipped: list[Skipped] = []
        self._packed: list[_Planned] = []
        self._owners: dict[str, str] = {}
        tracks = _Tracks(source)
        taken: dict[str, str] = {}
        self._planned: list[_Planned] = []
        for sound in (*self._characters(snapshot, sheets), *_nobodys(source)):
            planned = _plan(sound, tracks, self._writer)
            claim_id(planned.row, taken, f"{sound.owner} {sound.name}".strip())
            if game is not None and planned.row["exportable"]:
                plan_files(game, planned.row, _paths(planned.row))
            self._planned.append(planned)
        self._planned.sort(key=lambda each: each.row["id"])

    @property
    def _writer(self) -> SoundWriter | None:
        return None if self._engine == PLAIN else ENGINES[self._engine].sound

    def _characters(
        self, snapshot: Snapshot, sheets: Mapping[tuple[str, str], list[SheetSeen]]
    ) -> Iterator[_Sound]:
        for character in snapshot["characters"]:
            if (place := self._places.get(character["id"])) is None:
                continue
            for type_id, made in _by_action(character).items():
                if type_id not in place.get("not_needed", []):
                    whose = place.get("base_id") if type_id in place.get("follows", []) else None
                    seen = sheets.get((character["id"], type_id)) or []
                    seen = seen or sheets.get((whose or "", type_id)) or []
                    yield from self._on_action(character, place, type_id, made, seen)
            yield from _named(character, place)

    def _on_action(
        self,
        character: CharacterRow,
        place: Place,
        type_id: str,
        made: list[_Made],
        sheets: list[SheetSeen],
    ) -> Iterator[_Sound]:
        """A character's sounds on one animation: one for each frame they start on, the first of
        them named as the animation is."""
        action = slug(self._names.get(type_id, ""), "sound")
        by_frame: dict[int, list[_Made]] = defaultdict(list)
        for each in made:
            by_frame[each["frame"] or 0].append(each)
        first = min(by_frame)
        for frame, takes in sorted(by_frame.items()):
            name = action if frame == first else f"{action}_at_{frame}"
            yield _of_character(character, place, takes, name, action, type_id, frame, sheets)

    # ---- the plan --------------------------------------------------------------------

    def _chosen(self) -> list[_Planned]:
        """What is ticked, whether it can be written or not."""
        if self._only is None:
            return [each for each in self._planned if each.row["on"]]
        return [each for each in self._planned if each.row["id"] in self._only]

    def ticked(self) -> list[SoundExportRow]:
        return [each.row for each in self._chosen()]

    def planned(self) -> SoundsPlanned:
        ticked = [each for each in self._chosen() if each.row["exportable"]]
        return {
            "rows": [each.row for each in self._planned],
            "manifest": sounds_text(self._document({}, ticked)),
            "to_pick": self._to_pick,
        }

    # ---- the write -------------------------------------------------------------------

    def pack(
        self, reference: Callable[[str], str] | None, game: str | None
    ) -> dict[str, bytes | Path]:
        """The files of what is ticked, by their paths under the game's folder. ``reference`` is
        how the engine's file names a take (its path under the folder), its bare name when left
        out; ``game`` is the game's id, which that file then carries."""
        files: dict[str, bytes | Path] = {}
        for each in self._chosen():
            row = each.row
            if not row["exportable"]:
                self._skipped.append({"id": row["id"], "why": row["state"]})
                continue
            try:
                mine = _take_files(each)
            except (OSError, UnidentifiedImageError):
                self._skipped.append({"id": row["id"], "why": "its file cannot be read"})
                continue
            if self._writer is not None and (path := row.get("file")):
                takes = [take["path"] for take in row["takes"]]
                text = self._writer.render(
                    {
                        "name": each.sound.name,
                        "takes": [reference(take) if reference else _name(take) for take in takes],
                        "loop": row["loop"],
                    }
                )
                says = marks.made("sound", game, **each.sound.says)
                mine[path] = marks.marked(path, text.encode("utf-8"), says, self._engine)
            files |= mine
            self._owners |= dict.fromkeys(mine, row["id"])
            self._packed.append(each)
        return files

    def exported(self, target: GameFolder, done: Wrote) -> SoundsExported:
        """What the write ``done`` wrote of the sounds; ``sounds.json`` is written after it, unless
        it was stopped."""
        if done["stopped"]:
            return {"written": [], "skipped": self._skipped, "manifest": None}
        written = written_of(done, self._owners, self._skipped)
        path = target.root / SOUNDS
        if not self._packed and not path.is_file():
            return {"written": written, "skipped": self._skipped, "manifest": None}
        # Written over even when the game changed it, as assets.json is: what this export does not
        # make is kept.
        text = sounds_text(self._document(read_json(path), self._packed))
        target.write(FileSet(files={SOUNDS: text.encode("utf-8")}, primary=SOUNDS), "replace")
        return {"written": written, "skipped": self._skipped, "manifest": str(path)}

    # ---- sounds.json -----------------------------------------------------------------

    def _document(self, existing: Mapping[str, object], going: Iterable[_Planned]) -> GameSounds:
        """``existing`` with the sounds ``going`` in it, without those of these characters the
        catalog has no more."""
        mine = {_member(place) for place in self._places.values()} | {NOBODY}
        new = [_entry(each) for each in going]
        written = {entry.said["id"] for entry in new}
        known = {each.row["id"] for each in self._planned} - written
        held, followed = read_sounds(existing)
        kept = [e for e in held if e.member not in mine or e.said["id"] in known]
        document = filed([*kept, *new])
        for place in self._places.values():
            followed.pop(_member(place), None)
            if place["is_variation"]:
                names = [self._names.get(each, "") for each in place.get("follows", [])]
                followed[_member(place)] = [slug(name, "sound") for name in names]
        for member, actions in followed.items():
            follow(document, member, actions)
        return document


def _member(place: Place) -> Member:
    return (
        slug(place["character"], "owner"),
        slug(place["variation"], "variation") if place["is_variation"] else "",
    )


def _to_pick(source: SoundSource, places: Mapping[str, Place]) -> int:
    """How many of these characters' and nobody's sounds have takes to pick from, and use none."""
    live, used = set[str](), set[str]()
    for take in source.takes:
        if not take["dropped"]:
            live.add(take["sound_id"])
        if take["in_use"]:
            used.add(take["sound_id"])
    return sum(
        1
        for sound in source.rows
        if sound["id"] in live - used
        and (sound["character_id"] is None or sound["character_id"] in places)
    )


# ---- which sounds there are ----


def _made_by(character: CharacterRow) -> list[_Made]:
    return cast("list[_Made]", character["sounds"])


def _by_action(character: CharacterRow) -> dict[str, list[_Made]]:
    found: dict[str, list[_Made]] = defaultdict(list)
    for made in _made_by(character):
        if made["anim_type_id"]:
            found[made["anim_type_id"]].append(made)
    return found


def _named(character: CharacterRow, place: Place) -> Iterator[_Sound]:
    """What the game calls for by name, on no animation."""
    found: dict[str, list[_Made]] = defaultdict(list)
    for made in _made_by(character):
        if made["voice"]:
            found[made["voice"]].append(made)
    for name, takes in found.items():
        yield _of_character(character, place, takes, slug(name, "sound"), None, None, None, [])


def _of_character(
    character: CharacterRow,
    place: Place,
    takes: list[_Made],
    name: str,
    action: str | None,
    type_id: str | None,
    frame: int | None,
    sheets: list[SheetSeen],
) -> _Sound:
    owner = character["name"]
    if place["is_variation"]:
        owner = family.full_name(owner, place["character"])
    says = {"character": character["id"], **({"action": type_id} if type_id else {})}
    return _Sound(
        member=_member(place),
        name=name,
        action=action,
        owner=owner,
        tracks=list(dict.fromkeys(each["track_ref"] for each in takes)),
        frame=frame,
        # One file plays them all, so they are as loud as the first of them.
        gain_db=takes[0]["gain_db"],
        sheets=sheets,
        says=says,
    )


def _nobodys(source: SoundSource) -> Iterator[_Sound]:
    used: dict[str, list[str]] = defaultdict(list)
    for take in source.takes:
        if take["in_use"] and take["library_id"]:
            used[take["sound_id"]].append(take["library_id"])
    for sound in source.rows:
        if sound["character_id"] is None and sound["id"] in used:
            yield _Sound(
                member=NOBODY,
                name=slug(sound["name"], "sound"),
                action=None,
                owner="",
                tracks=list(dict.fromkeys(used[sound["id"]])),
                frame=None,
                gain_db=0.0,
                sheets=[],
                says={"sound": sound["id"]},
            )


# ---- a sound's row and files ----


def _plan(sound: _Sound, tracks: _Tracks, writer: SoundWriter | None) -> _Planned:
    """The sound's row, and the files of the takes that are there."""
    there = [(track, file) for track in sound.tracks if (file := tracks.file(track))]
    endings = [_ending(file) for _track, file in there]
    row: SoundExportRow = {
        "id": sound.id,
        "owner": sound.owner,
        "variation": sound.member[1] or None,
        "name": sound.name,
        "frame": sound.frame,
        # The takes are one sound: it loops when any of them was made to.
        "loop": any(tracks.loops(track) for track in sound.tracks),
        "gain_db": sound.gain_db,
        "takes": [
            {"track": track, "path": f"{sound.id}_{n}{ending}"}
            for n, ((track, _file), ending) in enumerate(zip(there, endings, strict=True), start=1)
        ],
        "sheets": [sheet.id for sheet in sound.sheets],
        "warnings": [],
        "state": "ready",
        "said": {"state": "ready", "params": {}},
        "tone": "ok",
        "on": True,
        "exportable": True,
    }
    if writer is not None:
        folder, _, name = sound.id.rpartition("/")
        row["file"] = f"{folder}/{writer.file_of(name)}"
    if there:
        _warn(row, sound, tracks, len(sound.tracks) - len(there))
    else:
        hold_back(row, "sound_gone", "its file is gone")
    return _Planned(row, sound, [file for _track, file in there])


def _warn(row: SoundExportRow, sound: _Sound, tracks: _Tracks, gone: int) -> None:
    """What there is to say of a sound that goes all the same."""
    shortest = min((sheet.frames for sheet in sound.sheets), default=None)
    notes: list[str] = []
    params = row["said"]["params"]
    if sound.frame is not None and shortest is not None and sound.frame >= shortest:
        row["warnings"].append("frame_past_end")
        notes.append(f"starts on frame {sound.frame}, and its animation has {shortest}")
        params.update({"frame": sound.frame, "frames": shortest})
    if any(tracks.stale(take["track"]) for take in row["takes"]):
        row["warnings"].append("stale")
        notes.append("made from another description, or for another length")
    if gone:
        row["warnings"].append("takes_gone")
        notes.append(f"{gone} of its takes are gone from the assets")
        params["gone"] = gone
    if row["warnings"]:
        row["tone"] = "warn"
        row["note"] = "; ".join(notes)
        row["said"]["note"] = row["warnings"][0]


def _ending(file: Path) -> str:
    ending = file.suffix.lower()
    return ending if ending in COPIED else ".wav"


def _name(path: str) -> str:
    return PurePosixPath(path).name


def _paths(row: SoundExportRow) -> list[str]:
    own = row.get("file")
    return [*([own] if own else []), *(take["path"] for take in row["takes"])]


def _take_files(planned: _Planned) -> dict[str, bytes | Path]:
    """The takes as the game gets them: as they are, but for one no engine imports, and a loop."""
    found: dict[str, bytes | Path] = {}
    for take, file in zip(planned.row["takes"], planned.files, strict=True):
        data: bytes | Path = file
        if file.suffix.lower() not in COPIED:
            data = thumbs.as_wav(file)
        if planned.row["loop"] and take["path"].endswith(".wav"):
            data = with_loop(data if isinstance(data, bytes) else data.read_bytes())
        found[take["path"]] = data
    return found


# ---- sounds.json ----


def _entry(planned: _Planned) -> Entry:
    row, sound = planned.row, planned.sound
    said: GameSound = {
        "id": row["id"],
        "file": row.get("file", ""),
        "takes": [take["path"] for take in row["takes"]],
        "loop": row["loop"],
        "gain_db": row["gain_db"],
    }
    if not said.get("file"):
        said.pop("file", None)
    if sound.action is not None:
        said = cast("Cue", {**said, "frame": sound.frame or 0, "sheets": row["sheets"]})
    return Entry(sound.member, sound.action, sound.name, said)
