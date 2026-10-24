"""Item history: what each render, library entry and frame set was made from.

A link is recorded the moment something is made out of something else: a clip
rendered with a still as its start frame, a still kept to the library, a frame
set built from renders or decoded from a clip, a sheet packed from a set. The
item that was made also carries the link itself (its ``origin``), so a copied
index entry still says where it came from; the history is what answers the other
way round, "what was made from this?", across every project.

The links are rows of each game's catalog (``lineage_items`` and ``lineage_links``,
see ``catalog/repository/lineage.py``), in the game's ``.asset-workbench/``. Each item keeps a small snapshot -- a
thumbnail and the prompt, seed and workflow -- so a parent that is later deleted,
or drops out of its project's newest renders, still shows in the history of what
was made from it. The thumbnails are files in ``lineage-thumbs/`` beside the catalog.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy.exc import SQLAlchemyError
from workbench_core.jsonstore import JsonFile

if TYPE_CHECKING:
    from .services.catalog_database import CatalogDatabase

# The kinds an item can be, by where it lives: a render is held by a project, a
# library entry by the home, a frame set by a project's frames/ folder.
KINDS = ("render", "library", "frameset")

# How wide a snapshot thumbnail is; the history shows them small.
SNAPSHOT_WIDTH = 160

# The fields of a node that describe the item, as the history shows it.
SUMMARY = ("label", "prompt", "seed", "workflow", "media", "file", "thumb", "at")


# Where a server keeps its files when it was pointed somewhere other than the home
# (a test, the schema's probe): set by `keep_in`, read by everything that records a link.
_home: Path | None = None


def keep_in(home: Path | None) -> None:
    """Keep the history in ``home`` (beside the library a server was given), or, with
    None, in the workbench home."""
    global _home
    _home = Path(home) if home is not None else None


def home() -> Path:
    """The folder the history's catalog and thumbnails are in."""
    from . import settings

    return _home or settings.home()


# Which game is open, for a record that names none: set by the server (`use_games`).
_active = None


def use_games(active) -> None:
    """Keep each game's history in its own folder; ``active()`` names the open one (or None)."""
    global _active
    _active = active


def default(project: str | Path | None = None) -> Lineage:
    """The history of ``project``'s game, or of the open one: its catalog file and thumbnails
    in the game's ``.asset-workbench/``. With no game at all, the workbench home's."""
    from .projectdir import state_dir
    from .services.catalog_database import FILENAME, for_project, shared

    folder = project if project is not None else (_active() if _active is not None else None)
    if folder is None:
        return Lineage(shared(home() / FILENAME), home() / "lineage-thumbs")
    return Lineage(for_project(folder), state_dir(folder) / "lineage-thumbs")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ref(kind: str, project: str | Path | None, item_id: str) -> dict:
    """How a link names an item: what it is, the project folder holding it, its id.

    The project is a folder path rather than a project id, since a project opened from
    the command line has no id; a library entry belongs to no project.
    """
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    folder = str(Path(project).resolve()) if project and kind != "library" else None
    return {"kind": kind, "project": folder, "id": str(item_id)}


def key_of(item: dict) -> str:
    return f"{item['kind']}|{item.get('project') or ''}|{item['id']}"


def node(item: dict, *, file: str | Path | None = None, **summary) -> dict:
    """An item about to take part in a link: its ref and what it looks like.

    ``summary`` is any of label, prompt, seed, workflow and media; ``file`` is the
    picture (or clip) the snapshot thumbnail is made from.
    """
    known = {k: v for k, v in summary.items() if k in SUMMARY and v not in (None, "")}
    return {**item, **known, **({"file": str(file)} if file else {})}


class Lineage:
    """The links between items, in a catalog file; the snapshot thumbnails in ``thumbs``."""

    def __init__(self, db: CatalogDatabase, thumbs: Path) -> None:
        self.db = db
        self.thumbs = Path(thumbs)

    def _read(self, how: str, *args, empty=None):
        from .catalog.repository import LineageRepository

        with self.db.reading() as session:
            return empty if session is None else getattr(LineageRepository(session), how)(*args)

    # ---- reading ---------------------------------------------------------

    def node(self, item: dict) -> dict | None:
        """The item as it was last recorded, or None for one no link names."""
        return self._read("node", item)

    def walk(self, item: dict, way: str, depth: int) -> dict:
        """``{"nodes": {key: node}, "edges": [edge]}`` within ``depth`` steps of the item,
        ``"up"`` to what it was made from or ``"down"`` to what was made from it."""
        return self._read("walk", item, way, depth, empty={"nodes": {}, "edges": []})

    # ---- writing ---------------------------------------------------------

    def snapshot(self, file: str | Path | None) -> str | None:
        """A small thumbnail of ``file`` kept beside the catalog, named by its content.

        None when there is no file or it cannot be read as a picture, a clip or a track:
        the history then shows the item without a picture.
        """
        if not file or not Path(file).is_file():
            return None
        from .thumbs import thumbnail_of_file, thumbnail_type

        try:
            body = thumbnail_of_file(Path(file), SNAPSHOT_WIDTH)
        except Exception:  # noqa: BLE001 -- an unreadable file just has no snapshot
            return None
        suffix = ".png" if thumbnail_type(body) == "image/png" else ".jpg"  # a track's waveform
        name = hashlib.sha256(body).hexdigest()[:20] + suffix
        target = self.thumbs / name
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic_bytes(target, body)
        return name

    def record(self, child: dict, parents: list[dict], *, op: str, detail: str | None = None) -> dict:
        """Link ``child`` to each of ``parents`` and return the origin it should carry.

        ``child`` and each parent are :func:`node` dicts; a parent also has ``role``
        (how it was used: "start frame", "kept from", "frames of") and may have
        ``count`` (how many of the child's frames came from it). Thumbnails are made
        before the catalog is written, since decoding a clip's first frame is slow.
        A catalog that cannot be written raises OSError, as a file that cannot would.
        """
        from .catalog.repository import LineageRepository

        for item in (child, *parents):
            if "thumb" not in item:
                item["thumb"] = self.snapshot(item.get("file"))
        try:
            with self.db.writing() as session:
                return LineageRepository(session).record(child, parents, op=op, at=now(), detail=detail)
        except SQLAlchemyError as exc:
            raise OSError(f"could not record the history: {exc}") from exc

    def import_json(self, path: Path) -> int | None:
        """Bring the ``lineage.json`` of earlier versions in, once, and leave it where it is.

        How many links came in; None when there is nothing to bring in or the catalog
        already holds history. Asked of the file first, so no catalog is made for nothing.
        """
        from .catalog.repository import LineageRepository

        if not Path(path).is_file() or self._read("held", empty=False):
            return None
        data = JsonFile(path).read()
        if not isinstance(data, dict) or not isinstance(data.get("nodes"), dict) or not data["nodes"]:
            return None
        with self.db.writing() as session:
            return LineageRepository(session).import_json(data) or None

    # ---- walking ---------------------------------------------------------

    @staticmethod
    def parents(data: dict, key: str) -> list[dict]:
        return [e for e in data["edges"] if e["child"] == key]

    @staticmethod
    def children(data: dict, key: str) -> list[dict]:
        return [e for e in data["edges"] if e["parent"] == key]


def write_atomic_bytes(path: Path, body: bytes) -> None:
    """Write through a temporary name, so a crash never leaves half a thumbnail."""
    # A name of its own: two renders of the same picture may snapshot it at once.
    partial = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.part")
    partial.write_bytes(body)
    partial.replace(path)
