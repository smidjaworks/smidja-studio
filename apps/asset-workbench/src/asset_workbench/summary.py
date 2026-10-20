"""What a project holds, read straight from its folder for the landing page.

This never opens a Studio: a card for a project that is not open should cost a
few small file reads, not a render index restored into memory. Everything here
is read-only and tolerates a missing or half-written file by counting zero.
"""

from __future__ import annotations

import json
from pathlib import Path

from .projectdir import readable

# How many renders a card previews.
PREVIEWS = 4
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}

# The four milestones a card shows, in the order a project reaches them.
MILESTONES = ("prompts", "renders", "frames", "sheet")


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _render_files(folder: Path) -> list[Path]:
    """The indexed renders whose file is still there, oldest first."""
    index = _json(readable(folder, "images.json"))
    found = []
    for entry in index if isinstance(index, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            continue
        path = Path(entry["file"])
        path = path if path.is_absolute() else folder / path
        if path.is_file():
            found.append(path)
    return found


def preview_files(folder: Path) -> list[Path]:
    """The newest few renders, newest first: what the card's thumbnails show."""
    return list(reversed(_render_files(folder)[-PREVIEWS:]))


def _prompt_count(folder: Path) -> int:
    data = _json(readable(folder, "prompts.json"))
    prompts = data.get("prompts") if isinstance(data, dict) else None
    return len(prompts) if isinstance(prompts, list) else 0


def saved_prompts(folder: Path) -> list[dict]:
    """The prompts a project saved, as ``{label, prompt}``, in the order it saved them.

    A prompt that came from the library carries ``parent_id``, the saved prompt it is a
    variation of. A missing or half-written prompts.json reads as none, like the counts above.
    """
    data = _json(readable(folder, "prompts.json"))
    items = data.get("prompts") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    found = []
    for item in items:
        if not (isinstance(item, dict) and isinstance(item.get("prompt"), str)):
            continue
        entry = {"label": str(item.get("label") or ""), "prompt": item["prompt"]}
        if isinstance(item.get("from_library"), str) and item["from_library"]:
            entry["parent_id"] = item["from_library"]
        found.append(entry)
    return found


def _sheet_count(output_root: Path) -> int:
    sheets = output_root / "sheets"
    try:
        return sum(1 for f in sheets.iterdir() if f.suffix.lower() in _IMAGE_SUFFIXES)
    except OSError:
        return 0


def summarize(folder: Path, output_root: Path | None = None, frames_folder: Path | str | None = None) -> dict:
    """Counts, previews and the stage a project is at.

    ``frames_folder`` is the folder of frames a project was opened on (one migrated from
    sprite-workbench has no sets of its own), counted as a set like any other.

    ``stage`` is the first milestone not yet reached (the one to work on
    next), or the last one when all four are done.
    """
    folder = Path(folder)
    output_root = Path(output_root) if output_root else folder / "out"
    prompts = _prompt_count(folder)
    renders = len(_render_files(folder))
    # Imported here: studio imports this module's neighbours, and this one is read for the cards alone.
    from .studio import project_sets

    sets = project_sets(folder, frames_folder)
    frames = sum(s["count"] for s in sets)
    sheets = _sheet_count(output_root)
    reached = [prompts > 0, renders > 0, bool(sets), sheets > 0]
    # A project that began as a folder of frames never had prompts or renders;
    # those milestones are skipped for it rather than shown as undone.
    skipped = [bool(sets) and not (prompts or renders)] * 2 + [False, False]
    states = []
    current_given = False
    for done, skip in zip(reached, skipped):
        if done or skip:
            states.append("done")
        elif not current_given:
            states.append("current")
            current_given = True
        else:
            states.append("todo")
    stage = next((m for m, s in zip(MILESTONES, states) if s == "current"), MILESTONES[-1])
    return {
        "prompts": prompts,
        "renders": renders,
        "frames": frames,
        "sheets": sheets,
        "stage": stage,
        "milestones": [
            {"name": name, "state": state} for name, state in zip(MILESTONES, states)
        ],
        "previews": len(preview_files(folder)),
    }
