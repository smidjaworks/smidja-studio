"""Import into the assets: files from the person's disk, kept at once (import canvas 2026-11-15).

A picture (png, jpg, webp, gif) or a sound (wav, ogg, mp3, flac) made outside the workbench
is copied into the game (its references, then the library folder when one is set) and kept,
labelled by its file name, with no prompt or seed; its entry says ``imported``, which the assets
find it by (``imported:yes``). A file the library already holds is not added twice.

Each file is answered on its own: ``new`` (kept now), ``held`` (already there) or ``refused``
with the Error that says why (not a picture or a sound, a kind switched off in settings › assets,
too large, unreadable), so one bad file never stops the others. ``check`` answers the same
without keeping anything: the list a person sees before importing.
"""

from __future__ import annotations

import base64
import binascii
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

from PIL import Image

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_events import Imported

from ...media import library_kind
from ...services.references import AUDIO_SUFFIXES, MAX_SOUND_BYTES
from ...services.saves import DiskFile, SaveFlow
from ...services.settings_service import SettingsService
from ...studio import Studio
from ...web.wire import MAX_UPLOAD_BYTES, base64_length

# What a picture from disk may be: the kinds a browser draws and the library shows. The kinds'
# ids are the chips of settings › assets (``settings_registry.IMPORT_KINDS``).
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
# How many files one request carries; the page sends more in turns.
MAX_FILES = 20
_MB = 1024 * 1024


@dataclass(frozen=True)
class Kind:
    """One kind of file import takes: the setting's word for it, the media its entry is, the
    suffixes that say a file is one, and how large one may be."""

    id: str
    media: str
    suffixes: tuple[str, ...]
    max_bytes: int


PICTURES = Kind("pictures", "image", PICTURE_SUFFIXES, MAX_UPLOAD_BYTES)
SOUNDS = Kind("sounds", "audio", AUDIO_SUFFIXES, MAX_SOUND_BYTES)
KINDS = (PICTURES, SOUNDS)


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


def _kind_of(name: str) -> Kind:
    suffix = Path(name).suffix.lower()
    for kind in KINDS:
        if suffix in kind.suffixes:
            return kind
    raise Invalid("assets.import_not_media", "{name} is not a picture or a sound", name=name)


def _switched_on(kind: Kind, name: str, on: frozenset[str]) -> None:
    if kind.id in on:
        return
    if kind is PICTURES:
        raise Invalid(
            "assets.import_pictures_off",
            "{name} is a picture, and import takes no pictures (settings › assets)",
            name=name,
        )
    raise Invalid(
        "assets.import_sounds_off",
        "{name} is a sound, and import takes no sounds (settings › assets)",
        name=name,
    )


def _too_large(kind: Kind, name: str) -> Invalid:
    return Invalid(
        "library.upload_too_large",
        "{name} is larger than {mb} MB",
        name=name,
        mb=kind.max_bytes // _MB,
    )


def _bytes_of(kind: Kind, name: str, data: str) -> bytes:
    """The file's bytes; refused before decoding when the text is longer than the limit's."""
    if len(data) > base64_length(kind.max_bytes):
        raise _too_large(kind, name)
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        raise Invalid("library.upload_unreadable", "{name} could not be read", name=name) from None
    if len(raw) > kind.max_bytes:
        raise _too_large(kind, name)
    return raw


def _is_picture(name: str, raw: bytes) -> None:
    try:
        Image.open(io.BytesIO(raw))
    except Exception:  # noqa: BLE001 -- whatever PIL raises, it is no picture the library can show
        raise Invalid("assets.import_not_picture", "{name} is not a picture", name=name) from None


def read_file(name: str, data: str, on: frozenset[str]) -> DiskFile:
    """One file handed in as ``(name, bytes, media)``, or the refusal that says why not."""
    kind = _kind_of(name)
    _switched_on(kind, name, on)
    raw = _bytes_of(kind, name, data)
    if kind is PICTURES:
        _is_picture(name, raw)
    return name, raw, kind.media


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
                answer.append(_answered(one, "held" if next(held) else "new"))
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
            answer.append({**_answered(one, "new" if is_new else "held"), "id": entry["id"]})
        _record(studio, answer)
        return {"files": answer}


def _answered(file: DiskFile, outcome: Literal["new", "held"]) -> FileOutcome:
    return {"name": file[0], "outcome": outcome, "kind": library_kind(file[2])}


def _refused(name: str, error: ErrorBody) -> FileOutcome:
    return {"name": name, "outcome": "refused", "error": error}


def _record(studio: Studio, answer: list[FileOutcome]) -> None:
    """The activity's line: how many came in now, pictures and sounds apart."""
    new = [one.get("kind") for one in answer if one["outcome"] == "new"]
    if new:
        studio.events.record(
            Imported(count=len(new), pictures=new.count("still"), sounds=new.count("track"))
        )
