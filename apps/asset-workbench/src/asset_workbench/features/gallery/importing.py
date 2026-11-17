"""Import into the assets: files from the person's disk, kept at once (import canvas 2026-11-15).

A picture (png, jpg, webp, gif) or a sound (wav, ogg, mp3, flac) made outside the workbench
is copied into the game (its references, then the library folder when one is set) and kept,
labelled by its file name, with no prompt or seed; its entry says ``imported``, which the assets
find it by (``imported:yes``). A file the library already holds is not added twice.

Each file is answered on its own: ``new`` (kept now), ``held`` (already there) or ``refused``
with the Error that says why (not a picture or a sound, a kind switched off in settings › assets,
too large, unreadable), so one bad file never stops the others. ``check`` answers the same
without keeping anything: the list a person sees before importing.

What a file is, is read from its bytes (``uploads.MEDIA``, workbench-files): a jpeg called
``fox.png`` comes in as the jpeg it is, and a text file called ``jump.wav`` is no sound.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_events import Imported
from workbench_files import Reason, Refused

from ... import uploads
from ...media import library_kind
from ...services.saves import DiskFile, SaveFlow
from ...services.settings_service import SettingsService
from ...settings_registry import IMPORT_MEDIA
from ...studio import Studio

# How many files one request carries; the page sends more in turns.
MAX_FILES = 20


@dataclass(frozen=True)
class Kind:
    """One chip of settings › assets › import (``settings_registry.IMPORT_MEDIA``): the
    setting's word, and the media of the files it switches. Which files those are, and how
    large one may be, are ``uploads.MEDIA``'s kinds of that media."""

    id: str
    media: str


KINDS = tuple(Kind(chip, media) for chip, media in IMPORT_MEDIA.items())


class ErrorBody(TypedDict):
    """The API's Error object (``docs/spec/errors.md``)."""

    code: str
    message: str
    params: dict[str, object]
    errors: list[dict[str, object]]


class FileOutcome(TypedDict):
    """What became of one file handed in."""

    name: str
    outcome: Literal["new", "held", "refused"]
    # still or track, for a file that was read; the entry's id once it is in the library.
    kind: NotRequired[str]
    id: NotRequired[str]
    error: NotRequired[ErrorBody]


class ImportAnswer(TypedDict):
    files: list[FileOutcome]


def _switched_off(refused: Refused) -> Refusal:
    if refused.kind is not None and refused.kind.media == IMPORT_MEDIA["pictures"]:
        return Invalid(
            "assets.import_pictures_off",
            "{name} is a picture, and import takes no pictures (settings › assets)",
            name=refused.name,
        )
    return Invalid(
        "assets.import_sounds_off",
        "{name} is a sound, and import takes no sounds (settings › assets)",
        name=refused.name,
    )


def _not_one(refused: Refused) -> Refusal:
    """Its name or its first bytes say a picture or a sound, and it is not one."""
    if refused.kind is not None and refused.kind.media == IMPORT_MEDIA["sounds"]:
        return Invalid("assets.import_not_sound", "{name} is not a sound", name=refused.name)
    return Invalid("assets.import_not_picture", "{name} is not a picture", name=refused.name)


def library_refusal(refused: Refused) -> Refusal | None:
    """A file the library does not take for its size or because it cannot be read, in the codes
    every way into the library says (import, a character's sounds); None for another reason,
    which each says its own way."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid(
            "library.upload_too_large",
            "{name} is larger than {mb} MB",
            name=refused.name,
            mb=uploads.megabytes(refused),
        )
    if refused.reason is Reason.UNREADABLE:
        return Invalid("library.upload_unreadable", "{name} could not be read", name=refused.name)
    return None


def _said(refused: Refused) -> Refusal:
    """Why import does not take a file, in the API's codes."""
    if refused.reason is Reason.NOT_ACCEPTED:
        return Invalid(
            "assets.import_not_media", "{name} is not a picture or a sound", name=refused.name
        )
    if refused.reason is Reason.NOT_ALLOWED:
        return _switched_off(refused)
    return library_refusal(refused) or _not_one(refused)


def read_file(name: str, data: str, on: frozenset[str]) -> DiskFile:
    """One file handed in as ``(name, bytes, media)``, or the refusal that says why not. The
    name is the one to store it under: its own, with the suffix of what it is when it was
    called something else."""
    taken = uploads.MEDIA.only(media=[kind.media for kind in KINDS if kind.id in on])
    checked = uploads.read(taken, name, data, _said)
    return checked.filename, checked.data, checked.kind.media


class AssetsImport:
    """What ``POST /assets/import`` and its check do."""

    def __init__(self, flow: SaveFlow, settings: SettingsService) -> None:
        self._flow = flow
        self._settings = settings

    def kinds_on(self) -> frozenset[str]:
        """The kinds settings › assets has import take; every kind when the file holds none
        (the page keeps one on, a hand-edited file may not)."""
        every = frozenset(kind.id for kind in KINDS)
        return frozenset(self._settings.get().get("import_kinds") or ()) & every or every

    def _read(self, uploads: list[tuple[str, str]]) -> list[DiskFile | ErrorBody]:
        on = self.kinds_on()
        read: list[DiskFile | ErrorBody] = []
        for name, data in uploads:
            try:
                read.append(read_file(name, data, on))
            except Refusal as refusal:
                read.append(cast(ErrorBody, refusal.body()))
        return read

    def check(self, studio: Studio, uploads: list[tuple[str, str]]) -> ImportAnswer:
        """What importing ``uploads`` (name, base64) would do to each; nothing is kept."""
        read = self._read(uploads)
        files = [one for one in read if isinstance(one, tuple)]
        held = iter(self._flow.holds_files(studio, files))
        answer: list[FileOutcome] = []
        for (name, _), one in zip(uploads, read, strict=True):
            if isinstance(one, tuple):
                answer.append(_answered(name, one, "held" if next(held) else "new"))
            else:
                answer.append(_refused(name, one))
        return {"files": answer}

    def run(self, studio: Studio, uploads: list[tuple[str, str]], tags: list[str]) -> ImportAnswer:
        """Keep ``uploads`` (name, base64) in the library, the new ones tagged ``tags``, and
        record what came in."""
        read = self._read(uploads)
        files = [one for one in read if isinstance(one, tuple)]
        kept = iter(self._flow.imported_files(studio, files, tags))
        answer: list[FileOutcome] = []
        for (name, _), one in zip(uploads, read, strict=True):
            if not isinstance(one, tuple):
                answer.append(_refused(name, one))
                continue
            entry, is_new = next(kept)
            done = _answered(name, one, "new" if is_new else "held")
            answer.append({**done, "id": entry["id"]})
        _record(studio, answer)
        return {"files": answer}


def _answered(name: str, file: DiskFile, outcome: Literal["new", "held"]) -> FileOutcome:
    """A file that was read, under the name it was handed in by."""
    return {"name": name, "outcome": outcome, "kind": library_kind(file[2])}


def _refused(name: str, error: ErrorBody) -> FileOutcome:
    return {"name": name, "outcome": "refused", "error": error}


def _record(studio: Studio, answer: list[FileOutcome]) -> None:
    """The activity's line: how many came in now, pictures and sounds apart."""
    new = [one.get("kind") for one in answer if one["outcome"] == "new"]
    if new:
        studio.events.record(
            Imported(count=len(new), pictures=new.count("still"), sounds=new.count("track"))
        )
