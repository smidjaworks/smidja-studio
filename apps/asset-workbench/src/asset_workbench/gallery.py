"""The library's entries: kept images the user has saved out of a session.

Each entry points at an image file by absolute path. Whether the file is still
there is checked per read, never stored -- the disk, not the list, is the truth.
The entries live in the catalog's file (``services/gallery_service.py``).
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from comfy_batch import media_of

from . import clock
from . import media as media_kinds
from .marks import marks_of
from .services.file_facts import file_facts


def manifest_of(entry: dict) -> dict:
    """The manifest saved beside a library entry's file (a sheet's atlas, an animation's
    timing); empty when there is none or it cannot be read."""
    try:
        manifest = json.loads(Path(entry.get("manifest_file") or "").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return manifest if isinstance(manifest, dict) else {}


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
    project_label: str,
    provenance: dict,
) -> dict:
    """A library entry for a finished sheet or animation (the build half).

    Everything comes from the manifest the save returned or the file it wrote.
    `provenance` says how it was made: the frame set, the renders its frames
    were copied from, and the steps in between, so the library can lead back.
    Tags are those the frames carried, so a set tagged in the gallery is still
    found once it has been packed.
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
    tags = sorted({tag for frame in frames for tag in frame.get("tags", [])})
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
        **marks_of({"tags": tags}),
    }
