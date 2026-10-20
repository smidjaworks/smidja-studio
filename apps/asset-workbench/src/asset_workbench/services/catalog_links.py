"""Whether what the catalog links to is still there: library pictures and frame sets of known projects."""

from __future__ import annotations

from pathlib import Path

from ..studio import project_sets
from .gallery_service import GalleryService
from .registry import Registry


def same_path(a: str, b: str) -> bool:
    return Path(a).resolve() == Path(b).resolve()


def known_project(registry: Registry, path: str) -> dict:
    """A project the workbench knows, by its folder. Anything else is refused, so a frame-set
    route never reads a folder that is not a project's."""
    found = next((p for p in registry.known() if same_path(p["path"], path)), None)
    if found is None:
        raise KeyError(f"not a known project: {path}")
    return found


def sets_of(project: dict) -> list[dict]:
    return project_sets(project["path"], project["frames"])


def link_check(registry: Registry, gallery: GalleryService):
    """Whether a link's target still exists: a library entry on disk, or a frame set in the
    project the link names (one that has left the projects list counts as gone)."""
    entries = {e["id"]: e["exists"] for e in gallery.annotated_entries()}
    known = registry.known()
    sets: dict[str, set[str]] = {}

    def names(path: str) -> set[str]:
        if path not in sets:
            project = next((p for p in known if same_path(p["path"], path)), None)
            sets[path] = {s["name"] for s in sets_of(project)} if project else set()
        return sets[path]

    def check(link: dict) -> bool:
        if link["kind"] == "library":
            return entries.get(link["ref"], False)
        return bool(link.get("project")) and link["ref"] in names(link["project"])

    return check
