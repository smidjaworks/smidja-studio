"""The library's entries: kept images the user has saved out of a session.

Each entry points at an image file by absolute path. Whether the file is still
there is checked per read, never stored -- the disk, not the list, is the truth.
The entries live in the catalog's file (``services/gallery_service.py``).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from comfy_batch import media_of
from workbench_core.jsonstore import read_json

from . import clock
from . import media as media_kinds
from .catalog.repository import LibraryRepository
from .catalog.repository.library import RenderRow
from .marks import MAX_TAGS, marks_of
from .services.file_facts import file_facts
from .sources import norm_file


def manifest_of(entry: dict) -> dict:
    """The manifest saved beside a library entry's file (a sheet's atlas, an animation's
    timing); empty when there is none or it cannot be read."""
    file = entry.get("manifest_file")
    return read_json(Path(file)) if file else {}


def make_entry(
    image: dict, file: Path, *, project_label: str, project_path: Path | None = None
) -> dict:
    """A library entry for one kept render: a still, a clip or a track.

    It keeps the render's settings and says which render it was (``render_id`` in
    ``project_path``), so the viewer shows how it was made and the history leads back, and
    the file's size (and a picture's width and height) as it is on disk now.
    """
    media = image.get("media") or media_of(str(file))
    return {
        "id": uuid.uuid4().hex[:8],
        "file": str(Path(file).resolve()),
        "kind": media_kinds.library_kind(media),
        "prompt": image.get("prompt", ""),
        "label": image.get("label", ""),
        "seed": image.get("seed"),
        "project": project_label,
        "created": clock.now(),
        **file_facts(file),
        **({"params": image["params"]} if image.get("params") else {}),
        **({"render_id": image["id"]} if image.get("id") else {}),
        # The prompt row it came from, so the assets lay it out by prompt once kept too.
        **(
            {"prompt_index": image["prompt_index"]} if image.get("prompt_index") is not None else {}
        ),
        **({"project_path": str(Path(project_path).resolve())} if project_path else {}),
        # A file from the person's disk, not a render: the assets find it by this.
        **({"imported": True} if image.get("imported") else {}),
        **_where_made(image),
        **marks_of(image),
    }


# The first generate tab's id (``tabs.MAIN``): a render from before tabs was made there.
FIRST_TAB = "1"
_RUN_STAMP = "run-%Y%m%d-%H%M%S"


def run_of(file: str | Path) -> str | None:
    """The run a render was made in: its ``renders/run-<time>/`` folder's name, or None."""
    name = Path(file).parent.name
    return name if name.startswith("run-") else None


def _where_made(image: dict) -> dict:
    """The generate tab and run a render was made in, as the assets filter and group by them."""
    if not image.get("id") or image.get("imported"):
        return {}
    run = run_of(image.get("file", ""))
    return {"tab": str(image.get("tab") or FIRST_TAB), **({"run": run} if run else {})}


def _made_at(file: Path) -> str:
    """When a render was made: its run folder's time (local, as it was named), else the file's."""
    run = run_of(file)
    try:
        if run is not None:
            made = datetime.strptime(run[:19], _RUN_STAMP).astimezone(UTC)
        else:
            made = datetime.fromtimestamp(file.stat().st_mtime, UTC)
    except (ValueError, OSError):
        return clock.now()
    return made.isoformat(timespec="seconds")


def render_row(
    image: dict, *, entry_id: str, project_label: str, project_path: Path, state: str
) -> dict:
    """The assets row of a held render (``features/gallery/assets.py``): the render as images.json holds
    it, and what the assets search reads (its kind, tab, run, sizes, folder, when it was made).

    The row mirrors the render until it is kept; keeping makes it the library entry
    (``make_entry``), and the id stays.
    """
    file = Path(image["file"]).resolve()
    media = image.get("media") or media_of(str(file))
    params = image.get("params") or {}
    rest = {k: v for k, v in image.items() if k not in ("id", "file")}
    return {
        **rest,
        "id": entry_id,
        "file": str(file),
        "kind": media_kinds.library_kind(media),
        "prompt": image.get("prompt", ""),
        "label": image.get("label", ""),
        "project": project_label,
        "created": _made_at(file),
        "render_id": image["id"],
        "project_path": str(Path(project_path).resolve()),
        **({k: params[k] for k in ("width", "height") if params.get(k)}),
        **_where_made(image),
        **marks_of(image),
        "state": state,
    }


def make_build_entry(
    stage: str,
    manifest: dict,
    file: Path,
    *,
    tags: list[str],
    project_label: str,
    provenance: dict,
) -> dict:
    """A library entry for a finished sheet or animation (the build half).

    Everything comes from the manifest the save returned or the file it wrote.
    `provenance` says how it was made: the frame set, the renders its frames
    were copied from, and the steps in between, so the library can lead back.
    ``tags`` are its frames' (``frame_tags``), so a set tagged in the gallery is
    still found once it has been packed; they are the app's (``tag_source``).
    """
    file = Path(file).resolve()
    if stage == "pack":
        kind = "sheet"
        width = manifest["sheet"]["width"]
        height = manifest["sheet"]["height"]
        count = manifest["source"]["count"]
        extra: dict = {}
    else:
        animation = manifest["animation"]
        kind = "animation"
        width = animation["width"]
        height = animation["height"]
        count = animation["frames"]
        extra = {"format": animation["format"]}
    frames = provenance.get("frames", [])
    return {
        "id": uuid.uuid4().hex[:8],
        "file": str(file),
        "manifest_file": str(file.with_suffix(".json")),
        "kind": kind,
        **extra,
        "width": width,
        "height": height,
        "count": count,
        "file_size": file.stat().st_size,
        # What the grid and the search show for a still's prompt: the set and
        # the first frame's prompt, so a sheet is found by what it depicts.
        "prompt": (frames[0].get("prompt", "") if frames else ""),
        "label": provenance.get("set", ""),
        "seed": None,
        "project": project_label,
        "created": clock.now(),
        "provenance": provenance,
        "starred": False,
        "tags": tags,
        "tag_source": "app",
    }


