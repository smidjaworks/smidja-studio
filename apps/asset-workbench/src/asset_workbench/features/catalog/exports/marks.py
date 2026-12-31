"""What each exported file says of itself: the game it is from and what in it made the file, by id.

A file carries its marks wherever it goes, so a sheet moved or renamed in a Godot project still
names its animation. They are written the way each kind of file keeps such a thing:

    png, jpg, webp   XMP, in ``SPACE`` (``workbench_export.xmp``)
    json             a ``smidja`` key (the sheet's atlas)
    an engine's own  its adapter's marks (Godot: ``metadata/smidja``); none where it has no place

Ids and a set's version number only, never a name, a date or a path: a game folder's ledger
compares bytes, so a date would make every file an update each time, and a rename would write
files again whose pictures did not change. Names are looked up from the ids.

``game`` and ``kind`` (``sheet``, ``sound``, ``line``) are always there. The rest is what is known:
``animation`` (the catalog's slot), ``set`` and ``version`` (the frame set, and the version when the
slot names one) and ``asset`` (the picture in the assets). The engine's file of a sound has its
``character`` and ``action`` (the animation's type), or nobody's ``sound``; a line's has its
``character``, ``line`` and ``dialog``. A take itself, a wav, has no place for them.

The files of the levels an earlier version wrote (ADR 0016) are still read: their pictures say the
catalog's ``background`` or the ``asset`` they were copied from, their scene only its ``level``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import cast

from workbench_export import Namespace, read_xmp, with_xmp

from ....catalog.rows import AnimationRow
from .engines import ENGINES, PLAIN

NAME = "smidja"
SPACE = Namespace(NAME, "https://smidjaworks.github.io/smidja-studio/ns/1.0/")
PICTURES = (".png", ".jpg", ".jpeg", ".webp")

# What a file says of itself, by name.
Marks = dict[str, str]


def made(kind: str, game: str | None, **ids: object) -> Marks:
    """The marks of a file of ``kind``, those whose id is known; none without a game."""
    if not game:
        return {}
    known = {key: str(value) for key, value in ids.items() if value not in (None, "")}
    return {"game": game, "kind": kind, **known}


def of_animation(game: str | None, animation: Mapping[str, object] | AnimationRow | None) -> Marks:
    """A slot's sheet: the slot, the frame set it is made from and its sheet in the assets."""
    slot = cast("Mapping[str, object]", animation or {})
    link = slot.get("source")
    source = cast("Mapping[str, object]", link) if isinstance(link, dict) else {}
    return made(
        "sheet",
        game,
        animation=slot.get("id"),
        set=source.get("set_id"),
        version=source.get("version"),
        asset=slot.get("sheet_ref"),
    )


def marked(path: str, data: bytes, marks: Marks, engine: str = PLAIN) -> bytes:
    """The file at ``path`` carrying ``marks``; as it was when its kind has no place for them."""
    if not marks:
        return data
    ending = PurePosixPath(path).suffix.lower()
    if ending in PICTURES:
        return with_xmp(data, SPACE, marks)
    if ending == ".json":
        return _json_with(data, marks) if engine != "json" else data
    writer = ENGINES[engine].marks if engine != PLAIN else None
    return writer.write(data.decode("utf-8"), NAME, marks).encode("utf-8") if writer else data


def _json_with(data: bytes, marks: Marks) -> bytes:
    document = json.loads(data)
    if not isinstance(document, dict):
        return data
    held = {**cast("dict[str, object]", document), NAME: marks}
    return json.dumps(held, indent=2).encode("utf-8")


def read(path: Path) -> Marks:
    """What the file at ``path`` says of itself; empty when it says nothing or is gone."""
    try:
        return of_data(path.name, path.read_bytes())
    except OSError:
        return {}


def of_data(name: str, data: bytes) -> Marks:
    """What a file's bytes say of it; ``name`` tells what kind of file it is."""
    ending = PurePosixPath(name).suffix.lower()
    if ending in PICTURES:
        return read_xmp(data, SPACE)
    text = data.decode("utf-8", errors="replace")
    if ending == ".json":
        return _json_marks(text)
    readers = (adapter.marks for adapter in ENGINES)
    return next((found for r in readers if r and (found := r.read(text, NAME))), {})


def _json_marks(text: str) -> Marks:
    try:
        document = json.loads(text)
    except ValueError:
        return {}
    held = cast("dict[str, object]", document).get(NAME) if isinstance(document, dict) else None
    if not isinstance(held, dict):
        return {}
    return {str(k): str(v) for k, v in cast("dict[object, object]", held).items()}
