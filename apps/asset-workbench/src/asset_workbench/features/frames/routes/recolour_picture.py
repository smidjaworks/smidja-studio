"""Recolour one picture, from anywhere a picture is shown (the make list's *recolour…*).

``/recolour/picture/plan.json`` is what the dialog opens with (the picture, the looks it is
offered, the catalog character it shows and the frame sets a look could be laid on too),
``/recolour/picture/groups.json`` its colour groups, ``/recolour/picture/looks*`` the game's
looks kept from it, and ``POST /recolour/picture`` makes the new picture: kept in the library
beside the old one, which is never changed. The picture is a library entry (``library_id``) or
a render the open project holds (``render_id``), which is kept in the library as it is made from.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from sprite_workbench import colours
from sprite_workbench.web.errors import Invalid

from ....catalog.repository import CatalogRepository
from ....services.catalog_database import CatalogDatabase
from ....services.gallery_service import GalleryService
from ....services.saves import SaveFlow
from ....studio import Studio
from ....web.deps import get_catalog_db, get_gallery, get_save_flow, get_studio
from ...catalog import variations_made
from ...catalog.catalog_service import CatalogService
from .. import picture_recolour as pictures
from .. import recolour as recolours

router = APIRouter(prefix="/recolour/picture")

MAX_ID = 200


class PictureBody(BaseModel):
    # The picture: a library entry, or a render the open project holds. One of the two.
    library_id: str | None = Field(default=None, max_length=MAX_ID)
    render_id: str | None = Field(default=None, max_length=MAX_ID)


class TableBody(BaseModel):
    # A picture's colour groups as the page changed them: names, locks, groups joined or split.
    table: dict


class LookBody(PictureBody):
    name: str = Field(max_length=200)
    # Per group id, what happens to it: hue, saturation, lightness, target, flat.
    groups: dict[str, dict]
    # The colour groups the ids come from.
    table: dict


class MakeBody(PictureBody):
    # The look's name, when it has one: the new picture is "<label> · <name>".
    name: str | None = Field(default=None, max_length=200)
    groups: dict[str, dict]
    table: dict
    # Make a variation named <look> of the character the picture shows, with the new
    # picture as its portrait.
    variant: bool = False
    # Lay the look on the picture's frame sets too, each as a new linked set.
    sets: bool = False


def _source(
    studio: Studio, gallery: GalleryService, library_id: str | None, render_id: str | None
) -> pictures.Source:
    if (library_id is None) == (render_id is None):
        raise Invalid("recolour.one_picture", "name one picture: a library id or a render id")
    return pictures.source_of(studio, gallery, library_id, render_id)


def _asked(
    library_id: str | None = Query(None, max_length=MAX_ID),
    render_id: str | None = Query(None, max_length=MAX_ID),
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> pictures.Source:
    """The picture a read is asked about, by its query."""
    return _source(studio, gallery, library_id, render_id)


def _character(
    db: CatalogDatabase, source: pictures.Source
) -> tuple[dict, variations_made.VariationOf | None]:
    """The catalog as it is, and the character the picture shows (None for a render, which no
    character links, and for a picture no character uses)."""
    with db.reading() as session:
        if session is None or source["library"] is None:
            return {}, None
        snapshot = CatalogService(CatalogRepository(session)).snapshot()
    return snapshot, variations_made.character_shown(snapshot, source["library"])


def _sets(
    studio: Studio, db: CatalogDatabase, source: pictures.Source
) -> list[recolours.FamilySet]:
    snapshot, character = _character(db, source)
    theirs = (
        variations_made.sets_of(snapshot, character["id"], str(studio.folder)) if character else []
    )
    return pictures.sets_of(studio, source, theirs)


@router.get("/plan.json")
def plan(
    source: pictures.Source = Depends(_asked),
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
) -> dict:
    """What the dialog opens with: the picture's label and size, the looks it is offered, the
    catalog character it shows (its portrait or one of its references; a variation answers for
    its original) and the frame sets a look made on it could be laid on too."""
    _, character = _character(db, source)
    return {
        "picture": pictures.facts_of(source),
        "looks": pictures.looks_of(studio, source),
        "character": character,
        "sets": _sets(studio, db, source),
    }


@router.get("/groups.json")
def groups(source: pictures.Source = Depends(_asked)) -> dict:
    """The picture's colour groups, found as a set's are (by hue; blacks, greys and whites
    apart). Nothing is kept: the page holds the table and hands it back with a look."""
    return {"table": pictures.groups_of(source)}


@router.post("/groups")
def read_groups(body: TableBody) -> dict:
    """A picture's colour groups as the page changed them (a group named, locked, joined or
    split), answered as read: each group's shades dark to light, its colour, tone and count
    worked out again. Nothing is kept."""
    return {"table": colours.table_of(body.table)}


@router.post("/looks")
def keep_look(
    body: LookBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Keep a look made on the picture with the game; one of that name it was offered is
    replaced. It is offered to everything sharing a root with the picture in the item history."""
    source = _source(studio, gallery, body.library_id, body.render_id)
    roots, _ = pictures.roots_of(studio, source)
    look = body.model_dump(include={"name", "groups", "table"})
    kept = recolours.Looks(studio.folder).keep(
        look, pictures.look_set(source), roots, picture=source["label"]
    )
    return {"look": kept, "looks": pictures.looks_of(studio, source)}


