"""An item's history as the page shows it: what it came from, what came of it.

The links are rows of the open game's catalog (see ``asset_workbench.lineage``); this
walks them from one item, both ways, and says of every item on the way whether it can
still be opened. A render its game no longer lists is "on disk" when its file is still there; anything else that went is
"gone", and is shown from the snapshot taken when the link was made.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing

from ... import frameset, game_ids, lineage, sources
from ...catalog.repository import LibraryRepository
from ...projectdir import project_file
from ...services.catalog_database import for_project
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ...set_rows import SetRows
from ...web.game_scope import address

# How far the history walks: back to the first thing made, forward only a little,
# since a still can have a hundred clips made from it.
ANCESTOR_DEPTH = 8
DESCENDANT_DEPTH = 2

_THUMB_NAME = re.compile(r"^[0-9a-f]{20}\.(jpg|png)$")


@dataclass
class _Seen:
    """What one walk has looked up: the known games' folders by id, what those games are called,
    and each item's state."""

    folders: dict[str, Path]
    states: dict[str, str] = field(default_factory=dict)
    names: dict[Path, str] = field(default_factory=dict)


class LineageService:
    """Reads the history for the routes; an item named without its project is the request's game's."""

    def __init__(self, registry: Registry, gallery: GalleryService) -> None:
        self._registry = registry
        self._gallery = gallery

    def store(self) -> lineage.Lineage:
        studio = self._registry.current()
        return lineage.default(None if studio is None else studio.folder)

    def ref(self, kind: str, item_id: str, project: str | None) -> lineage.Ref:
        """The item a request names. ``project`` is the folder of the game holding a render or
        frame set, or the game's id; none is the open game. A frame set named by its name is
        keyed by its row's id (ADR 0007). ``lineage.game_missing`` for an id no known game has."""
        where: str | Path | None = project
        if kind != "library" and not where:
            studio = self._registry.current()
            if studio is None:
                raise Invalid(
                    "lineage.no_project", "open a project, or say which project the item is in"
                )
            where = studio.folder
        item_ref = lineage.ref(kind, where, item_id)
        if kind != "library" and where:
            folder = self._folder(where)
            if kind == "frameset":
                item_ref["id"] = SetRows(folder).key(item_id)
        return item_ref

    @staticmethod
    def _folder(where: str | Path) -> Path:
        """The folder ``where`` names: a folder itself, or the folder of the game whose id it is,
        refused when no known game has that id rather than guessed."""
        if isinstance(where, Path) or game_ids.is_path(where):
            return Path(where)
        folder = lineage.folder_of(where)
        if folder is None:
            raise Missing("lineage.game_missing", "no known game has the id {game}", game=where)
        return folder

    def history(self, kind: str, item_id: str, project: str | None = None) -> dict:
        """``{"recorded", "item"}``: the item with ``parents`` back to the first thing it
        came from and ``children`` a little way forward, each link saying how it was used."""
        item_ref = self.ref(kind, item_id, project)
        key = lineage.key_of(item_ref)
        store = self.store()
        up = store.walk(item_ref, "up", ANCESTOR_DEPTH)
        if key not in up["nodes"] and kind == "frameset" and item_ref["id"] != item_id:
            # A set's item recorded under its name (before ids, ADR 0007).
            item_ref = lineage.ref(kind, item_ref["project"], item_id)
            key = lineage.key_of(item_ref)
            up = store.walk(item_ref, "up", ANCESTOR_DEPTH)
        if key not in up["nodes"]:
            return {"recorded": False, "item": None}
        down = store.walk(item_ref, "down", DESCENDANT_DEPTH)
        seen = _Seen(lineage.game_folders())
        item = self._shown(up, key, seen)
        item["parents"] = self._walk(up, key, "up", ANCESTOR_DEPTH, {key}, seen)
        item["children"] = self._walk(down, key, "down", DESCENDANT_DEPTH, {key}, seen)
        return {"recorded": True, "item": item}

    def thumb(self, name: str) -> Path:
        """A snapshot thumbnail's file. KeyError for a name that is not one."""
        if not _THUMB_NAME.match(name):
            raise Missing("lineage.thumb_missing", "no history thumbnail {name}", name=name)
        path = self.store().thumbs / name
        if not path.is_file():
            raise Missing("lineage.thumb_missing", "no history thumbnail {name}", name=name)
        return path

    def file(self, kind: str, item_id: str, project: str | None = None) -> Path:
        """The file an item of the history was made of, when it is still on disk."""
        node = self.store().node(self.ref(kind, item_id, project))
        file = node.get("file") if node else None
        if not isinstance(file, str) or not Path(file).is_file():
            raise Missing(
                "lineage.file_missing", "the file {id} was made of is no longer on disk", id=item_id
            )
        return Path(file)

    # ---- the walk ----------------------------------------------------------

    def _walk(
        self, data: lineage.Walked, key: str, way: str, depth: int, seen: set[str], known: _Seen
    ) -> list[dict]:
        if depth <= 0:
            return []
        edges = (
            lineage.Lineage.parents(data, key)
            if way == "up"
            else lineage.Lineage.children(data, key)
        )
        links = []
        for edge in sorted(edges, key=lambda e: str(e.get("at") or "")):
            other = str(edge["parent"] if way == "up" else edge["child"])
            if other in seen or other not in data["nodes"]:
                continue  # a loop: show what is sound
            shown = self._shown(data, other, known)
            branch = "parents" if way == "up" else "children"
            shown[branch] = self._walk(data, other, way, depth - 1, seen | {other}, known)
            links.append(
                {
                    "role": edge.get("role", ""),
                    "op": edge.get("op", ""),
                    "at": edge.get("at"),
                    **{k: edge[k] for k in ("count", "detail") if edge.get(k)},
                    "node": shown,
                }
            )
        return links

    def _game_name(self, folder: Path, known: _Seen) -> str:
        """The game at the work folder ``folder`` as the games list names it."""
        if folder not in known.names:
            studio = self._registry.studio_at(str(folder))
            known.names[folder] = (
                self._registry.name_of(studio)
                if studio is not None
                else self._registry.identity_of(folder, folder.name)[1]
            )
        return known.names[folder]

    def _shown(self, data: lineage.Walked, key: str, known: _Seen) -> dict[str, object]:
        node = data["nodes"][key]
        # The game's folder as it is now: the page names and opens the item by it. None for a
        # game no longer known: the item shows from its snapshot.
        project = node.get("project")
        folder = lineage.folder_of(project if isinstance(project, str) else None, known.folders)
        if key not in known.states:
            known.states[key] = self._state(node, folder)
        active = self._registry.current()
        return {
            "key": key,
            "kind": node["kind"],
            # A frame set is keyed by its row's id; the page names it by its name as it is now.
            "id": self._set_name(folder, str(node["id"]))
            if node["kind"] == "frameset"
            else node["id"],
            "project": str(folder) if folder is not None else None,
            "project_name": self._game_name(folder, known) if folder is not None else None,
            # Whether the item is in the project open now, so the page can go to it in place.
            "here": bool(
                folder is not None
                and active is not None
                and sources.same_path(folder, active.folder)
            ),
            **{
                k: node[k]
                for k in ("label", "prompt", "seed", "workflow", "media", "at")
                if node.get(k) is not None
            },
            "thumb": address(f"/lineage/thumb/{node['thumb']}") if node.get("thumb") else None,
            "state": known.states[key],
        }

    @staticmethod
    def _set_name(folder: Path | None, key: str) -> str:
        """The name of the set whose item is keyed ``key`` (its id, or its name from before ids)."""
        return SetRows(folder).name_of(key) if folder is not None else key

    @staticmethod
    def _holds(folder: Path, render_id: str) -> bool:
        """Whether the game in ``folder`` has the render: among its newest, or by its assets row."""
        newest = project_file(folder, "images").read()
        if any(isinstance(e, dict) and e.get("id") == render_id for e in newest):
            return True
        with for_project(folder).reading() as session:
            if session is None:
                return False
            repo = LibraryRepository(session)
            rows = repo.rows_of_renders([render_id], str(folder.resolve()))
            return any(not row.get("render_deleted") for row in repo.rows(list(rows.values())))

    def _state(self, node: dict, folder: Path | None) -> str:
        """``held`` (the app can open it), ``on disk`` (only its file is left) or ``gone``;
        ``folder`` is its game's."""
        file = Path(node["file"]) if node.get("file") else None
        on_disk = bool(file and file.is_file())
        if node["kind"] == "library":
            entry = self._gallery.entry(node["id"])
            if entry is not None and Path(entry["file"]).is_file():
                return "held"
        elif node["kind"] == "render" and folder is not None:
            if on_disk and self._holds(folder, str(node["id"])):
                return "held"
        elif node["kind"] == "frameset" and folder is not None:
            # Keyed by the set's id (by its name from before ids); a removed set's row stays.
            row = SetRows(folder).every().get(node["id"])
            if row is not None and row["removed_at"]:
                return "gone"
            name = row["name"] if row is not None else node["id"]
            try:
                if (frameset.set_path(folder, name) / frameset.MANIFEST).is_file():
                    return "held"
            except ValueError:
                pass  # a name no set could have: not held
        return "on disk" if on_disk else "gone"
