"""The levels place: every catalog area drawn as a level, opened, changed and made.

A level is an area of the catalog plus its own row (``catalog/db/level.py``); its parallax layers are
the area's backgrounds, saved through ``/catalog/backgrounds/save`` like anywhere else. Reads answer
for the whole catalog; no project needs to be open. A level goes into a game through
``/levels/export`` (``features/catalog/exports/level.py``, written by the engine's export adapter: Godot, Tiled or
JSON, ``/levels/engines.json``), or on every save once its live link is on (with the engine it remembers).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Request

from sprite_workbench.web.errors import Conflict, Invalid, Missing, Refusal, error_of
from workbench_files import Reason, Refused

from ....catalog.models import (
    LevelBody,
    LevelMendBody,
    LevelPictureBody,
    LevelSplitBody,
    LevelWriteBody,
    NewLevelBody,
)
from ....catalog.repository import CatalogRepository
from ....catalog.rows import AreaRow
from ....jobs.comfy_turn import SPLIT, STOPPED, in_turn, node_phase, taken_off
from ....services.catalog_database import CatalogDatabase
from ....services.comfy_service import ComfyService
from ....services.gallery_service import GalleryService
from ....services.picture_in import one_picture
from ....services.pipeline_takes import load_pipeline
from ....services.progress import ProgressBoard
from ....services.registry import Registry
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import (
    bind_lines,
    get_catalog,
    get_catalog_db,
    get_catalog_writer,
    get_comfy,
    get_gallery,
    get_home,
    get_progress_board,
    get_registry,
    get_settings,
    progress_id,
    request_studio,
)
from ....web.leaving import Leaving, Left, working_until_left
from .. import level_budget, level_layers, levels
from ..catalog_links import link_check
from ..catalog_service import CatalogService
from ..exports import godot_sync
from ..exports import level as level_export
from ..exports.engines import engine_list

router = APIRouter(prefix="/levels")


@router.get("/overview.json")
def overview(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Each area as a card: its level's size, its layers (with their pictures) and who is in it."""
    snapshot = service.snapshot(link_check(registry, gallery))
    return {
        "levels": levels.overview(snapshot),
        "presets": [
            {"id": p["id"], "name": p["name"], "layers": len(p["layers"])}
            for p in snapshot["layer_presets"]
        ],
    }


