"""The library's entries: kept images the user has saved out of a session.

Each entry points at an image file by absolute path. Whether the file is still
there is checked per read, never stored -- the disk, not the list, is the truth.
The entries live in the catalog's file (``services/gallery_service.py``);
``load`` and ``save`` are the ``library.json`` of earlier versions, which the
sprite-workbench migration still writes and the first start imports.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from comfy_batch import media_of
from workbench_core.jsonstore import JsonFile

from .marks import marks_of


def default_path() -> Path:
    from . import settings

    return settings.home() / "library.json"


# What a kept render is in the library, by what it is: a picture is a still.
KIND_OF_MEDIA = {"image": "still", "video": "clip", "audio": "track"}


def make_entry(image: dict, file: Path, *, project_label: str, project_path: Path | None = None) -> dict:
    """A library entry for one kept render: a still, a clip or a track.

    It keeps the render's settings and says which render it was (``render_id`` in
    ``project_path``), so the viewer shows how it was made and the history leads back.
    """
    media = image.get("media") or media_of(str(file))
    return {
        "id": uuid.uuid4().hex[:8],
        "file": str(Path(file).resolve()),
        "kind": KIND_OF_MEDIA.get(media, "still"),
        "prompt": image.get("prompt", ""),
        "label": image.get("label", ""),
        "seed": image.get("seed"),
        "project": project_label,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **({"params": image["params"]} if image.get("params") else {}),
        **({"render_id": image["id"]} if image.get("id") else {}),
        **({"project_path": str(Path(project_path).resolve())} if project_path else {}),
        **marks_of(image),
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
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provenance": provenance,
        **marks_of({"tags": tags}),
    }


def load(path: Path) -> list[dict]:
    data = JsonFile(path, list).read()
    # Skip hand-edited entries without an id or file, which no reader can use.
    return [
        e for e in data
        if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("file"), str)
    ]


def save(entries: list[dict], path: Path) -> None:
    JsonFile(path, list).write(entries)
