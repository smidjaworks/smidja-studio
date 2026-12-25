"""Item history: what each render, library entry and frame set was made from.

A link is recorded the moment something is made out of something else: a clip
rendered with a still as its start frame, a still kept to the library, a frame
set built from renders or decoded from a clip, a sheet packed from a set. The
item that was made also carries the link itself (its ``origin``), so a copied
index entry still says where it came from; the history is what answers the other
way round, "what was made from this?", within the game.

The links are rows of each game's catalog (``lineage_items`` and ``lineage_links``,
see ``catalog/repository/lineage.py``), in the game's ``.asset-workbench/``. Each item keeps a small snapshot -- a
thumbnail and the prompt, seed and workflow -- so a parent that is later deleted,
or drops out of its project's newest renders, still shows in the history of what
was made from it. The thumbnails are files in ``lineage-thumbs/`` beside the catalog.

An item's game is named by the game's id (``game_ids``), never its folder, so the links hold when
the folder moves. Links recorded before games had ids name the folder; the first read of a
catalog turns each such folder that is a known game's into that game's id (``upgrade``).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple, TypedDict

from sqlalchemy.exc import SQLAlchemyError

from sprite_workbench.web.errors import Invalid
from workbench_fs import write_atomic_bytes

from . import clock, game_ids, sources
from .catalog.db import NOT_WRITTEN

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


class KnownGame(NamedTuple):
    """A game the server knows: its work root, and its id in the games list (None for a game
    the list does not hold, as one opened from the command line)."""

    folder: Path
    listed_id: str | None


# The request's game and every game the server knows, to find a game by its id: both set by the
# server (`use_games`). Never used to choose a history: that is asked by folder (ADR 0009).
_active: Callable[[], Path | None] | None = None
_known: Callable[[], list[KnownGame]] | None = None


def use_games(
    active: Callable[[], Path | None], known: Callable[[], list[KnownGame]] | None = None
) -> None:
    """Keep each game's history in its own folder; ``active()`` names the open one (or None) and
    ``known()`` the games the server knows."""
    global _active, _known
    _active = active
    _known = known


def known_games() -> list[KnownGame]:
    """The games the server knows, the open one among them; with no server, the open one only."""
    games = list(_known()) if _known is not None else []
    active = _active() if _active is not None else None
    if active is not None and not any(sources.same_path(g.folder, active) for g in games):
        games.append(KnownGame(Path(active), None))
    return games


def default(project: str | Path | None) -> Lineage:
    """The history of the game whose folder is ``project``: its catalog file and thumbnails in
    the game's ``.asset-workbench/``. With None (no game), the workbench home's. Asked by
    folder, never by "the open game" (ADR 0009)."""
    from .projectdir import state_dir
    from .services.catalog_database import FILENAME, for_project, shared

    if project is None:
        return Lineage(shared(home() / FILENAME), home() / "lineage-thumbs")
    return Lineage(for_project(project), state_dir(project) / "lineage-thumbs")


class Ref(TypedDict):
    """How a link names an item: what it is, the game holding it, its id within that game.

    ``project`` is the game's id (``game_ids``), so a link outlives its game's folder moving;
    None for a library entry, which belongs to no game. A link recorded before games had ids
    whose folder is no known game's keeps that folder's path (``game_ids.is_path`` tells).
    """

    kind: str
    project: str | None
    id: str


def ref(kind: str, project: str | Path | None, item_id: str) -> Ref:
    """The ref of item ``item_id`` of kind ``kind`` in ``project``: a game's folder or its id."""
    if kind not in KINDS:
        raise Invalid(
            "lineage.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(KINDS)
        )
    game = game_of(project) if kind != "library" else None
    return Ref(kind=kind, project=game, id=str(item_id))


def game_of(project: str | Path | None) -> str | None:
    """The id a link names ``project``'s game by: ``project`` a game's folder (its id read, or
    written the first time) or already an id. A folder that is not there keeps its path, since
    no id can be kept in it."""
    if not project:
        return None
    if isinstance(project, str) and not game_ids.is_path(project):
        return project
    folder = Path(project).resolve()
    made = game_ids.of(folder, _listed_id(folder))
    return made if made is not None else str(folder)


def _listed_id(folder: Path) -> str | None:
    """The games list's id for the game at ``folder``, so its first id is the same."""
    return next((g.listed_id for g in known_games() if sources.same_path(g.folder, folder)), None)


def game_folders() -> dict[str, Path]:
    """Each known game's folder, by the id its history names it by (games with no id yet left
    out: nothing names them)."""
    found: dict[str, Path] = {}
    for game in known_games():
        game_id = game_ids.read(game.folder)
        if game_id is not None:
            found.setdefault(game_id, game.folder)
    return found


def folder_of(game: str | None, folders: Mapping[str, Path] | None = None) -> Path | None:
    """The folder of the game a ref names, from ``folders`` (``game_folders``, read when None):
    a path kept from before ids as it is; None for no game, or an id no known game has."""
    if not game:
        return None
    if game_ids.is_path(game):
        return Path(game)
    return (game_folders() if folders is None else folders).get(game)


class Walked(TypedDict):
    """Items and links near an item (``Lineage.walk``): each item by its key, and the links as
    ``{child, parent, role, op, at, count?, detail?}``, ends named by key."""

    nodes: dict[str, dict[str, object]]
    edges: list[dict[str, object]]


