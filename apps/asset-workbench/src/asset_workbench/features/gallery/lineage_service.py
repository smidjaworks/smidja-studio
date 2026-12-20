"""An item's history as the page shows it: what it came from, what came of it.

The links are rows of the open game's catalog (see ``asset_workbench.lineage``); this
walks them from one item, both ways, and says of every item on the way whether it can
still be opened. A render past its project's newest 500, or one whose project is
not open, is "on disk" when its file is still there; anything else that went is
"gone", and is shown from the snapshot taken when the link was made.
"""

from __future__ import annotations

import re
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing

from ... import frameset, lineage
from ...projectdir import project_file
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ...set_rows import SetRows
from ...web.game_scope import address

# How far the history walks: back to the first thing made, forward only a little,
# since a still can have a hundred clips made from it.
ANCESTOR_DEPTH = 8
DESCENDANT_DEPTH = 2

_THUMB_NAME = re.compile(r"^[0-9a-f]{20}\.(jpg|png)$")


class LineageService:
    """Reads the history for the routes; an item named without its project is the request's game's."""

    def __init__(self, registry: Registry, gallery: GalleryService) -> None:
        self._registry = registry
        self._gallery = gallery

    def store(self) -> lineage.Lineage:
        studio = self._registry.current()
        return lineage.default(None if studio is None else studio.folder)

    def ref(self, kind: str, item_id: str, project: str | None) -> dict:
        """The item a request names. A render or frame set with no project is the open project's;
        a frame set named by its name is keyed by its row's id (ADR 0007)."""
        if kind != "library" and not project:
            studio = self._registry.current()
            if studio is None:
                raise Invalid(
                    "lineage.no_project", "open a project, or say which project the item is in"
                )
            project = str(studio.folder)
        if kind == "frameset" and project:
            item_id = SetRows(project).key(item_id)
        return lineage.ref(kind, project, item_id)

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
        states: dict[str, str] = {}
        item = self._shown(up, key, states)
        item["parents"] = self._walk(up, key, "up", ANCESTOR_DEPTH, {key}, states)
        item["children"] = self._walk(down, key, "down", DESCENDANT_DEPTH, {key}, states)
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
        if not node or not node.get("file") or not Path(node["file"]).is_file():
            raise Missing(
                "lineage.file_missing", "the file {id} was made of is no longer on disk", id=item_id
            )
        return Path(node["file"])

    # ---- the walk ----------------------------------------------------------

    def _walk(
        self, data: dict, key: str, way: str, depth: int, seen: set[str], states: dict
    ) -> list[dict]:
        if depth <= 0:
            return []
        edges = (
            lineage.Lineage.parents(data, key)
            if way == "up"
            else lineage.Lineage.children(data, key)
        )
        links = []
        for edge in sorted(edges, key=lambda e: e.get("at", "")):
            other = edge["parent"] if way == "up" else edge["child"]
            if other in seen or other not in data["nodes"]:
                continue  # a loop: show what is sound
            shown = self._shown(data, other, states)
            branch = "parents" if way == "up" else "children"
            shown[branch] = self._walk(data, other, way, depth - 1, seen | {other}, states)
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

    def _shown(self, data: dict, key: str, states: dict) -> dict:
        node = data["nodes"][key]
        if key not in states:
            states[key] = self._state(node)
        project = node.get("project")
        active = self._registry.current()
        return {
            "key": key,
            "kind": node["kind"],
            # A frame set is keyed by its row's id; the page names it by its name as it is now.
            "id": self._set_name(project, node["id"]) if node["kind"] == "frameset" else node["id"],
            "project": project,
            "project_name": Path(project).name if project else None,
            # Whether the item is in the project open now, so the page can go to it in place.
            "here": bool(
                project and active is not None and Path(project) == Path(active.folder).resolve()
            ),
            **{
                k: node[k]
                for k in ("label", "prompt", "seed", "workflow", "media", "at")
                if node.get(k) is not None
            },
            "thumb": address(f"/lineage/thumb/{node['thumb']}") if node.get("thumb") else None,
            "state": states[key],
        }

    @staticmethod
    def _set_name(project: str | None, key: str) -> str:
        """The name of the set whose item is keyed ``key`` (its id, or its name from before ids)."""
        return SetRows(project).name_of(key) if project else key

    def _state(self, node: dict) -> str:
        """``held`` (the app can open it), ``on disk`` (only its file is left) or ``gone``."""
        file = Path(node["file"]) if node.get("file") else None
        on_disk = bool(file and file.is_file())
        if node["kind"] == "library":
            entry = self._gallery.entry(node["id"])
            if entry is not None and Path(entry["file"]).is_file():
                return "held"
        elif node["kind"] == "render" and node.get("project"):
            held = {
                e.get("id")
                for e in project_file(Path(node["project"]), "images").read()
                if isinstance(e, dict)
            }
            if node["id"] in held and on_disk:
                return "held"
        elif node["kind"] == "frameset" and node.get("project"):
            folder = Path(node["project"])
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