def frame_tags(render_ids: Sequence[object], carried: Mapping[str, list[str]]) -> list[str]:
    """The tags of what a set's frames were made from: each frame's render's, as its row
    carries them now (``carried``; a frame from no render, or one imported, brings none). The
    ones most frames share first, then in the order first met; at most ``MAX_TAGS``."""
    count: dict[str, int] = {}
    for render_id in render_ids:
        for tag in carried.get(render_id, []) if isinstance(render_id, str) else []:
            count[tag] = count.get(tag, 0) + 1
    met = list(count)
    return sorted(met, key=lambda tag: (-count[tag], met.index(tag)))[:MAX_TAGS]


# ---- the rows of a game's renders ---------------------------------------------------------------

# A render's row waits for review; a picture imported from disk is kept at once.
TO_REVIEW, KEPT = "to_review", "kept"


class RenderMatch(TypedDict):
    """Each render matched to its row (``match_renders``)."""

    seen: set[str]
    mirrored: dict[str, Mapping[str, object]]
    new: list[tuple[str, Mapping[str, object]]]
    rows: dict[str, str]


def _fresh(taken: set[str]) -> str:
    while True:
        candidate = uuid.uuid4().hex[:8]
        if candidate not in taken:
            return candidate


def match_renders(
    images: Sequence[Mapping[str, object]],
    rows: list[RenderRow],
    here: str,
) -> RenderMatch:
    """Each render matched to its row, by render id here or else by file.

    ``seen``: the row ids matched; ``mirrored``: ``{row id: render}`` for the matched rows not
    kept; ``new``: ``[(row id, render)]`` for the renders with no row yet, each given its own
    id unless a row has it already; ``rows``: ``{render id: row id}`` of the matched ones.
    The rows' files are resolved only when a render's id matched none: each asks the disk.
    """
    by_render: dict[str, tuple[str, str]] = {}
    for row_id, render_id, path, state, _ in rows:
        if render_id and path in (here, None):
            by_render.setdefault(render_id, (row_id, state))
    by_file: dict[str, tuple[str, str]] | None = None
    taken = {row_id for row_id, *_ in rows}
    matched: RenderMatch = {"seen": set(), "mirrored": {}, "new": [], "rows": {}}
    for image in images:
        render_id = str(image["id"])
        found = by_render.get(render_id)
        if found is None:
            if by_file is None:
                by_file = {norm_file(file): (row_id, state) for row_id, _, _, state, file in rows}
            found = by_file.get(norm_file(str(image["file"])))
        if found is not None:
            matched["seen"].add(found[0])
            matched["rows"][render_id] = found[0]
            if found[1] != KEPT:
                matched["mirrored"][found[0]] = image
            continue
        row_id = render_id if render_id not in taken else _fresh(taken)
        taken.add(row_id)
        matched["new"].append((row_id, image))
    return matched


def _rows_for(
    repo: LibraryRepository, images: Sequence[Mapping[str, object]], here: str
) -> list[RenderRow]:
    """The rows ``images`` can match: by render id, and by file for those whose id has none.
    Asked of the database, so one new render costs the same in a library of any size."""
    rows = repo.render_rows_among([str(image["id"]) for image in images])
    known = {render_id for _, render_id, path, _, _ in rows if path in (here, None)}
    rest = [str(Path(str(i["file"])).resolve()) for i in images if str(i["id"]) not in known]
    return rows + repo.render_rows_at(rest)


def render_rows_of(
    repo: LibraryRepository,
    images: Sequence[Mapping[str, object]],
    *,
    folder: Path,
    label: str,
    seed: Mapping[str, list[str]] | None = None,
) -> dict[str, str]:
    """``{render id: row id}`` for ``images`` of the game in ``folder``: a render's tags live on
    its row, so each has one, matched as ``match_renders`` matches it and made now when it has
    none (to review; a picture imported from disk kept). ``seed`` is the tags a render carried in
    ``images.json`` before they lived on its row: a row made now is made with them. One there
    already takes them through ``TagService.renders``, the way in for everything else."""
    here = str(Path(folder).resolve())
    matched = match_renders(images, _rows_for(repo, images, here), here)
    seed = seed or {}
    added = [
        {
            **render_row(
                dict(image),
                entry_id=row_id,
                project_label=label,
                project_path=folder,
                state=KEPT if image.get("imported") else TO_REVIEW,
            ),
            "tags": list(seed.get(str(image["id"])) or []),
        }
        for row_id, image in matched["new"]
    ]
    if added:
        repo.add(added)  # an entry is given the id of the row it became
    return {**matched["rows"], **{e["render_id"]: e["id"] for e in added}}
