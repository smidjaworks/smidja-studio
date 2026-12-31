"""The catalog: what the game needs and which of it exists.

Reads answer the whole catalog, the coverage matrix or the gap list; writes are one
``save`` and one ``remove`` per kind of thing. A save with an ``id`` updates and keeps
every field it does not mention; without one it creates. Each game has its own
catalog (``catalog.sqlite3`` in its ``.asset-workbench/``), made on the first write.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from sprite_workbench.web.errors import Invalid, Missing

from .... import frameset, model_licences, model_prompts
from ....board_shapes import Item
from ....catalog.coverage import Coverage, Listing
from ....catalog.models import (
    AnimationBody,
    AnimTypeBody,
    ApplyPresetBody,
    ApplyTemplateBody,
    AreaBody,
    AssetBody,
    AssetFromImagesBody,
    AssetTypeBody,
    AssignBody,
    BackgroundBody,
    BackgroundFromImagesBody,
    CharacterBoardBody,
    CharacterBody,
    CharacterFromImagesBody,
    CharacterItemBody,
    CharacterReferencesBody,
    CharacterRefsBody,
    CharacterRelationBody,
    DumpBody,
    GameBody,
    ItemSlotBody,
    LayerPresetBody,
    PicturesBody,
    RemoveRefsBody,
    RequirementBody,
    SceneBody,
    SoundTabBody,
    TagRuleBody,
    TemplateBody,
    VariationBody,
)
from ....catalog.removal import Removal
from ....catalog.repository import CatalogRepository
from ....catalog.repository.items import HeldSent, ItemSlotRow, ItemSlotSent
from ....catalog.repository.relations import RelationRow
from ....catalog.repository.variations import NewVariation, VariationSent
from ....catalog.rows import find_character
from ....services.catalog_database import CatalogDatabase
from ....services.comfy_service import ComfyService
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from ....services.saves import Pick, SaveFlow
from ....services.settings_service import SettingsService
from ....services.thumbs_cache import ThumbCache
from ....studio import Studio
from ....web.deps import (
    get_catalog,
    get_catalog_db,
    get_catalog_writer,
    get_comfy,
    get_gallery,
    get_registry,
    get_save_flow,
    get_settings,
    get_studio,
    get_thumb_cache,
    request_studio,
)
from ....web.imaging import thumb_response
from ....web.wire import IdBody, IdsBody, attachment
from .. import catalog_assign, played
from .. import recipe_steps as _recipe_steps  # noqa: F401 -- registers the assign step
from ..catalog_links import (
    game_set,
    known_project,
    link_check,
    project_sets_of,
    same_path,
    set_named,
    version_folder,
    with_ids,
)
from ..catalog_service import CatalogService
from ..character_sizes import character_sizes, portrait_height, standing_for
from ..exports import game as game_export
from ..exports import godot_sync
from ..exports import licences as game_licences
from ..exports.engines import Engine, engine_list
from ..exports.sounds_found import SoundSource, source_of
from ..slot_drawing import drawing

router = APIRouter()


def _sent(body: BaseModel) -> dict:
    """Only what the page sent, so an update keeps every field it did not mention."""
    return body.model_dump(exclude_unset=True)


# ---- reads -----------------------------------------------------------------------------


def _thing(item: Item) -> dict[str, object]:
    """A board thing as a character's board row shows it: its name, or its text's start."""
    text = item["text"].strip().splitlines() if item["kind"] == "note" else []
    named = item["name"] if item["kind"] == "picture" or item["kind"] == "group" else ""
    label = named or (text[0][:40] if text else "") or item["kind"]
    source = item["source"] if item["kind"] == "picture" else None
    return {"id": item["id"], "kind": item["kind"], "label": label, "source": source}


def _name_boards(characters: list[dict], studio: Studio | None) -> None:
    """Each board link of the game open now gets its board's name (null once the board is
    gone), whether it was removed, and its things that are still there."""
    if studio is None:
        return
    state = studio.boards.state()
    names = {b["id"]: (b["name"], False) for b in state["boards"]}
    names.update({b["id"]: (b["name"], True) for b in state["removed"]})
    for character in characters:
        for link in character["boards"]:
            link["here"] = same_path(link["project"], str(studio.folder))
            if not link["here"] or link["board_id"] not in names:
                link["name"], link["things"] = None, []
                continue
            link["name"], link["removed"] = names[link["board_id"]]
            items = {it["id"]: it for it in studio.boards.board(link["board_id"]).read()["items"]}
            link["things"] = [_thing(items[i]) for i in link["item_ids"] if i in items]


@router.get("/catalog.json")
def catalog(
    request: Request,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    check = link_check(registry, gallery)
    snapshot = service.snapshot(check)
    _name_boards(snapshot["characters"], request_studio(request))
    # A slot linked to a sheet and no animation file of its own plays the animation it names there.
    for slot in snapshot["animations"]:
        if slot.get("sheet_ref") and slot.get("sheet_ok") is not False and not slot.get("anim_ref"):
            slot["draw"] = drawing(
                slot["sheet_ref"],
                slot.get("anim_name"),
                check.entry,
                slot.get("fps"),
                check.manifest,
            )
    return {**snapshot, "exists": service.exists(), "summary": service.summary(snapshot)}


@router.get("/catalog/framesets.json")
def framesets(registry: Registry = Depends(get_registry)) -> dict:
    """Every project's frame sets, for the link picker: a link can point at any of them. A set
    of the game's carries its row's ``id``, which a link names it by."""
    return {
        "projects": [
            {
                "id": p["id"],
                "label": p["label"],
                "path": p["path"],
                "sets": with_ids(p, project_sets_of(p)),
            }
            for p in registry.known()
        ]
    }


@router.get("/catalog/frameset/thumb")
def frameset_thumb(
    request: Request,
    name: str,
    project: str | None = None,
    w: int = Query(default=320),
    index: int = Query(default=0, ge=0),
    version: int | None = Query(default=None, ge=1),
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A frame set's first frame (the ``index``-th, the last if past the end), for a portrait that
    points at the set rather than at one picture and for the frame sets place's strips. Without
    ``project`` the set is looked for in the open game's folders, the open project's first.
    ``version`` reads that version's frames (the set's own are version 1); without it, the
    current version's, the frames every place works on."""
    if project:
        known = known_project(registry, project)
        held = set_named(known, name)
        found = None if held is None else (known, held)
    else:
        found = game_set(registry, name)
    if found is None:
        raise Missing("frameset.missing", "no frame set {name}", name=name)
    known, held = found
    folder = Path(held["path"]) if version == 1 else version_folder(known, held, version)
    try:
        files = frameset.image_files(folder)
    except (
        OSError
    ):  # the set is listed but its folder has gone: the same 404 as a set that is not there
        raise Missing("frameset.missing", "no frame set {name}", name=name) from None
    if not files:
        raise Missing("frameset.missing", "no frame set {name}", name=name)
    chosen = files[min(index, len(files) - 1)]
    return thumb_response(str(chosen), f"frameset:{folder}:{index}", w, cache, request)


