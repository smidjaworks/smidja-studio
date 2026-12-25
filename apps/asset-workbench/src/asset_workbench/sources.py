"""A game's footage: folders of frames it reads besides its own folder.

The game's main folder keeps its prompts, renders, library and catalog. A footage folder only
brings frames: it opens as a frame set of its own (named after the folder), and what the build
half makes from it goes to the folder's own output root (``<folder>/out`` unless told), so footage
that was a project of its own keeps its picks and cutouts. Kept in ``sources.json`` in the game's
``.asset-workbench/``, one ``{id, label, path, output_root}`` per folder. The folders are kept as
``stored_paths`` keeps a path (from the game's folder when inside it, else absolute with forward
slashes) and read back as this system's paths.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing
from workbench_fs import current

from .projectdir import project_file
from .stored_paths import from_stored, to_stored


def norm_file(file: str | Path) -> str:
    """A path as two compare it (``FileSystem.key``): resolved, in the case the system compares."""
    return current().key(file)


def same_path(a: str | Path, b: str | Path) -> bool:
    """Whether ``a`` and ``b`` are one file or folder."""
    return current().same(a, b)


def load(game: str | Path) -> list[dict]:
    """The game's footage folders, in the order added, their paths this system's. A hand-edited
    row missing its path is skipped."""
    rows = project_file(game, "sources").read()
    return [_read_row(r, game) for r in rows if isinstance(r, dict) and _text(r.get("path"))]


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _read_row(row: Mapping[str, object], game: str | Path) -> dict[str, str]:
    """A kept row with its folders read against the game's folder (an old row's native ones too)."""
    folder = from_stored(str(row["path"]), game)
    output = row.get("output_root")
    return {
        "id": str(row.get("id") or ""),
        "label": str(row.get("label") or "") or folder.name or str(folder),
        "path": str(folder),
        "output_root": str(
            from_stored(output, game) if isinstance(output, str) and output else folder / "out"
        ),
    }


def _kept_row(row: Mapping[str, str], game: str | Path) -> dict[str, str]:
    """A row as ``sources.json`` keeps it: its folders as ``stored_paths`` writes them."""
    root = Path(game).resolve()
    return {**row, "path": _kept(row["path"], root), "output_root": _kept(row["output_root"], root)}


def _kept(folder: str, root: Path) -> str:
    """One folder as it is kept; one of another system's (not absolute here) stays as it was read."""
    held = Path(folder)
    return to_stored(held.resolve(), root) if held.is_absolute() else to_stored(folder)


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
    file = project_file(game, "sources")
    with file.lock:
        rows = load(game)
        found = next((r for r in rows if same_path(r["path"], folder)), None)
        if found is not None:
            return found
        resolved = folder.resolve()
        row = {
            "id": uuid.uuid4().hex[:8],
            "label": label or resolved.name or str(resolved),
            "path": str(resolved),
            "output_root": str(Path(output_root).resolve())
            if output_root
            else str(resolved / "out"),
        }
        file.write([_kept_row(r, game) for r in [*rows, row]])
    return row


def is_missing(row: Mapping[str, str]) -> bool:
    """Whether a footage folder is not found here: moved, on a drive not plugged in, or a path of
    another system's (a game made on Windows opened on Linux)."""
    try:
        return not Path(row["path"]).is_dir()
    except OSError:
        return True


def move(game: str | Path, source_id: str, folder: str | Path, output_root: str) -> dict[str, str]:
    """Read a footage folder from where it is now (``folder``, which must be one): its row keeps
    its id and label, its path and output root are the ones given."""
    folder = Path(folder)
    if not folder.is_dir():
        raise Invalid("source.folder_missing", "no such directory: {path}", path=folder)
    if same_path(folder, game):
        raise Invalid("source.game_folder", "that is the game's own folder")
    file = project_file(game, "sources")
    with file.lock:
        rows = load(game)
        row = next((r for r in rows if r["id"] == source_id), None)
        if row is None:
            raise Missing("source.missing", "no footage folder {id}", id=source_id)
        row.update(path=str(folder.resolve()), output_root=output_root)
        file.write([_kept_row(r, game) for r in rows])
    return row


def remove(game: str | Path, source_id: str) -> dict:
    """Stop reading a footage folder; nothing in it is deleted. KeyError when there is none."""
    file = project_file(game, "sources")
    with file.lock:
        rows = load(game)
        gone = next((r for r in rows if r["id"] == source_id), None)
        if gone is None:
            raise Missing("source.missing", "no footage folder {id}", id=source_id)
        file.write([_kept_row(r, game) for r in rows if r["id"] != source_id])
    return gone
