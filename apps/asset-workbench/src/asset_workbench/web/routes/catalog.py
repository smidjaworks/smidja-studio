"""The catalog: what the game needs and which of it exists.

Reads answer the whole catalog, the coverage matrix or the gap list; writes are one
``save`` and one ``remove`` per kind of thing. A save with an ``id`` updates and keeps
every field it does not mention; without one it creates. There is one catalog for the
whole workbench (``catalog.sqlite3`` in its home), shared by every project and made on
the first write; it needs no project open.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from ...services.catalog_service import CatalogService
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ...services.saves import SaveFlow
from ...services.thumbs_cache import ThumbCache
from ...studio import IMAGE_SUFFIXES, Studio, project_sets
from ..deps import get_catalog, get_catalog_writer, get_gallery, get_registry, get_save_flow, get_studio, get_thumb_cache
from ..imaging import thumb_response
from ..wire import IdBody, IdsBody

router = APIRouter()


class Link(BaseModel):
    kind: str
    ref: str
    # The folder of the project a frame set lives in; a library link has none.
    project: str | None = None


class AnimTypeBody(BaseModel):
    id: str | None = None
    name: str | None = None
    category: str | None = None
    loops: bool | None = None
    frames: int | None = None
    fps: int | None = None


class TemplateBody(BaseModel):
    id: str | None = None
    name: str | None = None
    notes: str | None = None
    anim_type_ids: list[str] | None = None


class CharacterBody(BaseModel):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    role: str | None = None
    directions: int | None = None
    template_id: str | None = None
    variant_of: str | None = None
    portrait: Link | None = None
    # The pictures the character is drawn from, in order; null leaves them as they are.
    references: list[Link] | None = None
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class CharacterFromImagesBody(BaseModel):
    name: str
    role: str | None = None
    description: str | None = None
    # The pictures it is drawn from: renders of this project (saved to the library on the way)
    # then library entries, in that order.
    render_ids: list[str] = []
    library_ids: list[str] = []
    # Which of them is the portrait, by position in that order.
    portrait: int = 0
    tags: list[str] | None = None


class ApplyTemplateBody(BaseModel):
    character_id: str
    template_id: str | None = None
    clear_overrides: bool = False


class RequirementBody(BaseModel):
    character_id: str
    anim_type_id: str
    # add or remove against the template, or default to go back to what it says.
    mode: str


class AnimationBody(BaseModel):
    id: str | None = None
    character_id: str | None = None
    asset_id: str | None = None
    anim_type_id: str | None = None
    direction: str | None = None
    # Several directions at once: the same change for each (a whole cell).
    directions: list[str] | None = None
    status: str | None = None
    priority: str | None = None
    source: Link | None = None
    frames: int | None = None
    fps: int | None = None
    frame_w: int | None = None
    frame_h: int | None = None
    notes: str | None = None


class AreaBody(BaseModel):
    id: str | None = None
    name: str | None = None
    kind: str | None = None
    notes: str | None = None


class LayerBody(BaseModel):
    name: str
    type: str = "parallax"


class LayerPresetBody(BaseModel):
    id: str | None = None
    name: str | None = None
    layers: list[LayerBody] | None = None


class ApplyPresetBody(BaseModel):
    area_id: str
    preset_id: str


class BackgroundBody(BaseModel):
    id: str | None = None
    area_id: str | None = None
    name: str | None = None
    type: str | None = None
    depth: int | None = None
    w: int | None = None
    h: int | None = None
    tileable: bool | None = None
    variant: str | None = None
    status: str | None = None
    priority: str | None = None
    source: Link | None = None
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class AssetTypeBody(BaseModel):
    id: str | None = None
    name: str | None = None
    parent_id: str | None = None
    default_status: str | None = None


class AssetBody(BaseModel):
    id: str | None = None
    name: str | None = None
    type_id: str | None = None
    status: str | None = None
    priority: str | None = None
    w: int | None = None
    h: int | None = None
    source: Link | None = None
    artist: str | None = None
    license: str | None = None
    notes: str | None = None
    tags: list[str] | None = None


class DumpBody(BaseModel):
    format: str
    version: int
    tables: dict


def _sent(body: BaseModel) -> dict:
    """Only what the page sent, so an update keeps every field it did not mention."""
    return body.model_dump(exclude_unset=True)


def _same(a: str, b: str) -> bool:
    return Path(a).resolve() == Path(b).resolve()


def _project(registry: Registry, path: str) -> dict:
    """A project the workbench knows, by its folder. Anything else is refused, so a frame-set
    route never reads a folder that is not a project's."""
    found = next((p for p in registry.known() if _same(p["path"], path)), None)
    if found is None:
        raise KeyError(f"not a known project: {path}")
    return found


