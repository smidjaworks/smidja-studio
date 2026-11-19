"""A game's footage: folders of frames it reads besides its own folder.

The game's main folder keeps its prompts, renders, library and catalog. A footage folder only
brings frames: it opens as a frame set of its own (named after the folder), and what the build
half makes from it goes to the folder's own output root (``<folder>/out`` unless told), so footage
that was a project of its own keeps its picks and cutouts. Kept in ``sources.json`` in the game's
``.asset-workbench/``, one ``{id, label, path, output_root}`` per folder.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing

from .projectdir import project_file


def norm_file(file: str | Path) -> str:
    """A path as two compare it: resolved (links followed), in the case the system compares."""
    try:
        return os.path.normcase(str(Path(file).resolve()))
    except (OSError, TypeError, ValueError):
        return os.path.normcase(str(file))


def same_path(a: str | Path, b: str | Path) -> bool:
    """Whether ``a`` and ``b`` are one file or folder (``norm_file`` of each)."""
    return norm_file(a) == norm_file(b)


def load(game: str | Path) -> list[dict]:
    """The game's footage folders, in the order added. A hand-edited row missing its path is skipped."""
    rows = project_file(game, "sources").read()
    return [
        {
            "id": str(r.get("id") or ""),
            "label": r.get("label") or Path(r["path"]).name or r["path"],
            "path": r["path"],
            "output_root": r.get("output_root") or str(Path(r["path"]) / "out"),
        }
        for r in rows
        if isinstance(r, dict) and isinstance(r.get("path"), str) and r["path"]
    ]


def add(
    game: str | Path,
    folder: str | Path,
    *,
    label: str | None = None,
    output_root: str | Path | None = None,
) -> dict:
    """Add a folder of frames as footage; one already added answers as it is."""
    folder = Path(folder)
    if not folder.is_dir():
        raise Invalid("source.folder_missing", "no such directory: {path}", path=folder)
    if same_path(folder, game):
        raise Invalid("source.game_folder", "that is the game's own folder")
    rows = load(game)
    found = next((r for r in rows if same_path(r["path"], folder)), None)
    if found is not None:
        return found
    resolved = folder.resolve()
    row = {
        "id": uuid.uuid4().hex[:8],
        "label": label or resolved.name or str(resolved),
        "path": str(resolved),
        "output_root": str(Path(output_root).resolve()) if output_root else str(resolved / "out"),
    }
    project_file(game, "sources").write([*rows, row])
    return row


def remove(game: str | Path, source_id: str) -> dict:
    """Stop reading a footage folder; nothing in it is deleted. KeyError when there is none."""
    rows = load(game)
    gone = next((r for r in rows if r["id"] == source_id), None)
    if gone is None:
        raise Missing("source.missing", "no footage folder {id}", id=source_id)
    project_file(game, "sources").write([r for r in rows if r["id"] != source_id])
    return gone
