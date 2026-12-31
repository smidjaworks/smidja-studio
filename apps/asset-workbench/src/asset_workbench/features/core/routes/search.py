"""The ctrl+K palette's search: one question asked of everything the workbench keeps.

Each place keeps its own search (the library's and the prompt library's query languages, the
catalog's names, the frame sets of every project); this asks them all at once and answers with
a short list per kind, best match first. Each hit says what it is and how to open it; the page
decides where that leads. Read only, so nothing here is audited.

A hit that belongs to a feature that can be turned off (settings › features) names it, as the
page's own lists do: the catalog's characters and assets carry ``feature: "catalog"``. The
server does not leave them out; the page's palette reads the hits through ``lib/commands.ts``,
which drops those of a feature that is off, as it does the commands.

Asked without a game's prefix (the games page, ADR 0009) it answers the games and their frame
sets only: the catalog, the library and the prompts are a game's.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from ....catalog.repository import CatalogRepository, PromptRepository
from ....catalog.repository.library import KEPT
from ....services.asset_search import AssetSearch
from ....services.prompt_library import PromptLibrary
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import get_registry
from ...catalog.catalog_links import project_sets_of
from ...catalog.catalog_service import CatalogService

router = APIRouter()

# The feature the catalog's hits belong to (feature_registry.py's id for the catalog place).
CATALOG = "catalog"

# How many of each kind come back: the palette shows a few of each, not a page of one.
PER_KIND = 5


def rank(text: str, needle: str) -> int | None:
    """How well ``text`` fits ``needle`` (lower is better), or None when it does not.

    The whole name, then its start, then the start of a word in it, then anywhere in it.
    """
    text, needle = (text or "").lower(), needle.lower()
    if not needle or needle not in text:
        return None
    if text == needle:
        return 0
    if text.startswith(needle):
        return 1
    if any(word.startswith(needle) for word in text.replace("-", " ").replace("_", " ").split()):
        return 2
    return 3


def _best(rows: list[tuple[int, dict]], limit: int) -> list[dict]:
    return [row for _, row in sorted(rows, key=lambda pair: (pair[0], pair[1]["label"].lower()))][
        :limit
    ]


def _projects(registry: Registry, needle: str, limit: int) -> list[dict]:
    """Every game, open or not, so the palette can switch to one."""
    rows = []
    for p in registry.entries():
        score = rank(p.get("label") or "", needle)
        if score is not None:
            rows.append(
                (
                    score,
                    {
                        "kind": "project",
                        "id": p["id"],
                        "label": p.get("label") or p["path"],
                        "detail": "project",
                        "path": p["path"],
                    },
                )
            )
    return _best(rows, limit)


def _catalog(catalog: CatalogService, needle: str, limit: int) -> list[dict]:
    snapshot = catalog.snapshot()
    rows = []
    for c in snapshot.get("characters", []):
        score = rank(c.get("name") or "", needle)
        if score is not None:
            rows.append(
                (
                    score,
                    {
                        "kind": "character",
                        "id": c["id"],
                        "label": c.get("name") or c["id"],
                        "detail": " · ".join(filter(None, ["character", c.get("role")])),
                        "feature": CATALOG,
                    },
                )
            )
    for a in snapshot.get("assets", []):
        score = rank(a.get("name") or "", needle)
        if score is not None:
            rows.append(
                (
                    score,
                    {
                        "kind": "asset",
                        "id": a["id"],
                        "label": a.get("name") or a["id"],
                        "detail": "asset",
                        "feature": CATALOG,
                    },
                )
            )
    return _best(rows, limit)


def _framesets(registry: Registry, needle: str, limit: int) -> list[dict]:
    rows = []
    for p in registry.known():
        try:
            held = project_sets_of(p)
        except (OSError, KeyError, ValueError):
            continue  # a project whose folder is gone has no sets to offer
        for s in held:
            score = rank(s["name"], needle)
            if score is not None:
                rows.append(
                    (
                        score,
                        {
                            "kind": "frameset",
                            "id": s["name"],
                            "label": s["name"],
                            "detail": f"frame set · {p.get('label') or p['path']} · {s.get('count', 0)} frames",
                            "project": p["path"],
                        },
                    )
                )
    return _best(rows, limit)


def _library(assets: AssetSearch, studio: Studio, q: str, limit: int) -> list[dict[str, object]]:
    found = assets.search(q, studio=studio, sort="best", limit=limit, states=(KEPT,))
    return [
        {
            "kind": "library",
            "id": e["id"],
            "label": e.get("label") or e.get("prompt") or e["id"],
            "detail": f"{e.get('kind') or 'still'} · assets",
        }
        for e in found["entries"]
    ]


def _prompts(library: PromptLibrary, q: str, limit: int) -> list[dict]:
    found = library.search(q, limit=limit)
    return [
        {
            "kind": "prompt",
            "id": e["id"],
            "label": e.get("label") or e["prompt"],
            "detail": "prompt" + (f" · v{e['versions'] + 1}" if e.get("versions") else ""),
            "text": e["prompt"],
        }
        for e in found["entries"]
    ]


def _of_the_game(
    request: Request, studio: Studio, needle: str, limit: int
) -> list[dict[str, object]]:
    """The hits the request's game keeps: its catalog, library and saved prompts."""
    state = request.app.state
    with state.catalog_db.for_folder(studio.folder).reading() as session:
        catalog = CatalogService(None if session is None else CatalogRepository(session))
        library = PromptLibrary(None if session is None else PromptRepository(session), state.home)
        return [
            *_catalog(catalog, needle, limit),
            *_library(state.assets, studio, needle, limit),
            *_prompts(library, needle, limit),
        ]


@router.get("/search.json")
def search(
    request: Request,
    q: str = Query("", max_length=200),
    limit: int = Query(PER_KIND, ge=1, le=20),
    registry: Registry = Depends(get_registry),
) -> dict:
    """``hits``: projects, catalog characters and assets, frame sets of every project, library
    entries and saved prompts that fit ``q``, up to ``limit`` of each kind, in that order.

    Names are matched as typed; the library and the prompts are asked in their own query
    language, so ``tag:idle`` works there as it does in their places. A catalog hit names its
    feature (``feature: "catalog"``), so the page can leave it out while the catalog is off.
    """
    needle = q.strip()
    if not needle:
        return {"q": q, "hits": []}
    studio: Studio | None = getattr(request.state, "named_studio", None)
    game = [] if studio is None else _of_the_game(request, studio, needle, limit)
    catalog = [hit for hit in game if hit.get("feature") == CATALOG]
    hits = [
        *_projects(registry, needle, limit),
        *catalog,
        *_framesets(registry, needle, limit),
        *(hit for hit in game if hit.get("feature") != CATALOG),
    ]
    return {"q": q, "hits": hits}
