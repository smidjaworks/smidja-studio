"""The game's sounds, written into its folder beside the sheets: what its characters make on their
actions, nobody's sounds by name, and the lines recorded.

Only what is in use goes. A sound is a folder's worth of takes the game picks between, always
numbered, and the engine's file of them where it has one:

    sounds/characters/fox/jump.tres, jump_1.wav, jump_2.wav     on an animation, or by its name
    sounds/characters/fox/fire/jump...                          a variation's own
    sounds/game/door_creak...                                   nobody's
    voices/lines/fox/greet...                                   a line by its name
    voices/dialogs/at_the_gate/9f3e77a1...                      a dialog's, by the script line's id

So the game loads ``jump.tres``, and another take changes nothing it says. Takes that start on
another frame of the same animation are another sound, ``walk_at_6``.

``sounds.json`` says what no sound's file can (``export_model.GameSounds``): which action a sound is
on, from which frame, with which sheets. It is kept as the catalog is: a sound of these characters
the catalog no longer has is taken off it, one that was not ticked stays as it was written. No file
is taken out of the game.

A line recorded from other words, another direction or another voice than it has now is not ticked:
the game would say what the script does not. It can be ticked all the same.

A take that loops carries its loop points in its wav (``workbench_export.with_loop``); the track in
the assets is not touched. A track no engine imports goes as a wav.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path, PurePosixPath
from typing import Literal, NamedTuple, NotRequired, TypedDict, cast

from PIL import UnidentifiedImageError

from export_model import Cue, DialogLine, GameSound, GameSounds, SoundWriter, SpokenLine
from workbench_core.jsonstore import read_json
from workbench_export import FileSet, GameFolder, Wrote, with_loop

from .... import thumbs
from ....catalog.rows import Snapshot
from ..sound_states import sound_changed
from . import marks
from .engines import ENGINES, PLAIN
from .families import Place
from .sounds_found import (
    Finding,
    FoundSound,
    Sheets,
    SoundSource,
    action_name,
    member_of,
)
from .sounds_json import NOBODY, SOUNDS, Entry, Shelf, filed, read_sounds, sounds_text
from .told import Skipped, ToldRow, WrittenFiles, claim_id, hold_back, plan_files, written_of

# What Godot and Unity both import as it is.
COPIED = (".wav", ".ogg", ".mp3")

# What a sound is written with a word about: it starts past the end of its animation, was made from
# another description or for another length (a line: it changed since it was recorded, and is not
# ticked), or some of its takes are gone from the assets.
SoundWarning = Literal["frame_past_end", "stale", "takes_gone"]


class ExportedTake(TypedDict):
    """A track, and the file it is in the game."""

    track: str
    path: str


class SoundExportRow(ToldRow):
    """One sound of a plan, in one part of the list (``shelf``). ``frame`` is None for one on no
    animation; ``sheets`` are the ids of its animation's sheets; ``words`` and ``language`` are a
    line's, and ``dialog`` the name of the one it is of."""

    shelf: Shelf
    owner: str
    variation: str | None
    name: str
    frame: int | None
    loop: bool
    gain_db: float
    takes: list[ExportedTake]
    file: NotRequired[str]
    sheets: list[str]
    words: NotRequired[str]
    language: NotRequired[str]
    dialog: NotRequired[str]
    warnings: list[SoundWarning]


class SoundsPlanned(TypedDict):
    rows: list[SoundExportRow]
    # The ``sounds.json`` text the ticked rows would give.
    manifest: str
    # How many sounds and lines have takes and use none, so are not among the rows.
    to_pick: int


class SoundsExported(TypedDict):
    written: list[WrittenFiles]
    skipped: list[Skipped]
    # The path of the ``sounds.json`` written.
    manifest: str | None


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
    sound: FoundSound
    files: list[Path]