@router.get("/level.json")
def level(
    area: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """One level as the editor reads it; an area whose level was never saved answers the defaults."""
    check = link_check(registry, gallery)
    snapshot = service.snapshot(check)
    return levels.view(snapshot, service.level(area), area, check.entry, check.manifest)


def _files(
    service: CatalogService,
    registry: Registry,
    gallery: GalleryService,
    area_id: str,
    engine: str = level_export.LEVEL_ENGINE,
    under: str = "",
    game: str | None = None,
):
    snapshot = service.snapshot()
    return level_export.files_for(
        snapshot,
        service.level(area_id),
        area_id,
        level_export.picture_files(registry, gallery),
        gallery.entry,
        engine,
        under,
        game,
    )


@router.get("/budget.json")
def budget(
    area: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """What the level loads in memory, biggest first, against its budget."""
    return level_budget.budget(
        service.snapshot(),
        service.level(area),
        area,
        level_export.picture_files(registry, gallery),
        gallery.entry,
    )


@router.post("/save")
def save(
    body: LevelBody,
    request: Request,
    service: CatalogService = Depends(get_catalog_writer),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Make or change an area's level: the numbers sent, and each list sent (replaced whole). With
    its live link on, the level is then written into the game, leaving any file changed in Godot;
    ``exported`` says what was written, or why nothing could be."""
    if body.export is not None and body.export.engine is not None:
        level_export.check_engine(body.export.engine)
    saved = service.save_level(body.model_dump(exclude_unset=True))
    if not saved["export"]["live"]:
        return saved
    engine = saved["export"]["engine"]
    folder = saved["export"]["folder"]
    studio = request_studio(request)
    under = godot_sync.level_under(studio, folder or "", engine)
    try:
        done = level_export.write(
            folder,
            _files(
                service, registry, gallery, body.area_id, engine, under, godot_sync.game_id(studio)
            ),
            conflicts="keep",
            engine=engine,
        )
    except (OSError, ValueError) as error:
        return {**saved, "exported": {"error": error_of(error, "export.failed")}}
    return {**saved, "exported": done}


@router.get("/engines.json")
def engines(writes: Literal["level", "sheet"] = "level") -> list[dict]:
    """The engines that write ``writes`` (a level, or a game export's sheets), as the export
    dialogs offer them. The game export adds ``plain`` (no engine's file) itself."""
    return [
        {key: entry[key] for key in ("name", "label")}
        for entry in engine_list()
        if writes in entry["writes"]
    ]


@router.post("/export/plan")
def export_plan(
    body: LevelWriteBody,
    request: Request,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """What writing the level into the game would do to each file, and what is held back. Writes
    nothing. Into the open Godot game's own project, the level goes under its art folder."""
    studio = request_studio(request)
    under = godot_sync.level_under(studio, body.folder, body.engine)
    files = _files(
        service, registry, gallery, body.area_id, body.engine, under, godot_sync.game_id(studio)
    )
    return level_export.plan(body.folder, files, body.engine)


@router.post("/export")
def export(
    body: LevelWriteBody,
    request: Request,
    service: CatalogService = Depends(get_catalog_writer),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Write the level into the game, and remember the folder and the engine. A file changed in Godot since it was
    written stops the write (``ask``), is left (``keep``) or is written over (``replace``). Into the
    open Godot game's own project, the level goes under its art folder (as sync writes it)."""
    studio = request_studio(request)
    under = godot_sync.level_under(studio, body.folder, body.engine)
    done = level_export.write(
        body.folder,
        _files(
            service, registry, gallery, body.area_id, body.engine, under, godot_sync.game_id(studio)
        ),
        conflicts=body.conflicts,
        engine=body.engine,
    )
    if not done["stopped"]:
        live = service.level(body.area_id)["export"]["live"]
        service.save_level(
            {
                "area_id": body.area_id,
                "export": {"folder": done["folder"], "engine": body.engine, "live": live},
            }
        )
    return done


def _background(snapshot: dict, background_id: str) -> dict:
    found = next((b for b in snapshot["backgrounds"] if b["id"] == background_id), None)
    if found is None:
        raise Missing("level.background_missing", "no background {id}", id=background_id)
    return found


def _area(db: CatalogDatabase, area_id: str) -> AreaRow:
    """The area ``area_id``, read in a session of its own as ``_snapshot`` reads;
    ``catalog.area_missing`` when there is none."""
    with db.reading() as session:
        return CatalogService(None if session is None else CatalogRepository(session)).area(area_id)


def _snapshot(db: CatalogDatabase) -> dict:
    """The catalog as it is, read in a session of its own: a split or a mend adds to the library,
    which writes, so no session may be held across it."""
    with db.reading() as session:
        return CatalogService(None if session is None else CatalogRepository(session)).snapshot()


@router.get("/seam.json")
def seam(
    background: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Whether a background's right edge runs into its left, so it can repeat across."""
    found = _background(service.snapshot(), background)
    path = level_export.picture_files(registry, gallery)(found.get("source"))
    if path is None:
        raise Invalid("level.background_no_picture", "{name} has no picture", name=found["name"])
    return {"background_id": found["id"], **level_layers.seam(path)}


@router.post("/mend")
def mend(
    body: LevelMendBody,
    home: Path = Depends(get_home),
    db: CatalogDatabase = Depends(get_catalog_db),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    studio: Studio | None = Depends(request_studio),
) -> dict:
    """Blend a background's edges into its middle, keep that as a new library picture and link the
    background to it; the picture it had stays in the library."""
    found = _background(_snapshot(db), body.background_id)
    source = found.get("source") or {}
    path = level_export.picture_files(registry, gallery)(source)
    if path is None:
        raise Invalid("level.nothing_to_mend", "{name} has no picture to mend", name=found["name"])
    entry = level_layers.keep(
        gallery,
        level_layers.folder_for(settings.library_root(), home, found["area_id"]),
        level_layers.mended(path, body.strip),
        label=f"{found['name']} mended",
        params={"mend": {"strip": body.strip}},
        parent_id=source.get("ref") if source.get("kind") == "library" else None,
        op="mend",
        game=None if studio is None else studio.folder,
    )
    with db.writing() as session:
        CatalogService(CatalogRepository(session)).save_background(
            {"id": found["id"], "source": {"kind": "library", "ref": entry["id"]}}
        )
    return {
        "background": _background(_snapshot(db), found["id"]),
        "entry_id": entry["id"],
        "seam": level_layers.seam(Path(entry["file"])),
    }


def _workflows(comfy: ComfyService, registry: Registry) -> list[dict]:
    """Picture workflows that take a picture, those named for layers first."""
    studio = registry.current()
    found = [
        w
        for w in comfy.workflows(studio.folder if studio else None)
        if w["type"] == "image" and w["needs"]
    ]
    return sorted(found, key=lambda w: "layer" not in w["name"].lower())


@router.get("/split.json")
def split_state(
    comfy: ComfyService = Depends(get_comfy), registry: Registry = Depends(get_registry)
) -> dict:
    """The workflows a split can run."""
    return {
        "workflows": [
            {"ref": w["ref"], "name": w["name"], "scope": w["scope"]}
            for w in _workflows(comfy, registry)
        ]
    }


def _not_read(refused: Refused) -> Refusal:
    """Why a dropped file is not read for a level, in the API's codes."""
    if refused.reason is Reason.TOO_LARGE:
        return Invalid("level.split_too_large", "that file is too large to split")
    return Invalid("source.unreadable", "the dropped file could not be read")


def _split_picture(
    body: LevelSplitBody | LevelPictureBody, studio: Studio | None, gallery: GalleryService
) -> tuple[bytes, str, str | None, str]:
    """The picture's bytes, a file name for ComfyUI, the library entry it is (None for a render or
    a file), and its name as shown."""
    if sum(x is not None for x in (body.render_id, body.library_id, body.upload)) != 1:
        raise Invalid("level.split_choose_one", "choose one picture")

    def render_of(render_id: str) -> Mapping[str, object]:
        if studio is None:
            raise Conflict("project.none_open", "no project open")
        return studio.generate.image(render_id)

    picture = one_picture(
        gallery,
        render_of,
        render_id=body.render_id,
        library_id=body.library_id,
        upload=body.upload,
        prefix="asset-workbench-split",
        not_read=_not_read,
        not_a_picture=Invalid("level.split_not_on_disk", "that is no picture on disk"),
    )
    return picture.data, picture.filename, picture.entry_id, picture.shown


@router.post("/split")
async def split(
    body: LevelSplitBody,
    request: Request,
    home: Path = Depends(get_home),
    db: CatalogDatabase = Depends(get_catalog_db),
    comfy: ComfyService = Depends(get_comfy),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
    studio: Studio | None = Depends(request_studio),
) -> dict:
    """Run a workflow on one picture and keep every picture it answers as a library entry, in the
    order ComfyUI lists them; the page then places them on the area's layers. With a game open the
    run takes its turn on the render line (a ``split`` job under the page's progress id). A page
    that leaves takes it off the line, or stops the run (ComfyUI is interrupted), and nothing is
    kept."""
    if studio is not None:
        bind_lines(request.app.state, studio)

    def run(leaving: Leaving) -> dict:
        return _split(body, leaving, home, db, comfy, gallery, settings, board, watch, studio)

    return await working_until_left(request, run)


def _split(
    body: LevelSplitBody,
    leaving: Leaving,
    home: Path,
    db: CatalogDatabase,
    comfy: ComfyService,
    gallery: GalleryService,
    settings: SettingsService,
    board: ProgressBoard,
    watch: str | None,
    studio: Studio | None,
) -> dict:
    """What ``POST /levels/split`` does, on a thread."""
    area = _area(db, body.area_id)
    game = studio.folder if studio else None
    # The run takes minutes: its pictures go to this game's library even if another opens meanwhile.
    gallery = gallery.pinned(game)
    graph = load_pipeline(comfy.resolve_workflow(body.workflow, game))
    data, filename, parent_id, shown = _split_picture(body, studio, gallery)
    comfy.require_reachable(comfy.host_for(body.workflow, game))

    def run_split(client, job) -> dict:
        answered = level_layers.split(
            client,
            graph,
            data,
            filename,
            on_node=node_phase(graph, job),
        )
        if leaving.left():  # nobody waits for the layers: none is kept
            return dict(STOPPED)
        return _kept_layers(answered, area, body, home, settings, gallery, parent_id, game)

    split = in_turn(
        studio,
        comfy,
        board,
        run_split,
        kind=SPLIT,
        label=f"split · {shown}"[:80],
        body={"picture": shown, "area": area["id"], "workflow": body.workflow},
        entry_id=watch,
        gave_up=leaving.left,
    )
    if leaving.left():
        raise Left()
    if split is None:
        raise taken_off()
    return split


def _kept_layers(
    answered: list,
    area: AreaRow,
    body: LevelSplitBody,
    home: Path,
    settings: SettingsService,
    gallery: GalleryService,
    parent_id: str | None,
    game: Path | None,
) -> dict:
    """Every picture a split answered, kept as a library entry of the area's folder."""
    folder = level_layers.folder_for(settings.library_root(), home, area["id"])
    layers = []
    for at, raw in enumerate(answered):
        img = level_layers.opened(
            raw,
            Invalid("level.split_not_picture", "ComfyUI answered something that is not a picture"),
        )
        entry = level_layers.keep(
            gallery,
            folder,
            img,
            label=f"{area['name']} layer {at + 1}",
            params={"workflow": body.workflow},
            parent_id=parent_id,
            op="split",
            game=game,
        )
        layers.append(
            {
                "entry_id": entry["id"],
                "w": img.width,
                "h": img.height,
                "cover": level_layers.cover(img),
            }
        )
    return {"workflow": body.workflow, "layers": layers}


@router.post("/picture")
def picture(
    body: LevelPictureBody,
    home: Path = Depends(get_home),
    db: CatalogDatabase = Depends(get_catalog_db),
    gallery: GalleryService = Depends(get_gallery),
    settings: SettingsService = Depends(get_settings),
    studio: Studio | None = Depends(request_studio),
) -> dict:
    """A picture to place in the level (a prop, a background layer) as a library entry: a library
    entry stays the one it is; a render or a dropped file is kept as a new one, beside the level's
    split and mended pictures. Places nothing: the page saves the prop or the background."""
    area = _area(db, body.area_id)
    data, _, entry_id, _ = _split_picture(body, studio, gallery)
    img = level_layers.opened(
        data,
        Invalid("source.not_a_picture", "a source image has to be a picture, and that is not one"),
    )
    if entry_id is None:
        name = Path(body.upload.name).stem if body.upload is not None else f"{area['name']} picture"
        entry = level_layers.keep(
            gallery,
            level_layers.folder_for(settings.library_root(), home, area["id"]),
            img,
            label=name,
            params={"from": "render" if body.render_id else "disk"},
            game=studio.folder if studio else None,
        )
        entry_id = entry["id"]
        label = name
    else:
        label = Path((gallery.entry(entry_id) or {}).get("file") or "picture").stem
    # A name to start the prop or the layer with: the file's, without the id keep() added.
    return {"entry_id": entry_id, "w": img.width, "h": img.height, "name": label[:64]}


@router.post("/new")
def new(body: NewLevelBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """A new area with its level, and a background to draw per layer of the preset chosen."""
    area = service.save_area({"name": body.name, "kind": body.kind})
    if body.preset_id:
        service.apply_layer_preset(area["id"], body.preset_id)
    numbers = {
        k: v for k, v in (("w", body.w), ("h", body.h), ("tile", body.tile)) if v is not None
    }
    service.save_level({"area_id": area["id"], **numbers})
    return {"area_id": area["id"]}
