"""Recolour: the open set's colour groups, the game's looks, and a look laid on sets.

``/build/recolour/groups*`` answers for the open frame set's edit stage: its colour groups as
last found (or changed by hand), and finding them again. ``/build/recolour/looks*`` are the
looks the game keeps that this set is offered. ``/build/recolour/plan.json`` is what the
*recolour · new set* dialog shows, and ``/build/recolour/sets`` makes the sets: one derive
(op ``recolour``) per set chosen, never an edit in place.
"""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from sprite_packer.recolour import GroupTable
from sprite_workbench import Workbench, colours
from sprite_workbench.web.errors import Conflict

from ....catalog.repository import CatalogRepository
from ....services.catalog_database import CatalogDatabase
from ....services.progress import ProgressBoard
from ....studio import Studio
from ....web.deps import (
    get_build_flow,
    get_catalog_db,
    get_progress_board,
    get_studio,
    progress_id,
)
from ...catalog.catalog_service import CatalogService
from ...catalog.variants import MadeVariant, VariantOf, character_using, make_variant
from .. import recolour as recolours
from ..build_flow import BuildFlow

router = APIRouter(prefix="/build/recolour")


class TableBody(BaseModel):
    # The set's colour groups as the page changed them: names, locks, groups joined or split.
    table: dict


class LookBody(BaseModel):
    name: str = Field(max_length=200)
    # Per group id, what happens to it: hue, saturation, lightness, target, flat.
    groups: dict[str, dict]
    # The colour groups the ids come from.
    table: dict


class MakeBody(BaseModel):
    # The look to lay on the sets; it is kept with the game as part of making them.
    look: LookBody
    # The sets to recolour, the open one first.
    sets: list[str] = Field(min_length=1, max_length=recolours.MAX_SETS)
    # The edit page's hand work on the open set, as /build/edit/save takes it.
    frames: dict[int, dict] | None = None
    # The edit stage's revision the page opened with; other frames are refused (409).
    revision: str | None = None
    # Pack each new set's sheet as its source's was, animations and all.
    pack: bool = False
    # Make "<character> · <look>", a variant of the character the sets belong to.
    variant: bool = False


def _open_set(studio: Studio) -> str:
    if studio.active_set is None:
        raise Conflict("frameset.none_open", "no frame set is open")
    return studio.active_set


def _bench(studio: Studio) -> Workbench:
    return cast("Workbench", studio.bench(_open_set(studio)))


def _looks(studio: Studio, name: str) -> list[recolours.KeptLook]:
    roots, _ = recolours.roots_of(studio, name)
    return recolours.Looks(studio.folder).of(name, roots)


def _character(db: CatalogDatabase, studio: Studio, sets: list[str]) -> VariantOf | None:
    with db.reading() as session:
        if session is None:
            return None
        snapshot = CatalogService(CatalogRepository(session)).snapshot()
    return character_using(snapshot, str(studio.folder), sets)


@router.get("/groups.json")
def groups(studio: Studio = Depends(get_studio)) -> dict:
    """The open set's colour groups as last found or changed; ``table`` is null before the first find."""
    name = _open_set(studio)
    table: GroupTable | None = colours.kept(_bench(studio).edit.output)
    return {"set": name, "table": table}