class SoundExport:
    """The sounds an export writes: planned as it is made, then packed and said to be written.

    ``kin`` are the characters (``families``), of whom ``bases_only`` takes no variation; ``sheets``
    the sheets of each one's animations, ``game`` the game's folder where there is one to plan
    against."""

    def __init__(
        self,
        snapshot: Snapshot,
        kin: Mapping[str, Place],
        source: SoundSource,
        sheets: Sheets,
        engine: str,
        game: GameFolder | None,
        *,
        bases_only: bool = False,
    ) -> None:
        self._engine = engine
        self._only = source.only
        self._names = {each["id"]: each["name"] for each in snapshot["anim_types"]}
        self._places = {k: p for k, p in kin.items() if not (bases_only and p["is_variation"])}
        self._finding = Finding(snapshot, kin, self._places, source, sheets)
        self._skipped: list[Skipped] = []
        self._packed: list[_Planned] = []
        self._owners: dict[str, str] = {}
        # What each packed file is of (``marks.py``), the takes too, which cannot say it themselves.
        self.origins: dict[str, marks.Marks] = {}
        tracks = _Tracks(source)
        taken: dict[str, str] = {}
        self._planned: list[_Planned] = []
        for sound in self._finding.all():
            planned = _plan(sound, tracks, self._writer)
            claim_id(planned.row, taken, f"{sound.owner} {sound.name}".strip())
            if game is not None and planned.row["exportable"]:
                plan_files(game, planned.row, _paths(planned.row))
            self._planned.append(planned)
        # A dialog's lines in the script's order, which is the one they were found in.
        self._order = {each.row["id"]: at for at, each in enumerate(self._planned)}
        self._planned.sort(key=lambda each: _place_of(each, self._order))

    @property
    def _writer(self) -> SoundWriter | None:
        return None if self._engine == PLAIN else ENGINES[self._engine].sound

    # ---- the plan --------------------------------------------------------------------

    def _chosen(self) -> list[_Planned]:
        """What is ticked, whether it can be written or not."""
        if self._only is None:
            return [each for each in self._planned if each.row["on"]]
        return [each for each in self._planned if each.row["id"] in self._only]

    def ticked(self) -> list[SoundExportRow]:
        return [each.row for each in self._chosen()]

    def held(self) -> list[SoundExportRow]:
        """What the plan does not tick by itself."""
        return [each.row for each in self._planned if not each.row["on"]]

    def planned(self) -> SoundsPlanned:
        ticked = [each for each in self._chosen() if each.row["exportable"]]
        return {
            "rows": [each.row for each in self._planned],
            "manifest": sounds_text(self._document({}, ticked)),
            "to_pick": self._finding.to_pick(),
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
            kind = "sound" if each.sound.line is None else "line"
            for take in row["takes"]:
                self.origins[take["path"]] = marks.made(
                    kind, game, **each.sound.says, asset=take["track"]
                )
            if self._writer is not None and (path := row.get("file")):
                takes = [take["path"] for take in row["takes"]]
                text = self._writer.render(
                    {
                        "name": each.sound.name,
                        "takes": [reference(take) if reference else _name(take) for take in takes],
                        "loop": row["loop"],
                    }
                )
                says = self.origins[path] = marks.made(kind, game, **each.sound.says)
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
        listed = self.listed(target.root)
        if listed is None:
            return {"written": written, "skipped": self._skipped, "manifest": None}
        # Written over even when the game changed it, as assets.json is: what this export does not
        # make is kept.
        target.write(FileSet(files={SOUNDS: listed}, primary=SOUNDS), "replace")
        manifest = str(target.root / SOUNDS)
        return {"written": written, "skipped": self._skipped, "manifest": manifest}

    def listed(self, root: Path) -> bytes | None:
        """``sounds.json`` as a write of what is packed into ``root`` leaves it; None for a game
        with no sounds and no list of them."""
        path = root / SOUNDS
        if not self._packed and not path.is_file():
            return None
        return sounds_text(self._document(read_json(path), self._packed)).encode("utf-8")

    # ---- sounds.json -----------------------------------------------------------------

    def _document(self, existing: Mapping[str, object], going: Iterable[_Planned]) -> GameSounds:
        """``existing`` with the sounds ``going`` in it, without those of these characters the
        catalog has no more."""
        mine = {member_of(place) for place in self._places.values()} | {NOBODY}
        new = [_entry(each) for each in going]
        written = {entry.said["id"] for entry in new}
        known = {each.row["id"] for each in self._planned} - written
        listed = read_sounds(existing)
        kept = [e for e in listed.entries if e.member not in mine or e.said["id"] in known]
        listed.entries = [*kept, *new]
        for each in self._planned:
            if (line := each.sound.line) and (dialog_id := line["dialog_id"]):
                listed.dialogs[each.sound.group] = (dialog_id, line["dialog"])
        for place in self._places.values():
            listed.follows.pop(member_of(place), None)
            if place["is_variation"]:
                follows = [action_name(self._names, each) for each in place.get("follows", [])]
                listed.follows[member_of(place)] = follows
        return filed(listed, self._order)


def _place_of(planned: _Planned, order: Mapping[str, int]) -> tuple[str, int, str]:
    """Where a sound is in the list: by its id, a dialog's line by where it is said."""
    sound, row_id = planned.sound, planned.row["id"]
    if sound.shelf == "dialogs":
        return (row_id.rpartition("/")[0] + "/", order[row_id], "")
    return (row_id, 0, "")


# ---- a sound's row and files ----


def _plan(sound: FoundSound, tracks: _Tracks, writer: SoundWriter | None) -> _Planned:
    """The sound's row, and the files of the takes that are there."""
    there = [(track, file) for track in sound.tracks if (file := tracks.file(track))]
    endings = [_ending(file) for _track, file in there]
    row: SoundExportRow = {
        "id": sound.id,
        "shelf": sound.shelf,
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
    if sound.line is not None:
        row["words"], row["language"] = sound.line["words"], sound.line["language"]
        if sound.line["dialog_id"]:
            row["dialog"] = sound.line["dialog"]
    if there:
        _warn(row, sound, tracks, len(sound.tracks) - len(there))
    else:
        hold_back(row, "sound_gone", "its file is gone")
    return _Planned(row, sound, [file for _track, file in there])


# What of a line changed since it was recorded.
_CHANGED = {"words": "its words", "direction": "how it is said", "voice": "its voice"}


def _warn(row: SoundExportRow, sound: FoundSound, tracks: _Tracks, gone: int) -> None:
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
    if sound.line is not None and sound.line["changed"]:
        row["warnings"].append("stale")
        changed = " and ".join(_CHANGED.get(each, each) for each in sound.line["changed"])
        notes.append(f"{changed} changed since it was recorded")
        row["on"], row["state"], row["said"]["state"] = False, "recorded before a change", "stale"
        params["changed"] = ", ".join(sound.line["changed"])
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
    if sound.shelf == "actions":
        said = cast("Cue", {**said, "frame": sound.frame or 0, "sheets": row["sheets"]})
    if (line := sound.line) is not None:
        said = cast("SpokenLine", {**said, "words": line["words"], "language": line["language"]})
        if sound.shelf == "dialogs":
            said = cast("DialogLine", {**said, "line": line["id"], "speaker": sound.speaker})
    return Entry(sound.shelf, sound.member, sound.group, sound.name, said)
