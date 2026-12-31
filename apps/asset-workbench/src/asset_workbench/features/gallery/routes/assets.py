"""The assets: the open game's renders and kept files in one place, by review state
(``features/gallery/assets.py``). A row's picture, thumbnail and peaks are the library's routes, which
answer any row by its id."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, TypedDict

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid

from ....catalog.library_query import MAX_TEXT, KeySaid, Problem, described
from ....catalog.repository.library_search import GROUPS, Counts, Sort
from ....services import tag_service
from ....services.progress import ProgressBoard
from ....services.saves import SaveFlow
from ....services.settings_service import SettingsService
from ....studio import Studio
from ....web.deps import (
    get_assets,
    get_progress_board,
    get_save_flow,
    get_settings,
    get_studio,
    progress_id,
    request_studio,
)
from ....web.wire import IdsBody, MarkBody, Upload
from ..asset_card import AssetCard, card_of
from ..assets import AssetsService, Uses
from ..importing import MAX_FILES, AssetsImport, ImportAnswer

router = APIRouter()

# The most rows one page answers, and the most values of one group.
MAX_ROWS = 500


class StateBody(BaseModel):
    ids: list[str] = Field(min_length=1)
    # kept saves to the library at once; dropped puts aside (the file stays); to_review undoes either.
    state: Literal["to_review", "kept", "dropped"]


class ImportCheckBody(BaseModel):
    files: list[Upload] = Field(min_length=1, max_length=MAX_FILES)


class ImportBody(ImportCheckBody):
    # Put on every file kept now; one the library already holds keeps its own.
    tags: list[str] = Field(default_factory=list, max_length=20)


def get_import(
    flow: SaveFlow = Depends(get_save_flow), settings: SettingsService = Depends(get_settings)
) -> AssetsImport:
    return AssetsImport(flow, settings)


def _uploads(body: ImportCheckBody) -> list[tuple[str, str]]:
    return [(upload.name, upload.data) for upload in body.files]


class AssetsAnswer(TypedDict):
    """A page of assets, as cards or as whole rows, and what of the search could not be read."""

    entries: Sequence[AssetCard | dict[str, object]]
    total: int
    next: str | None
    problems: list[Problem]


@router.get("/assets.json", response_model=None)
def assets(
    q: str = Query("", max_length=MAX_TEXT),
    sort: Sort = "newest",
    limit: int = Query(60, ge=1, le=MAX_ROWS),
    after: str | None = Query(None, max_length=200),
    rows: Literal["card", "full"] = "card",
    strict: bool = False,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(request_studio),
) -> AssetsAnswer:
    """The one search over the assets (``catalog/library_query.py``: ``state:review
    kind:still,sheet -tag:old walk``; every state unless it names some), ``limit`` at a time from
    where another page's ``next`` says. ``strict`` refuses a search it cannot read whole."""
    found = service.search(q, studio=studio, sort=sort, limit=limit, after=after, strict=strict)
    if rows == "full":
        return {**found, "entries": found["entries"]}
    return {**found, "entries": [card_of(row) for row in found["entries"]]}


@router.get("/assets/facets", response_model=None)
def assets_facets(
    q: str = Query("", max_length=MAX_TEXT),
    of: str = Query(",".join(GROUPS), max_length=200),
    top: int = Query(50, ge=1, le=MAX_ROWS),
    find: str = Query("", max_length=100),
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(request_studio),
) -> Counts:
    """How many fit ``q``, and in each group ``of`` names how many carry each value: the ``top``
    first of those that hold ``find``."""
    groups = [name for name in of.split(",") if name]
    unknown = [name for name in groups if name not in GROUPS]
    if unknown:
        raise Invalid(
            "search.no_group",
            "there is no group {group}; there are {groups}",
            group=unknown[0],
            groups=", ".join(GROUPS),
        )
    return service.counts(q, groups, studio=studio, top=top, find=find)


@router.get("/assets/search-keys", response_model=None)
def search_keys() -> dict[str, list[KeySaid]]:
    """The terms a search is written in: what each asks, and what it takes."""
    return {"keys": described()}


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
    studio: Studio | None = Depends(request_studio),
) -> dict:
    return {"items": service.mark(studio, body.ids, **body.change())}


@router.post("/assets/uses", response_model=None)
def uses(
    body: IdsBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(request_studio),
) -> Uses:
    """How many of these assets the catalog, a board or a frame set still uses: what the
    remove dialog says before anything goes. Nothing changes."""
    return service.uses(studio, body.ids)


@router.post("/assets/remove")
def remove(
    body: IdsBody,
    service: AssetsService = Depends(get_assets),
    studio: Studio | None = Depends(request_studio),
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