@router.post("/groups/find")
def find_groups(
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Find the open set's colour groups again, in its frames with the kept hand work laid on,
    and keep them. A group that still stands for the same colour keeps its name and its lock.
    Watchable (``X-Progress-Id``): a frame read at a time."""
    name = _open_set(studio)
    stage = _bench(studio).edit
    job = board.job(watch, "finding the colours", total=len(stage.paths))
    try:
        table = colours.find(stage, on_progress=job.counts)
    finally:
        job.done()
    return {"set": name, "table": table}


@router.put("/groups")
def keep_groups(body: TableBody, studio: Studio = Depends(get_studio)) -> dict:
    """Keep the open set's colour groups as the page changed them, and answer them as read."""
    name = _open_set(studio)
    return {"set": name, "table": colours.keep(_bench(studio).edit.output, body.table)}


@router.get("/looks.json")
def looks(studio: Studio = Depends(get_studio)) -> dict:
    """The looks the open set is offered: those made on it or on a set made from the same source."""
    name = _open_set(studio)
    return {"set": name, "looks": _looks(studio, name)}


@router.post("/looks")
def keep_look(body: LookBody, studio: Studio = Depends(get_studio)) -> dict:
    """Keep a look with the game; one of that name the open set was offered is replaced."""
    name = _open_set(studio)
    roots, _ = recolours.roots_of(studio, name)
    kept = recolours.Looks(studio.folder).keep(body.model_dump(), name, roots)
    return {"look": kept, "looks": _looks(studio, name)}


@router.delete("/looks/{look}")
def remove_look(look: str, studio: Studio = Depends(get_studio)) -> dict:
    """Forget a look; the sets made by it stay."""
    name = _open_set(studio)
    roots, _ = recolours.roots_of(studio, name)
    recolours.Looks(studio.folder).remove(look, name, roots)
    return {"removed": look, "looks": _looks(studio, name)}


@router.get("/plan.json")
def plan(
    studio: Studio = Depends(get_studio), db: CatalogDatabase = Depends(get_catalog_db)
) -> dict:
    """What *recolour · new set* shows: the open set and every other set of the game made from
    the same source (each with its frames and whether it has a saved sheet), the looks kept,
    and the catalog character the sets belong to, when one does."""
    name = _open_set(studio)
    sets = recolours.family_sets(studio, name)
    return {
        "set": name,
        "sets": sets,
        "looks": _looks(studio, name),
        "character": _character(db, studio, [each["name"] for each in sets]),
    }


def _variant(
    db: CatalogDatabase, studio: Studio, look: str, made: list[recolours.MadeSet]
) -> MadeVariant | None:
    """The variant of the character the recoloured sets belong to, in a transaction of its own
    (the packs that follow write the catalog too); None when no character uses them."""
    character = _character(db, studio, [each["source"] for each in made])
    if character is None:
        return None
    renamed = {each["source"]: each["name"] for each in made}
    with db.writing() as session:
        service = CatalogService(CatalogRepository(session))
        return make_variant(service, character["id"], look, str(studio.folder), renamed)


@router.post("/sets")
def make(
    body: MakeBody,
    studio: Studio = Depends(get_studio),
    db: CatalogDatabase = Depends(get_catalog_db),
    flow: BuildFlow = Depends(get_build_flow),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Lay a look on the chosen sets: each becomes a new linked set named ``<set>-<look>``, the
    open one's opened. The look is kept with the game first. With ``variant``, the character
    the sets belong to gains a variant whose slots point at the new sets; with ``pack``, each
    new set whose source has a saved sheet is packed as it was, its animations with it.
    Watchable and stoppable between sets."""
    name = _open_set(studio)
    if body.sets[0] != name:
        raise Conflict(
            "recolour.not_the_open_set",
            "the first set to recolour is the open one, {name}",
            name=name,
        )
    roots, _ = recolours.roots_of(studio, name)
    look = recolours.Looks(studio.folder).keep(body.look.model_dump(), name, roots)
    job = board.job(watch, "recolouring", total=len(body.sets))
    try:
        made = recolours.derive_sets(
            studio,
            look,
            list(dict.fromkeys(body.sets)),
            frames=body.frames,
            revision=body.revision,
            heard=job.counts,
            should_stop=job.should_stop,
        )
        variant = _variant(db, studio, look["name"], made) if body.variant and made else None
        if body.pack:
            job.phase("packing the sheets")
            recolours.pack_sets(studio, flow, made)
    finally:
        job.done()
    return {
        "look": look,
        "sets": made,
        "opened": studio.active_set,
        "variant": variant,
        "all": studio.sets(),
    }