def key_of(item: Mapping[str, object]) -> str:
    return f"{item['kind']}|{item.get('project') or ''}|{item['id']}"


# ---- links recorded before games had ids -----------------------------------------------


def upgrade(db: CatalogDatabase) -> None:
    """Name by its game's id each item of ``db`` still named by a folder that is a known game's
    (or the catalog's own game's), as every link is written now. A folder no known game has
    stays as it is: still read, its game just not found. Nothing to do costs one query."""
    if not db.exists():
        return
    from .catalog.repository import LineageRepository

    with db.reading() as session:
        folders = [] if session is None else LineageRepository(session).folders()
    ids = ids_of(folders, owner_of(db))
    if not ids:
        return
    with db.writing() as session:
        repo = LineageRepository(session)
        for folder, game_id in ids.items():
            repo.adopt(folder, game_id)


def upgrade_quietly(db: CatalogDatabase) -> None:
    """``upgrade``, before reading or writing links: a catalog that cannot be upgraded now is
    read as it is, and tried again the next time."""
    try:
        upgrade(db)
    except (OSError, SQLAlchemyError):
        pass


def key_upgraded(key: str, owner: Path | None = None) -> str:
    """A history key in the form keys have now: one an old link wrote (``kind|<folder>|id``) whose
    folder is a known game's, or ``owner``'s (the game keeping the key), names the game's id;
    any other key stays as it is."""
    kind, _, rest = key.partition("|")
    folder, _, item_id = rest.rpartition("|")
    if not folder or not game_ids.is_path(folder):
        return key
    game_id = ids_of([folder], owner).get(folder)
    return key if game_id is None else f"{kind}|{game_id}|{item_id}"


def owner_of(db: CatalogDatabase) -> Path | None:
    """The game whose own catalog ``db`` is (``<game>/.asset-workbench/``), None for the home's."""
    from .projectdir import DIRNAME

    return db.path.parent.parent if db.path.parent.name == DIRNAME else None


def ids_of(folders: list[str], owner: Path | None) -> dict[str, str]:
    """Each of ``folders`` (as stored) that is a known game's, to that game's id."""
    if not folders:
        return {}
    games = [g.folder for g in known_games()] + ([owner] if owner is not None else [])
    found: dict[str, str] = {}
    for stored in folders:
        game = next((g for g in games if _same_folder(stored, g)), None)
        game_id = game_of(game) if game is not None else None
        if game_id is not None and not game_ids.is_path(game_id):
            found[stored] = game_id
    return found


def _same_folder(stored: str, folder: Path) -> bool:
    """Whether a folder as an old link stored it is ``folder``: the same folder on this system,
    or the same path written with either slash."""
    return sources.same_path(stored, folder) or game_ids.slashed(stored) == game_ids.slashed(
        folder.resolve()
    )


def node(
    item: Mapping[str, object], *, file: str | Path | None = None, **summary: object
) -> dict[str, object]:
    """An item about to take part in a link: its ref and what it looks like.

    ``summary`` is any of label, prompt, seed, workflow and media; ``file`` is the
    picture (or clip) the snapshot thumbnail is made from.
    """
    known = {k: v for k, v in summary.items() if k in SUMMARY and v not in (None, "")}
    return {**item, **known, **({"file": str(file)} if file else {})}


def link(
    project: str | Path | None,
    child: dict,
    parents: list[dict],
    *,
    op: str,
    detail: str | None = None,
) -> dict | None:
    """Record ``child`` as made from ``parents`` in ``project``'s history (the home's when None)
    and answer the origin it should carry. None when the history cannot be written: it is
    a record beside the thing, never part of it, so the thing stands without its link back."""
    try:
        return default(project).record(child, parents, op=op, detail=detail)
    except NOT_WRITTEN:
        return None


class Lineage:
    """The links between items, in a catalog file; the snapshot thumbnails in ``thumbs``."""

    def __init__(self, db: CatalogDatabase, thumbs: Path) -> None:
        self.db = db
        self.thumbs = Path(thumbs)

    def _read(self, how: str, *args, empty=None):
        from .catalog.repository import LineageRepository

        upgrade_quietly(self.db)
        with self.db.reading() as session:
            return empty if session is None else getattr(LineageRepository(session), how)(*args)

    # ---- reading ---------------------------------------------------------

    def node(self, item: Mapping[str, object]) -> dict[str, object] | None:
        """The item as it was last recorded, or None for one no link names."""
        return self._read("node", item)

    def walk(self, item: Mapping[str, object], way: str, depth: int) -> Walked:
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

    def record(
        self, child: dict, parents: list[dict], *, op: str, detail: str | None = None
    ) -> dict:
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
        upgrade_quietly(self.db)
        try:
            with self.db.writing() as session:
                return LineageRepository(session).record(
                    child, parents, op=op, at=clock.now(), detail=detail
                )
        except SQLAlchemyError as exc:
            raise OSError(f"could not record the history: {exc}") from exc

    # ---- walking ---------------------------------------------------------

    @staticmethod
    def parents(data: Walked, key: str) -> list[dict[str, object]]:
        return [e for e in data["edges"] if e["child"] == key]

    @staticmethod
    def children(data: Walked, key: str) -> list[dict[str, object]]:
        return [e for e in data["edges"] if e["parent"] == key]