@router.get("/catalog/characters/{character_id}/sizes.json")
def sizes_of_character(
    character_id: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
) -> dict:
    """How tall the character stands in each frame set its animations link to, measured."""
    return character_sizes(service.snapshot(), character_id, registry)


@router.get("/catalog/characters/{character_id}/portrait-height.json")
def portrait_height_of_character(
    character_id: str,
    service: CatalogService = Depends(get_catalog),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """How tall the character stands in its portrait, measured: a standing height for a
    character no frame set is linked to yet."""
    return portrait_height(service.snapshot(), character_id, gallery.entry)


@router.get("/catalog/standing.json")
def standing(
    service: CatalogService = Depends(get_catalog), studio: Studio = Depends(get_studio)
) -> dict:
    """The catalog character the open frame set belongs to (its row's) and the height it stands
    at, for the pages that compare a set's frames with it."""
    held = studio.set_rows.by_name().get(studio.active_set or "")
    return standing_for(service.snapshot(), held["character_id"] if held else None)


@router.get("/catalog/coverage.json", response_model=None)
def coverage(service: CatalogService = Depends(get_catalog)) -> Coverage:
    return service.coverage()


@router.get("/catalog/gaps.json", response_model=None)
def gaps(
    scope: str = "project",
    priority: str | None = None,
    status: list[str] = Query(default=[]),
    service: CatalogService = Depends(get_catalog),
) -> Listing:
    return service.gaps(scope, priority, status)


@router.get("/catalog/history.json")
def history(kind: str, id: str, service: CatalogService = Depends(get_catalog)) -> dict:
    return {"history": service.history(kind, id)}


@router.get("/catalog/export")
def export(
    format: str = "md",
    group: str = "character",
    include: str = "gaps",
    scope: str = "project",
    service: CatalogService = Depends(get_catalog),
) -> Response:
    text, extension = service.export("", format, group, include, scope)
    media = "text/markdown; charset=utf-8" if extension == "md" else "text/csv; charset=utf-8"
    return attachment(text, media, f"hand-off.{extension}")


class GameExportBody(BaseModel):
    """What to write and where: the engine, the game's folder, the id pattern, which sheets and what else."""

    engine: str = "godot"
    folder: str = ""
    pattern: str = game_export.DEFAULT_PATTERN
    which: str = "approved"
    # Each base and each of its variations in a folder of its own, or the bases alone.
    variations: str = "each"
    # A type a variation follows written again under its folder, from the base's sheet; else
    # the manifest says it follows the base's.
    write_followed: bool = False
    frame_data: bool = True
    manifest: bool = True
    hold_drift: bool = True
    # A file changed in the game since it was exported: stop (ask), leave it (keep) or write over it.
    conflicts: str | None = None
    # Before conflicts: true is conflicts replace.
    replace: bool = False
    # The animations ticked in the dialog; left out, the sheets the plan ticks by itself.
    only: list[str] | None = None
    # The characters' sounds, nobody's and the recorded lines too, in the folder's sounds/ and
    # voices/, and a sounds.json of them.
    sounds: bool = False
    # The sounds ticked, by id; left out, those the plan ticks by itself.
    only_sounds: list[str] | None = None


# What the body says apart from the export's options.
_CHOSEN = {"only", "sounds", "only_sounds"}


def _atlas_of(gallery: GalleryService):
    """A library sheet's atlas by its entry id, for the slots that name one of its animations."""
    return catalog_assign.atlas_reader(gallery)


def _sounds_of(
    body: GameExportBody, service: CatalogService, gallery: GalleryService
) -> SoundSource | None:
    """The sounds to export, when they were asked for."""
    if not body.sounds:
        return None
    return source_of(service.sounds(), gallery.entry, body.only_sounds)


@router.get("/catalog/export/game/engines.json", response_model=None)
def game_export_engines() -> list[Engine]:
    """The engines a game export writes its sheets for, as its dialog offers them; ``plain`` (no
    engine's file) is the dialog's own."""
    return engine_list()


@router.post("/catalog/export/game/plan", response_model=None)
def game_export_plan(
    body: GameExportBody,
    request: Request,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> game_export.Planned:
    """The sheets an export would write, one row each, and the assets.json it would keep; with
    ``sounds``, the same of the sounds. Writes nothing, but the open Godot game's art folder is made when it is the folder and not there."""
    godot_sync.make_art(request_studio(request), body.folder)
    return game_export.plan(
        service.rows(),
        registry,
        cast(game_export.ExportSent, body.model_dump(exclude=_CHOSEN)),
        body.only,
        atlas_of=_atlas_of(gallery),
        sounds=_sounds_of(body, service, gallery),
    )


@router.post("/catalog/export/game/licences", response_model=None)
def game_licences_check(
    body: GameExportBody,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
    comfy: ComfyService = Depends(get_comfy),
    settings: SettingsService = Depends(get_settings),
    studio: Studio = Depends(get_studio),
) -> game_licences.LicenceCheck:
    """The files the game export put in the game's folder, each with the pipelines and models it
    came from and what their licences let a studio where settings say it is do. Writes nothing."""
    return game_licences.check(
        service.rows(),
        registry,
        comfy,
        cast(game_export.ExportSent, body.model_dump(exclude=_CHOSEN)),
        model_licences.studio_region(settings.get()),
        heard=service.sounds(),
        entry_of=gallery.entry,
        work=studio.folder,
        atlas_of=_atlas_of(gallery),
    )


@router.post("/catalog/export/game", response_model=None)
def game_export_write(
    body: GameExportBody,
    request: Request,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> game_export.Exported:
    """Pack the ticked sheets into the game's folder, each with its atlas (and the engine's file), and
    keep an assets.json of them. A file changed in the game stops the write unless conflicts says
    keep or replace. Into the open Godot game's art folder, the SpriteFrames name their sheets by
    ``res://`` path, as sync writes them (ADR 0006); that folder is made when it is not there."""
    studio = request_studio(request)
    godot_sync.make_art(studio, body.folder)
    return game_export.export(
        service.rows(),
        registry,
        cast(game_export.ExportSent, body.model_dump(exclude=_CHOSEN)),
        body.only,
        atlas_of=_atlas_of(gallery),
        sheet_path=godot_sync.sheet_path_for(studio, body.folder, body.engine),
        game=godot_sync.game_id(studio),
        sounds=_sounds_of(body, service, gallery),
    )


@router.get("/catalog/dump")
def dump(service: CatalogService = Depends(get_catalog)) -> dict:
    return service.dump()


# ---- writes ----------------------------------------------------------------------------


@router.post("/catalog/restore")
def restore(
    body: DumpBody, request: Request, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    service.restore(body.model_dump(), overwrite=request.headers.get("x-overwrite") == "1")
    return {"restored": True}


@router.post("/catalog/anim-types/save")
def save_anim_type(
    body: AnimTypeBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    return service.save_anim_type(_sent(body))


@router.post("/catalog/anim-types/remove")
def remove_anim_type(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_anim_type(body.id)
    return {"removed": body.id}


@router.post("/catalog/anim-types/reorder")
def reorder_anim_types(
    body: IdsBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    service.reorder_anim_types(body.ids)
    return {"ids": body.ids}


@router.post("/catalog/game")
def save_game(body: GameBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """How the game is seen (side, top_down, isometric; null forgets it)."""
    return service.save_game(_sent(body))


@router.post("/catalog/templates/save")
def save_template(
    body: TemplateBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    return service.save_template(_sent(body))


@router.post("/catalog/templates/remove")
def remove_template(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_template(body.id)
    return {"removed": body.id}


def _boards(links: list[dict], request: Request) -> list[dict]:
    """Board links with their game: one sent without names the game open now."""
    if all(link.get("project") for link in links):
        return links
    folder = str(get_studio(request).folder)
    return [{**link, "project": link.get("project") or folder} for link in links]


@router.post("/catalog/characters/save")
def save_character(
    body: CharacterBody, request: Request, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    data = _sent(body)
    if data.get("boards") is not None:
        data["boards"] = _boards(data["boards"], request)
    return service.save_character(data)


def _picked(
    body: PicturesBody, gallery: GalleryService, *, only_portrait: bool = False
) -> list[Pick]:
    """The pictures a thing is made from, in the body's order. ``only_portrait`` is just that
    one (an asset or a background links a single picture)."""
    picked: list[Pick] = [
        *(("render", ref) for ref in body.render_ids),
        *(("library", ref) for ref in body.library_ids),
        *(("board", ref) for ref in body.board_pictures),
    ]
    if not picked:
        raise Invalid("catalog.no_images", "pick at least one image")
    if not 0 <= body.portrait < len(picked):
        raise Invalid("catalog.portrait_not_chosen", "the portrait is one of the images")
    if only_portrait:
        picked = [picked[body.portrait]]
    for kind, ref in picked:
        if kind == "library":
            gallery.require(ref)
    return picked


# What a picture that is not in the library yet is linked as while the save is tried.
NOT_KEPT_YET = "0" * 8


def _kept_then_saved(
    db: CatalogDatabase,
    flow: SaveFlow,
    studio: Studio,
    picked: list[Pick],
    save: Callable[[CatalogService, list[str]], dict[str, object]],
) -> dict[str, object]:
    """``save`` with the library ids of ``picked``, in order: renders and board pictures are kept
    in the library on the way. The library writes through the same file, one writer at a time, so
    they are kept before the catalog's session opens; the save is tried first and taken back, so
    what it refuses is refused before any picture is kept."""
    tried = [ref if kind == "library" else NOT_KEPT_YET for kind, ref in picked]
    with db.writing() as session:
        save(CatalogService(CatalogRepository(session)), tried)
        session.rollback()
    ids = flow.into_library(studio, picked)  # a board picture gone: KeyError
    with db.writing() as session:
        return save(CatalogService(CatalogRepository(session)), ids)


def _given(body: BaseModel, *keys: str) -> dict:
    return {key: getattr(body, key) for key in keys if getattr(body, key) is not None}


@router.post("/catalog/characters/sound-tab")
def sound_tab(
    body: SoundTabBody,
    service: CatalogService = Depends(get_catalog),
    studio: Studio = Depends(get_studio),
) -> dict:
    """generate… on a character's sounds: a new generate tab, made the active one, holding one
    prompt for the action's sound (``sound.action``, from the character's description), to run
    on an audio pipeline the person picks there. What it makes is kept and then linked."""
    snapshot = service.snapshot()
    character = find_character(snapshot, body.character_id)
    if character is None:
        raise Missing("catalog.missing", "no such {what}", what="character")
    action = _action_name(snapshot, body)
    prompt = model_prompts.render(
        "sound.action",
        name=character["name"],
        description=character["description"] or character["name"],
        action=action,
    )
    label = f"{character['name']} · {action}"
    return studio.tabs.create(prompts=[{"prompt": prompt, "label": label}], name=label[:40])


def _action_name(snapshot: dict, body: SoundTabBody) -> str:
    """The action's words: the animation type's name, or the voice line's ("say greet")."""
    voice = " ".join((body.voice or "").split())
    if bool(body.anim_type_id) == bool(voice):
        raise Invalid("catalog.sound_action", "a sound is an animation's or a voice line's")
    if voice:
        return f"say {voice}"
    found = next((a for a in snapshot["anim_types"] if a["id"] == body.anim_type_id), None)
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    return found["name"]


@router.post("/catalog/characters/from-images")
def character_from_images(
    body: CharacterFromImagesBody,
    db: CatalogDatabase = Depends(get_catalog_db),
    gallery: GalleryService = Depends(get_gallery),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Make a character out of generated images: the library keeps them, the catalog links them."""
    given = _given(body, "role", "description", "tags")
    if body.board is not None:
        given["boards"] = [
            {**body.board.model_dump(), "project": body.board.project or str(studio.folder)}
        ]

    def save(service: CatalogService, ids: list[str]) -> dict[str, object]:
        links = [{"kind": "library", "ref": library_id} for library_id in ids]
        portrait = links[body.portrait]
        return service.save_character(
            {"name": body.name, "portrait": portrait, "references": links, **given}
        )

    return _kept_then_saved(db, flow, studio, _picked(body, gallery), save)


@router.post("/catalog/assets/from-images")
def asset_from_images(
    body: AssetFromImagesBody,
    db: CatalogDatabase = Depends(get_catalog_db),
    gallery: GalleryService = Depends(get_gallery),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Make an asset out of a picture: the library keeps it, the asset links it as its source."""
    given = _given(body, "type_id", "priority", "w", "h", "notes", "tags")

    def save(service: CatalogService, ids: list[str]) -> dict[str, object]:
        source = {"kind": "library", "ref": ids[0]}
        return service.save_asset({"name": body.name, "source": source, **given})

    return _kept_then_saved(db, flow, studio, _picked(body, gallery, only_portrait=True), save)


@router.post("/catalog/backgrounds/from-images")
def background_from_images(
    body: BackgroundFromImagesBody,
    db: CatalogDatabase = Depends(get_catalog_db),
    gallery: GalleryService = Depends(get_gallery),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Make a background out of a picture, in an area there is or a new one."""
    if not body.area_id and not (body.area_name or "").strip():
        raise Invalid("catalog.background_owner", "a background belongs to an area")
    given = _given(body, "type", "tileable", "priority", "w", "h", "notes", "tags")

    def save(service: CatalogService, ids: list[str]) -> dict[str, object]:
        area_id = body.area_id or service.save_area({"name": (body.area_name or "").strip()})["id"]
        source = {"kind": "library", "ref": ids[0]}
        made = service.save_background(
            {"name": body.name, "source": source, "area_id": area_id, **given}
        )
        return {**made, "area_id": area_id}

    return _kept_then_saved(db, flow, studio, _picked(body, gallery, only_portrait=True), save)


# What the references picker can send: the picture kinds, a frame set linked as it is.
PICTURE_KINDS = ("render", "library", "board", "frameset")


def _check_references(body: CharacterReferencesBody, gallery: GalleryService) -> None:
    if not body.render_ids and not body.pictures:
        raise Invalid("catalog.no_images", "pick at least one image")
    if body.portrait is not None and not 0 <= body.portrait < len(body.pictures):
        raise Invalid("catalog.portrait_not_chosen", "the portrait is one of the images")
    for picture in body.pictures:
        if picture.kind not in PICTURE_KINDS:
            raise Invalid(
                "catalog.link_malformed",
                "a link is {{kind: {kinds}, ref}}",
                kinds=" or ".join(PICTURE_KINDS),
            )
        if picture.kind == "library":
            gallery.require(picture.ref)


@router.post("/catalog/characters/add-references")
def add_character_references(
    body: CharacterReferencesBody,
    db: CatalogDatabase = Depends(get_catalog_db),
    gallery: GalleryService = Depends(get_gallery),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """More pictures a character is drawn from (rotate's views, the references picker): renders
    and board pictures are kept in the library, the character links them after the ones it has."""
    _check_references(body, gallery)
    picks: list[Pick] = [("render", ref) for ref in body.render_ids]
    for picture in body.pictures:
        if picture.kind == "render":
            picks.append(("render", picture.ref))
        elif picture.kind == "board":
            picks.append(("board", picture.ref))
    role = {"role": body.role} if body.role else {}

    def save(service: CatalogService, kept: list[str]) -> dict[str, object]:
        ids = iter(kept)
        links = [{"kind": "library", "ref": next(ids)} for _ in body.render_ids]
        picked = [
            {"kind": "library", "ref": next(ids)}
            if picture.kind in ("render", "board")
            else picture.model_dump(exclude_none=True)
            for picture in body.pictures
        ]
        added = service.add_references(body.id, [{**link, **role} for link in links + picked])
        if body.portrait is not None:
            service.save_character({"id": body.id, "portrait": picked[body.portrait]})
        return {"id": body.id, "added": added}

    return _kept_then_saved(db, flow, studio, picks, save)


@router.post("/catalog/characters/refs/update")
def update_character_refs(
    body: CharacterRefsBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Say what some pictures of a character's gallery are (a reference, promotional or concept
    art), or put a caption under them; only a reference is ever sent to a render."""
    if body.role is None and body.caption is None:
        raise Invalid("catalog.reference_no_change", "say a role or a caption to set")
    changed = service.update_refs(body.character_id, body.ids, body.role, body.caption)
    return {"id": body.character_id, "changed": changed}


@router.post("/catalog/characters/refs/remove")
def remove_character_refs(
    body: RemoveRefsBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict[str, str | int]:
    """Take some pictures out of a character's gallery, and no other; the files stay."""
    return {"id": body.character_id, "removed": service.remove_refs(body.character_id, body.ids)}


@router.post("/catalog/characters/boards/add")
def add_character_board(
    body: CharacterBoardBody,
    request: Request,
    service: CatalogService = Depends(get_catalog_writer),
) -> dict[str, str | int]:
    """Link a board to the character it was made on, after the boards it has."""
    (link,) = _boards([body.board.model_dump()], request)
    return {"id": body.character_id, "added": service.add_board(body.character_id, link)}


@router.post("/catalog/characters/boards/remove")
def remove_character_board(
    body: CharacterBoardBody,
    request: Request,
    service: CatalogService = Depends(get_catalog_writer),
) -> dict[str, str | int]:
    """Unlink one board from a character; the board and the other links stay as they are."""
    (link,) = _boards([body.board.model_dump()], request)
    removed = service.remove_board(body.character_id, link["project"], link["board_id"])
    return {"id": body.character_id, "removed": removed}


@router.get("/catalog/removal", response_model=None)
def removal(
    kind: str,
    id: str,
    request: Request,
    service: CatalogService = Depends(get_catalog),
) -> Removal:
    """What removing a character or an area (``kind``) takes with it, and what it leaves
    without it: the one table every remove dialog of theirs shows."""
    studio = request_studio(request)
    return service.removal(
        kind, id, lambda ref: 0 if studio is None else studio.boards.character_cards(ref)
    )


@router.post("/catalog/characters/remove")
def remove_character(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_character(body.id)
    return {"removed": body.id}


@router.post("/catalog/relations/save", response_model=None)
def save_character_relation(
    body: CharacterRelationBody, service: CatalogService = Depends(get_catalog_writer)
) -> RelationRow:
    """Tie two characters ("from is to's label"), or change a tie; one per ordered pair, and a
    tie both ways is the only one of its reverse pair."""
    return service.save_character_relation(_sent(body))


@router.post("/catalog/relations/remove")
def remove_character_relation(
    body: IdBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict[str, str]:
    service.remove_character_relation(body.id)
    return {"removed": body.id}


@router.post("/catalog/apply-template")
def apply_template(
    body: ApplyTemplateBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    service.apply_template(body.character_id, body.template_id, body.clear_overrides)
    return {"character_id": body.character_id, "template_id": body.template_id}


@router.post("/catalog/requirements/set")
def set_requirement(
    body: RequirementBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    service.set_requirement(body.character_id, body.anim_type_id, body.mode)
    return {"character_id": body.character_id, "anim_type_id": body.anim_type_id, "mode": body.mode}


@router.post("/catalog/animations/save")
def save_animation(
    body: AnimationBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    data = _sent(body)
    directions = data.pop("directions", None)
    if directions:
        return {"animations": service.save_animations(data, directions)}
    return {"animations": [service.save_animation(data)]}


@router.post("/catalog/animations/remove")
def remove_animation(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_animation(body.id)
    return {"removed": body.id}


@router.get("/catalog/sheet-animations")
def sheet_animations(entry_id: str, gallery: GalleryService = Depends(get_gallery)) -> dict:
    """A library sheet's named animations, which the assign dialog offers once the sheet is picked."""
    entry = gallery.require(entry_id)
    return {"animations": catalog_assign.sheet_animations(entry)}


@router.get("/catalog/played")
def played_entry(
    entry_id: str, animation: str = "", gallery: GalleryService = Depends(get_gallery)
) -> dict:
    """What a library sheet or animation file plays, for a place that draws it live by its
    library id (a picture on a board): a sheet's ``animation``, or its first."""
    entry = gallery.require(entry_id)
    return dict(played.played(entry, animation or None))


@router.post("/catalog/animations/assign")
def assign_animation(
    body: AssignBody,
    service: CatalogService = Depends(get_catalog_writer),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """A library sheet and one of its animations (or an animation file) as an anim type's, for the
    directions named: the slots made if missing, the anim type required if it was not. 409 when a
    slot points at another file or another animation of the sheet."""
    return {"animations": catalog_assign.assign(service, gallery, body.model_dump())}


@router.post("/catalog/scenes/save")
def save_scene(body: SceneBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.save_scene(_sent(body))


@router.post("/catalog/scenes/remove")
def remove_scene(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_scene(body.id)
    return {"removed": body.id}


@router.post("/catalog/areas/save")
def save_area(body: AreaBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.save_area(_sent(body))


@router.post("/catalog/areas/remove")
def remove_area(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_area(body.id)
    return {"removed": body.id}


@router.post("/catalog/layer-presets/save")
def save_layer_preset(
    body: LayerPresetBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    data = _sent(body)
    if body.layers is not None:
        data["layers"] = [layer.model_dump() for layer in body.layers]
    return service.save_layer_preset(data)


@router.post("/catalog/layer-presets/remove")
def remove_layer_preset(
    body: IdBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    service.remove_layer_preset(body.id)
    return {"removed": body.id}


@router.post("/catalog/layer-presets/apply")
def apply_layer_preset(
    body: ApplyPresetBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    return {"backgrounds": service.apply_layer_preset(body.area_id, body.preset_id)}


@router.post("/catalog/tag-rules/save")
def save_tag_rule(body: TagRuleBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.save_tag_rule(_sent(body))


@router.post("/catalog/tag-rules/remove")
def remove_tag_rule(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_tag_rule(body.id)
    return {"removed": body.id}


@router.post("/catalog/tag-rules/apply")
def apply_tag_rules(
    service: CatalogService = Depends(get_catalog), gallery: GalleryService = Depends(get_gallery)
) -> dict:
    """Run the rules over everything already in the library: the tags put on, never taken off."""
    return gallery.apply_rules(service.tag_rules())


@router.post("/catalog/backgrounds/save")
def save_background(
    body: BackgroundBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    return service.save_background(_sent(body))


@router.post("/catalog/backgrounds/remove")
def remove_background(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_background(body.id)
    return {"removed": body.id}


@router.post("/catalog/asset-types/save")
def save_asset_type(
    body: AssetTypeBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    return service.save_asset_type(_sent(body))


@router.post("/catalog/asset-types/remove")
def remove_asset_type(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_asset_type(body.id)
    return {"removed": body.id}


@router.post("/catalog/assets/save")
def save_asset(body: AssetBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.save_asset(_sent(body))


@router.post("/catalog/assets/remove")
def remove_asset(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_asset(body.id)
    return {"removed": body.id}


# ---- the game's slots, a character's items and its variations ---------------------------


@router.post("/catalog/item-slots/save", response_model=None)
def save_item_slot(
    body: ItemSlotBody, service: CatalogService = Depends(get_catalog_writer)
) -> ItemSlotRow:
    return service.save_item_slot(cast(ItemSlotSent, _sent(body)))


@router.post("/catalog/item-slots/remove")
def remove_item_slot(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.remove_item_slot(body.id)
    return {"removed": body.id}


@router.post("/catalog/characters/items/save")
def save_character_item(
    body: CharacterItemBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Fill one of a character's slots with an item, or empty it; an outfit's is never attached."""
    filled = service.save_character_item(cast(HeldSent, _sent(body)))
    return {"character_id": body.character_id, "slot_id": body.slot_id, "filled": filled}


@router.post("/catalog/characters/variation", response_model=None)
def make_variation(
    body: VariationBody, service: CatalogService = Depends(get_catalog_writer)
) -> NewVariation:
    """A new variation of a base: its name, its portrait, and planned rows for the animations it
    owns from the start; it follows the base's in the rest."""
    return service.make_variation(cast(VariationSent, _sent(body)))
