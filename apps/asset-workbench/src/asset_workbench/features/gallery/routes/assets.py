"""The assets: the open game's renders and kept files in one place, by review state
(``features/gallery/assets.py``). A row's picture, thumbnail and peaks are the library's routes, which
answer any row by its id."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from ....services import tag_service
from ....services.progress import ProgressBoard
from ....services.saves import SaveFlow
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import get_progress_board, get_save_flow, get_settings, get_studio, progress_id
from ....web.wire import IdsBody, MarkBody
from ..assets import AssetsService, Uses
from ..importing import MAX_FILES, AssetsImport, ImportAnswer

router = APIRouter()


def get_assets(request: Request) -> AssetsService:
    return request.app.state.assets


def open_studio(request: Request) -> Studio | None:
    """The open game, when there is one: the assets read without one too (the home's library)."""
    return request.app.state.registry.active()


class StateBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    # kept saves to the library at once; dropped puts aside (the file stays); to_review undoes either.
    state: Literal["to_review", "kept", "dropped"]


class ImportFile(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    data: str  # base64, as a FileReader hands it over


class ImportCheckBody(BaseModel):
    files: list[ImportFile] = Field(min_length=1, max_length=MAX_FILES)


class ImportBody(ImportCheckBody):
    # Put on every file kept now; one the library already holds keeps its own.
    tags: list[str] = Field(default_factory=list, max_length=20)


def get_import(
    flow: SaveFlow = Depends(get_save_flow), settings: SettingsService = Depends(get_settings)
) -> AssetsImport:
    return AssetsImport(flow, settings)


def _uploads(body: ImportCheckBody) -> list[tuple[str, str]]:
    return [(upload.name, upload.data) for upload in body.files]


@router.get("/assets.json")
def assets(
    q: str = Query("", max_length=500),
    sort: Literal["kept", "newest", "oldest", "starred"] = "newest",
    limit: int | None = Query(None, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """The rows fitting ``q`` (``state:review kind:still pipeline:flux seed:40..60 walk``; every
    state unless it names some), in ``sort`` order, ``limit`` at a time from ``offset``."""
    return service.search(q, studio=studio, sort=sort, limit=limit, offset=offset)


@router.get("/assets/facets")
def assets_facets(
    q: str = Query("", max_length=500),
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """How many there are in each state, kind, project, tab, run, pipeline and tag (the search's
    suggestions), and how many of those fitting ``q`` are starred and carry each tag."""
    return service.facets(q, studio=studio)


@router.post("/assets/state")
def set_state(
    body: StateBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio = Depends(get_studio),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """Keep (saved to the library at once), drop or send back to review; watchable
    (``X-Progress-Id``), one picture a step while keeping."""
    with board.job(watch, "keeping in the library") as job:
        return service.set_state(studio, body.ids, body.state, report=job.counts)


@router.post("/assets/mark")
def mark(
    body: MarkBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    return {"items": service.mark(studio, body.ids, **body.change())}


@router.post("/assets/uses", response_model=None)
def uses(
    body: IdsBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> Uses:
    """How many of these assets the catalog, a board, a level or a frame set still uses: what
    the remove dialog says before anything goes. Nothing changes."""
    return service.uses(studio, body.ids)


@router.post("/assets/remove")
def remove(
    body: IdsBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(open_studio),
) -> dict:
    """Remove for good: a render is deleted, a kept file is forgotten (its file stays)."""
    return service.remove(studio, body.ids)


@router.post("/assets/import", response_model=None)
def import_files(
    body: ImportBody,
    importer: AssetsImport = Depends(get_import),
    studio: Studio = Depends(get_studio),
) -> ImportAnswer:
    """Pictures and sounds from the person's disk into the assets, kept at once: what became
    of each file, in order (``new``, ``held`` when it was there already, or ``refused`` with
    why), so one bad file does not stop the others."""
    return importer.run(studio, _uploads(body), tag_service.typed(body.tags))


@router.post("/assets/import/check", response_model=None)
def check_import(
    body: ImportCheckBody,
    importer: AssetsImport = Depends(get_import),
    studio: Studio = Depends(get_studio),
) -> ImportAnswer:
    """What importing these files would do to each, with nothing kept: the list a person is
    shown first (settings › assets, *list the files first*)."""
    return importer.check(studio, _uploads(body))
