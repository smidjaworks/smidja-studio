"""Recolour one picture of the assets: a new picture beside it, never a change to it.

The edit stage recolours a frame set (``recolour.py``); this is the same work on one
picture, from wherever a picture is shown: its colour groups found by the same finder, a look
laid on it by the same arithmetic (``sprite_packer.recolour``, through
``sprite_workbench.colours``), and the result kept in the library through the save flow,
labelled ``<label> · <look>``, tagged ``recolour`` and linked to the picture it was made from.

A look made on a picture is the game's like any other (``recolours.json``): it is offered to
whatever shares a root with the picture in the item history, so a portrait's look can be worn
by the sets made from that portrait, and theirs by it. Its table sorts their pixels by the
same rule, which is what lets "also its sets" lay the picture's look on them.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import TypedDict

from PIL import Image

from sprite_packer.recolour import GroupTable, find_groups, recolour_image
from sprite_workbench import colours
from sprite_workbench.web.errors import Invalid, Missing

from ... import lineage
from ...marks import clean_tags
from ...services.gallery_service import GalleryService
from ...services.library_keeper import library_node
from ...services.saves import Made, SaveFlow
from ...studio import Studio
from . import recolour as recolours

# What every recoloured picture is tagged, and what a look without a name is called.
TAG = "recolour"
PLAIN = "recoloured"
MAX_LABEL = 120
ROLE = "recoloured from"


class Source(TypedDict):
    """The picture to recolour: a library entry (``library``) or a render the project holds
    (``render``), its file, what it is called and what it is tagged."""

    library: str | None
    render: str | None
    file: Path
    label: str
    tags: list[str]


class Facts(TypedDict):
    """A picture as the dialog's head says it."""

    label: str
    width: int
    height: int


def _from_library(gallery: GalleryService, library_id: str) -> Source:
    entry = gallery.entry(library_id)
    if entry is None:
        raise Missing("library.image_missing", "no such image in the library: {id}", id=library_id)
    kind = entry.get("kind") or "still"
    if kind != "still":
        raise Invalid(
            "recolour.not_a_picture", "a {kind} is not recoloured, only a picture", kind=kind
        )
    file = Path(entry["file"])
    return {
        "library": library_id,
        "render": None,
        "file": file,
        "label": str(entry.get("label") or file.stem),
        "tags": list(entry.get("tags") or []),
    }


def source_of(
    studio: Studio, gallery: GalleryService, library_id: str | None, render_id: str | None
) -> Source:
    """The picture named by a library id or a held render's id; a clip, a track, a sheet or an
    animation is refused, since only a single picture is recoloured."""
    if library_id is not None:
        return _from_library(gallery, library_id)
    image = studio.generate.picture(str(render_id), "only a picture is recoloured")
    file = Path(image["file"])
    return {
        "library": None,
        "render": str(render_id),
        "file": file,
        "label": str(image.get("label") or file.stem),
        # A render's tags live on its assets row.
        "tags": studio.generate.tags_of([str(render_id)]).get(str(render_id), []),
    }


def opened(source: Source) -> Image.Image:
    """The picture's pixels; a file that is gone or is no picture is refused."""
    try:
        with Image.open(source["file"]) as held:
            return held.convert("RGBA")
    except (OSError, ValueError):
        raise Missing(
            "recolour.picture_unreadable",
            "{name} could not be read as a picture",
            name=source["label"],
        ) from None


def facts_of(source: Source) -> Facts:
    width, height = opened(source).size
    return {"label": source["label"], "width": width, "height": height}


def groups_of(source: Source) -> GroupTable:
    """The picture's colour groups, found as a set's are. Nothing is kept: the dialog holds
    the table, and a look carries its own."""
    return find_groups([opened(source)], total=1)


def look_set(source: Source) -> str:
    """What a look made on this picture says for the set it was made on."""
    if source["library"] is not None:
        return f"library:{source['library']}"
    return f"render:{source['render']}"


def roots_of(studio: Studio, source: Source) -> tuple[list[str], list[dict[str, object]]]:
    """The picture's roots in the game's item history (see ``recolour.roots_of_item``)."""
    if source["library"] is not None:
        me = lineage.ref("library", None, source["library"])
    else:
        me = lineage.ref("render", studio.folder, str(source["render"]))
    return recolours.roots_of_item(studio, me)


def looks_of(studio: Studio, source: Source) -> list[recolours.KeptLook]:
    """The looks the picture is offered: made on it, or on something sharing a root with it."""
    roots, _ = roots_of(studio, source)
    return recolours.Looks(studio.folder).of(look_set(source), roots)


def picture_sets(
    studio: Studio, source: Source, character_sets: list[str]
) -> list[recolours.FamilySet]:
    """The frame sets a look made on the picture can be laid on: those made from the same
    source as it, and the ones its catalog character's animations are made of."""
    _, tops = roots_of(studio, source)
    counts = {s["name"]: int(s.get("count") or 0) for s in studio.sets()}
    names = dict.fromkeys([*recolours.sets_under(studio, tops), *character_sets])
    return [
        {"name": name, "count": counts[name], "sheet": recolours.has_sheet(studio, name)}
        for name in names
        if name in counts
    ]


def label_of(source: Source, look: str) -> str:
    return f"{source['label']} · {look}"[:MAX_LABEL]


def painted(source: Source, look: colours.LookKnobs) -> bytes:
    """The picture with the look laid on it, as a PNG. A look that changes no pixel of it is
    refused: it would keep a copy of the picture as it is."""
    table = look.get("table")
    if table is None:
        raise Invalid(
            "recolour.look_invalid",
            "the look does not read: {reason}",
            reason="it carries no colour groups",
        )
    before = opened(source)
    after = recolour_image(before, table, {"groups": colours.moved(look["groups"], table)})
    if after.tobytes() == before.tobytes():
        raise Invalid("recolour.nothing_moves", "the look changes no colour of this picture")
    buffer = io.BytesIO()
    after.save(buffer, "PNG")
    return buffer.getvalue()


def keep(
    studio: Studio, flow: SaveFlow, parent: dict, source: Source, look: str, data: bytes
) -> dict:
    """The recoloured picture as a new library entry, linked to ``parent`` (the library entry
    it was made from) by the step ``recolour`` with the look's name as its detail."""
    made: Made = {
        "parents": [{**library_node(parent), "role": ROLE}],
        "op": "recolour",
        "detail": look,
    }
    tags = clean_tags([*source["tags"], TAG], strict=False)
    return flow.made_picture(studio, data, label=label_of(source, look), tags=tags, made=made)