@router.delete("/looks/{look}")
def remove_look(
    look: str,
    source: pictures.Source = Depends(_asked),
    studio: Studio = Depends(get_studio),
) -> dict:
    """Forget a look the picture is offered; what was made by it stays."""
    roots, _ = pictures.roots_of(studio, source)
    recolours.Looks(studio.folder).remove(look, pictures.look_set(source), roots)
    return {"removed": look, "looks": pictures.looks_of(studio, source)}


def _variation(
    db: CatalogDatabase,
    studio: Studio,
    character: variations_made.VariationOf,
    look: str,
    portrait: str,
    made: list[recolours.MadeSet],
) -> variations_made.MadeVariation:
    """The character's variation for the look, the new picture its portrait, its slots pointing
    at the sets made; in a transaction of its own, after the library's and the sets'."""
    renamed = {each["source"]: each["name"] for each in made}
    with db.writing() as session:
        service = CatalogService(CatalogRepository(session))
        return variations_made.make_variation(
            service,
            character["id"],
            look,
            str(studio.folder),
            renamed,
            portrait={"kind": "library", "ref": portrait},
        )


def _laid_on_sets(
    studio: Studio, look: colours.LookKnobs, names: list[str]
) -> list[recolours.MadeSet]:
    """The look laid on each of the picture's sets as a new linked set; none is opened."""
    table = look.get("table")
    if not names or table is None:
        return []
    knobs: recolours.KeptLook = {
        "name": look["name"],
        "groups": look["groups"],
        "table": table,
        "set": "",
        "family": [],
        "at": "",
    }
    return recolours.derive_sets(studio, knobs, names, opens=False)


@router.post("")
def make(
    body: MakeBody,
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    flow: SaveFlow = Depends(get_save_flow),
    db: CatalogDatabase = Depends(get_catalog_db),
) -> dict:
    """Recolour the picture by a look: a new picture kept in the library, labelled
    ``<label> · <look>`` (``recoloured`` for a look without a name), tagged ``recolour`` with
    the source's tags, and linked to the picture it was made from, which is not changed (a
    render is kept in the library first, so the link has both ends). With ``sets``, the look
    is laid on the picture's frame sets too, each a new linked set named ``<set>-<look>``;
    with ``variant``, the character the picture shows gains a variation named <look>
    with the new picture as its portrait and a slot for each set made."""
    source = _source(studio, gallery, body.library_id, body.render_id)
    look = colours.look_of(
        {"name": body.name or pictures.PLAIN, "groups": body.groups, "table": body.table}
    )
    data = pictures.painted(source, look)
    if source["library"] is None:
        (parent,) = flow.library_entries(studio, [str(source["render"])])
        source = pictures.source_of(studio, gallery, parent["id"], None)
    else:
        parent = gallery.entry(source["library"]) or {}
    _, character = _character(db, source)
    names = [each["name"] for each in _sets(studio, db, source)] if body.sets else []
    entry = pictures.keep(studio, flow, parent, source, look["name"], data)
    made = _laid_on_sets(studio, look, names)
    variation = (
        _variation(db, studio, character, look["name"], entry["id"], made)
        if body.variant and character
        else None
    )
    return {
        "picture": {"id": entry["id"], "label": entry.get("label") or ""},
        "look": look["name"],
        "sets": made,
        "variant": variation,
    }