def _sets(project: dict) -> list[dict]:
    return project_sets(project["path"], project["frames"])


def _link_check(registry: Registry, gallery: GalleryService):
    """Whether a link's target still exists: a library entry on disk, or a frame set in the
    project the link names (one that has left the projects list counts as gone)."""
    entries = {e["id"]: e["exists"] for e in gallery.annotated_entries()}
    known = registry.known()
    sets: dict[str, set[str]] = {}

    def names(path: str) -> set[str]:
        if path not in sets:
            project = next((p for p in known if _same(p["path"], path)), None)
            sets[path] = {s["name"] for s in _sets(project)} if project else set()
        return sets[path]

    def check(link: dict) -> bool:
        if link["kind"] == "library":
            return entries.get(link["ref"], False)
        return bool(link.get("project")) and link["ref"] in names(link["project"])

    return check


# ---- reads -----------------------------------------------------------------------------


@router.get("/catalog.json")
def catalog(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    return {**service.snapshot(_link_check(registry, gallery)), "exists": service.exists(), "summary": service.summary()}


@router.get("/catalog/framesets.json")
def framesets(registry: Registry = Depends(get_registry)) -> dict:
    """Every project's frame sets, for the link picker: a link can point at any of them."""
    return {
        "projects": [
            {"id": p["id"], "label": p["label"], "path": p["path"], "sets": _sets(p)} for p in registry.known()
        ]
    }


@router.get("/catalog/frameset/thumb")
def frameset_thumb(
    project: str,
    name: str,
    w: int = Query(default=320),
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A frame set's first frame, for a portrait that points at the set rather than at one picture."""
    held = next((s for s in _sets(_project(registry, project)) if s["name"] == name), None)
    if held is None:
        raise KeyError(name)
    try:
        files = [f for f in Path(held["path"]).iterdir() if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES]
    except OSError:  # the set is listed but its folder has gone: the same 404 as a set that is not there
        raise KeyError(name) from None
    if not files:
        raise KeyError(name)
    # Natural order, so frame_2 comes before frame_10 as everywhere else.
    first = min(files, key=lambda f: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", f.name.lower())])
    return thumb_response(str(first), f"frameset:{held['path']}", w, cache)


@router.get("/catalog/coverage.json")
def coverage(service: CatalogService = Depends(get_catalog)) -> dict:
    return service.coverage()


@router.get("/catalog/gaps.json")
def gaps(
    scope: str = "project",
    priority: str | None = None,
    status: list[str] = Query(default=[]),
    service: CatalogService = Depends(get_catalog),
) -> dict:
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
    return Response(
        text, media_type=media, headers={"Content-Disposition": f'attachment; filename="hand-off.{extension}"'},
    )


@router.get("/catalog/dump")
def dump(service: CatalogService = Depends(get_catalog)) -> dict:
    return service.dump()


# ---- writes ----------------------------------------------------------------------------


@router.post("/catalog/restore")
def restore(body: DumpBody, request: Request, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.restore(body.model_dump(), overwrite=request.headers.get("x-overwrite") == "1")
    return {"restored": True}


@router.post("/catalog/anim-types/save")
def save_anim_type(body: AnimTypeBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_anim_type(_sent(body)))


@router.post("/catalog/anim-types/remove")
def remove_anim_type(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_anim_type(body.id))
    return {"removed": body.id}


@router.post("/catalog/anim-types/reorder")
def reorder_anim_types(body: IdsBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.reorder_anim_types(body.ids))
    return {"ids": body.ids}


@router.post("/catalog/templates/save")
def save_template(body: TemplateBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_template(_sent(body)))


@router.post("/catalog/templates/remove")
def remove_template(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_template(body.id))
    return {"removed": body.id}


@router.post("/catalog/characters/save")
def save_character(body: CharacterBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_character(_sent(body)))


@router.post("/catalog/characters/from-images")
def character_from_images(
    body: CharacterFromImagesBody,
    service: CatalogService = Depends(get_catalog_writer),
    gallery: GalleryService = Depends(get_gallery),
    studio: Studio = Depends(get_studio),
    flow: SaveFlow = Depends(get_save_flow),
) -> dict:
    """Make a character out of generated images: the library keeps them, the catalog links them."""
    if not body.render_ids and not body.library_ids:
        raise ValueError("pick at least one image")
    if not 0 <= body.portrait < len(body.render_ids) + len(body.library_ids):
        raise ValueError("the portrait is one of the images")
    for library_id in body.library_ids:
        if gallery.entry(library_id) is None:
            raise KeyError(f"no such image in the library: {library_id}")
    ids = [entry["id"] for entry in flow.library_entries(studio, body.render_ids)] + body.library_ids
    data = {
        "name": body.name,
        "portrait": {"kind": "library", "ref": ids[body.portrait]},
        "references": [{"kind": "library", "ref": library_id} for library_id in ids],
    }
    for key in ("role", "description", "tags"):
        if getattr(body, key) is not None:
            data[key] = getattr(body, key)
    return service.write(lambda repo: repo.save_character(data))


@router.post("/catalog/characters/remove")
def remove_character(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_character(body.id))
    return {"removed": body.id}


@router.post("/catalog/apply-template")
def apply_template(body: ApplyTemplateBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.apply_template(body.character_id, body.template_id, body.clear_overrides))
    return {"character_id": body.character_id, "template_id": body.template_id}


@router.post("/catalog/requirements/set")
def set_requirement(body: RequirementBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.set_requirement(body.character_id, body.anim_type_id, body.mode))
    return {"character_id": body.character_id, "anim_type_id": body.anim_type_id, "mode": body.mode}


@router.post("/catalog/animations/save")
def save_animation(body: AnimationBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    data = _sent(body)
    directions = data.pop("directions", None)
    if directions:
        return {"animations": service.write(lambda repo: repo.save_animations(data, directions))}
    return {"animations": [service.write(lambda repo: repo.save_animation(data))]}


@router.post("/catalog/animations/remove")
def remove_animation(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_animation(body.id))
    return {"removed": body.id}


@router.post("/catalog/areas/save")
def save_area(body: AreaBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_area(_sent(body)))


@router.post("/catalog/areas/remove")
def remove_area(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_area(body.id))
    return {"removed": body.id}


@router.post("/catalog/layer-presets/save")
def save_layer_preset(body: LayerPresetBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    data = _sent(body)
    if body.layers is not None:
        data["layers"] = [layer.model_dump() for layer in body.layers]
    return service.write(lambda repo: repo.save_layer_preset(data))


@router.post("/catalog/layer-presets/remove")
def remove_layer_preset(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_layer_preset(body.id))
    return {"removed": body.id}


@router.post("/catalog/layer-presets/apply")
def apply_layer_preset(body: ApplyPresetBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return {"backgrounds": service.write(lambda repo: repo.apply_layer_preset(body.area_id, body.preset_id))}


@router.post("/catalog/backgrounds/save")
def save_background(body: BackgroundBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_background(_sent(body)))


@router.post("/catalog/backgrounds/remove")
def remove_background(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_background(body.id))
    return {"removed": body.id}


@router.post("/catalog/asset-types/save")
def save_asset_type(body: AssetTypeBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_asset_type(_sent(body)))


@router.post("/catalog/asset-types/remove")
def remove_asset_type(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_asset_type(body.id))
    return {"removed": body.id}


@router.post("/catalog/assets/save")
def save_asset(body: AssetBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    return service.write(lambda repo: repo.save_asset(_sent(body)))


@router.post("/catalog/assets/remove")
def remove_asset(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    service.write(lambda repo: repo.remove_asset(body.id))
    return {"removed": body.id}
