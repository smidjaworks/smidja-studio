"""Whether what the catalog links to is still there: library pictures and frame sets of known projects."""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from pathlib import Path
from typing import cast

from sprite_workbench import versions as set_versions
from sprite_workbench.chain import shown_frames
from sprite_workbench.versions import Versions
from sprite_workbench.web.errors import Missing

from ... import projects, sources
from ...catalog.repository import CatalogRepository
from ...frameset import ListedSet
from ...gallery import manifest_of
from ...services import set_admin
from ...services.catalog_database import CatalogDatabase, for_project
from ...services.gallery_service import Entry, GalleryService
from ...services.registry import KnownFolder, Registry
from ...set_rows import SetRows
from ...sources import same_path
from ...studio import project_sets
from .catalog_service import CatalogService, Slot


def known_project(registry: Registry, path: str) -> KnownFolder:
    """A project the workbench knows, by its folder. Anything else is refused, so a frame-set
    route never reads a folder that is not a project's."""
    found = next((p for p in registry.known() if same_path(p["path"], path)), None)
    if found is None:
        raise Missing("project.unknown", "not a known project: {path}", path=path)
    return found


def version_folder(project: KnownFolder, held: ListedSet, version: int | None) -> Path:
    """Where version ``version`` of the set ``held`` is (None: its current one), under the
    output root of ``project``, the ``known`` entry it was found in (a footage set's stages
    write under its own folder's). A set from before versions is not read into them: its frames
    are its cutouts or its picks where they are (``chain.shown_frames``). A version that is not
    there is refused (``versions.no_version``)."""
    root = set_admin.project_root(project)
    if version is None:
        return shown_frames(held["path"], root)
    versions = Versions(Path(held["path"]), root)
    return versions.folder_of(versions.known(version).n)


def linked_set(
    registry: Registry, link: Mapping[str, object]
) -> tuple[KnownFolder, ListedSet] | None:
    """The frame set a catalog link names, with the ``known`` entry it is in; None once it is
    gone, or its project is no longer known. A removed set's link stays removed, whatever now has
    its name (ADR 0007)."""
    if link.get("removed"):
        return None
    try:
        project = known_project(registry, str(link.get("project") or ""))
    except Missing:
        return None
    held = set_named(project, str(link.get("ref") or ""))
    return None if held is None else (project, held)


def linked_frames(registry: Registry, link: Mapping[str, object]) -> Path | None:
    """The folder of the frames a catalog link to a frame set means: the version it names, else
    the set's current one, never simply the frames it first came with. None when the set is gone;
    refused (``versions.no_version``) when the version it names is."""
    found = linked_set(registry, link)
    if found is None:
        return None
    return version_folder(*found, cast("int | None", link.get("version")))


def set_named(project: KnownFolder, name: str) -> ListedSet | None:
    """The set of ``project`` called ``name``, or None."""
    return next((s for s in project_sets_of(project) if s["name"] == name), None)


def game_set(registry: Registry, name: str) -> tuple[KnownFolder, ListedSet] | None:
    """The set called ``name`` among the known projects, the open one's first, with the
    ``known`` entry it is in: a set the open game works with, wherever its frames are (its own
    folder, a footage folder)."""
    known = sorted(registry.known(), key=lambda project: project["id"] != registry.current_id())
    for project in known:
        held = set_named(project, name)
        if held is not None:
            return project, held
    return None


def project_sets_of(project: KnownFolder) -> list[ListedSet]:
    return project_sets(project["path"], project["frames"])


class LinkCheck:
    """Whether a link's target still exists: a library entry on disk, or a frame set in the
    project the link names (one that has left the projects list counts as gone).

    Made for one request: the library's rows are read once, and the disk is asked only for what
    a link names (its file, a sheet's atlas), once each however many links name it."""

    def __init__(self, registry: Registry, gallery: GalleryService) -> None:
        self._gallery = gallery
        self._held = {e["id"]: e for e in gallery.entries()}
        self._known = registry.known()
        self._sets_of = _listed_once()
        self._names: dict[str, set[str]] = {}
        self._there: dict[str, bool] = {}
        self._atlases: dict[str, Entry] = {}
        built = _built_from_sets(self._held.values())
        self.stages = stage_check(self._known, built, self._sets_of)

    def __call__(self, link: Slot) -> bool:
        if link["kind"] == "library":
            return self._on_disk(link["ref"])
        # A removed set's link stays removed, whatever now has its name (ADR 0007).
        if link.get("removed"):
            return False
        return bool(link.get("project")) and link["ref"] in self._names_in(link["project"])

    def _on_disk(self, ref: str) -> bool:
        if ref not in self._there:
            entry = self._held.get(ref)
            self._there[ref] = entry is not None and Path(entry["file"]).is_file()
        return self._there[ref]

    def _names_in(self, path: str) -> set[str]:
        if path not in self._names:
            project = next((p for p in self._known if same_path(p["path"], path)), None)
            self._names[path] = {s["name"] for s in self._sets_of(project)} if project else set()
        return self._names[path]

    def entry(self, ref: str) -> Entry | None:
        """The library entry ``ref``, as :meth:`GalleryService.entry` answers it."""
        return self._held.get(ref) or self._gallery.entry(ref)

    def manifest(self, entry: Entry) -> Entry:
        """``manifest_of`` the entry, its file read once."""
        file = str(entry.get("manifest_file") or "")
        if file not in self._atlases:
            self._atlases[file] = manifest_of(entry)
        return self._atlases[file]

    def animations(self, ref: str) -> set[str] | None:
        """The animation names a library sheet's atlas carries; None when it is not a sheet."""
        entry = self._held.get(ref)
        if entry is None or entry.get("kind") != "sheet":
            return None
        named = self.manifest(entry).get("animations") or []
        return {a["name"] for a in named if isinstance(a, dict) and a.get("name")}


def link_check(registry: Registry, gallery: GalleryService) -> LinkCheck:
    """The check of one request's links (:class:`LinkCheck`)."""
    return LinkCheck(registry, gallery)


def _has_files(folder: Path) -> bool:
    return folder.is_dir() and any(folder.iterdir())


def made_by(output_root: Path, name: str, by: str) -> bool:
    """Whether a version of the set ``name`` was made by ``by`` (pick or edit), read from its
    versions without building or reading anything in."""
    held = set_versions.stored(output_root, name)
    return held is not None and any(v["by"] == by for v in held["versions"])


def _listed_once() -> Callable[[KnownFolder], list[ListedSet]]:
    """``sets_of(project)``: a project's sets, listed (every manifest read) once however many
    links name one of them."""
    listed: dict[str, list[ListedSet]] = {}

    def sets_of(project: KnownFolder) -> list[ListedSet]:
        if project["path"] not in listed:
            listed[project["path"]] = project_sets_of(project)
        return listed[project["path"]]

    return sets_of


def stage_check(
    known: list[KnownFolder],
    built: set[tuple[str, str, str]],
    sets_of: Callable[[KnownFolder], list[ListedSet]],
) -> Callable[[Slot], dict[str, bool] | None]:
    """How far a linked frame set got through the build half: frames, picked, cutout, sheet,
    animation. Read from what is on disk (its versions, older picked and cutouts folders, a set
    made by removing the background) and from the library's sheets and animations that name the
    set (``built``, see ``_built_from_sets``). A link to anything else, or to a set that is gone,
    has no stages (``None``). ``sets_of`` lists a project's sets."""

    def stages(link: Slot) -> dict[str, bool] | None:
        if link["kind"] != "frameset" or not link.get("project") or link.get("removed"):
            return None
        project = next((p for p in known if same_path(p["path"], link["project"])), None)
        if project is None:
            return None
        sets = sets_of(project)
        found = next((s for s in sets if s["name"] == link["ref"]), None)
        if found is None:
            return None
        return _set_stages(project, link, found["count"] > 0, built, sets)

    return stages


def _built_from_sets(entries: Iterable[Entry]) -> set[tuple[str, str, str]]:
    """(project folder, set, "sheet" or "animation") of each the library kept from a set, and
    ("", set id, kind) of each that names its set's id."""
    built: set[tuple[str, str, str]] = set()
    for entry in entries:
        if entry.get("kind") not in ("sheet", "animation"):
            continue
        provenance = entry.get("provenance") or {}
        if provenance.get("set_id"):
            built.add(("", str(provenance["set_id"]), entry["kind"]))
        if provenance.get("set") and provenance.get("project_path"):
            built.add(
                (str(Path(provenance["project_path"]).resolve()), provenance["set"], entry["kind"])
            )
    return built


def _cut_out(sets: list[ListedSet], name: str) -> bool:
    """Whether one of the project's ``sets`` was made from ``name`` by removing its background."""
    return any(s.get("from") == name and s.get("kind") == "remove-background" for s in sets)


def _set_stages(
    project: KnownFolder,
    link: Mapping[str, object],
    has_frames: bool,
    built: set[tuple[str, str, str]],
    sets: list[ListedSet],
) -> dict[str, bool]:
    name = str(link["ref"])
    path = Path(project["path"])
    out = set_admin.project_root(project)
    resolved = str(path.resolve())

    def kept(kind: str) -> bool:
        by_id = bool(link.get("set_id")) and ("", link["set_id"], kind) in built
        return by_id or (resolved, name, kind) in built

    return {
        "frames": has_frames,
        "picked": _has_files(out / "picked" / name) or made_by(out, name, "pick"),
        "cutout": _has_files(out / "cutouts" / name)
        or made_by(out, name, "edit")
        or _cut_out(sets, name),
        "sheet": kept("sheet"),
        "animation": kept("animation"),
    }


# Where the catalog keeps a link to a frame set, by the key of the list holding it.
_LINKED = {
    "characters": ("portrait", "references"),
    "animations": ("source",),
    "scenes": ("source",),
    "backgrounds": ("source",),
    "assets": ("source",),
}
# Whose a slot or a scene is, so it reads "animation Fox › walk": the snapshot list its owner is in.
_OWNERS = (("character_id", "characters"), ("asset_id", "assets"))


def game_snapshot(folder: str | Path) -> dict:
    """The catalog of the game in ``folder``, read from that game's own file (links live in
    each game's catalog), whichever game is open, or none."""
    return snapshot_of(for_project(folder))


def snapshot_of(db: CatalogDatabase) -> dict:
    """The catalog in ``db`` as it is now; an empty one while it has no file yet."""
    with db.reading() as session:
        return CatalogService(None if session is None else CatalogRepository(session)).snapshot()


def games_reading(games: list[str], project: KnownFolder) -> list[str]:
    """The folders of the games whose catalog may link to a set of ``project`` (a ``known``
    folder): the game it is known under, and each of ``games`` that is it or reads it as
    footage, each once."""
    folder = project["path"]
    found = [project.get("game") or folder]
    for game in games:
        own = same_path(game, folder)
        if own or any(same_path(s["path"], folder) for s in sources.load(game)):
            found.append(game)
    return list({str(Path(g).resolve()): g for g in found}.values())


def set_users(registry: Registry) -> Callable[[KnownFolder, str], list[str]]:
    """``users(project, name)``: what links to a set of ``project`` (a ``known`` folder), from
    the catalog of every game that reads that folder (its own, or as footage), each read once.

    Links live in each game's own catalog, so neither the open game's nor the home's says what
    another game uses; a footage folder two games read is used by either one's links."""
    games = [str(projects.work_root(e)) for e in registry.entries()]
    snapshots: dict[str, dict] = {}
    readers: dict[str, list[str]] = {}

    def reading(project: KnownFolder) -> list[str]:
        folder = project["path"]
        if folder not in readers:
            readers[folder] = games_reading(games, project)
        return readers[folder]

    def users(project: KnownFolder, name: str) -> list[str]:
        found: list[str] = []
        for game in reading(project):
            if game not in snapshots:
                snapshots[game] = game_snapshot(game)
            found += used_by(snapshots[game], project["path"], name)
        return found

    return users


def frameset_ref(
    link: object, project: str | None = None, names: Collection[str] | None = None
) -> str | None:
    """The set a catalog link names, when it is a link to a frame set of a project: of
    ``project`` when given (``same_path``), and one of ``names`` when given. None for any
    other link."""
    if not isinstance(link, dict):
        return None
    held = cast("dict[str, object]", link)
    found = held.get("project")
    if held.get("kind") != "frameset" or not found:
        return None
    if project is not None and not same_path(str(found), project):
        return None
    ref = str(held.get("ref"))
    return ref if names is None or ref in names else None


def _set_links(snapshot: dict, project: str) -> Iterator[tuple[str, dict, str, dict]]:
    """Every link to a frame set of ``project`` in a catalog: its list, item, field and link."""
    for key, fields in _LINKED.items():
        for item in snapshot.get(key, []):
            for field in fields:
                value = item.get(field)
                for link in value if isinstance(value, list) else [value]:
                    if frameset_ref(link, project) is not None:
                        yield key, item, field, link


def _entry_name(snapshot: dict, item: dict) -> str:
    """A catalog item's name, under its owner's when it is a slot or a scene: "Fox › walk"."""
    kinds = {kind["id"]: kind["name"] for kind in snapshot.get("anim_types", [])}
    name = item.get("name") or kinds.get(item.get("anim_type_id")) or item["id"]
    if item.get("direction"):
        name = f"{name} {item['direction']}"
    for field, key in _OWNERS:
        owner = next((o for o in snapshot.get(key, []) if o["id"] == item.get(field)), None)
        if owner is not None:
            return f"{owner.get('name') or owner['id']} › {name}"
    return name


def used_by(snapshot: dict, project: str, name: str) -> list[str]:
    """The catalog entries that link to a frame set, as "character Fox (portrait)",
    "animation Fox › walk (source)" and so on. A link to a removed set of the name is not one."""
    return [
        f"{key[:-1]} {_entry_name(snapshot, item)} ({field})"
        for key, item, field, link in _set_links(snapshot, project)
        if link["ref"] == name and not link.get("removed")
    ]


def links_into(snapshot: dict, project: str) -> int:
    """How many catalog links name a frame set of ``project``: what a game stops finding when
    it no longer reads that folder."""
    return sum(1 for _ in _set_links(snapshot, project))


def game_set_users(registry: Registry, name: str) -> list[str]:
    """What links to the set called ``name`` of the open game, wherever its frames are (its own
    folder first, then a footage folder); nothing when no known folder has it."""
    known = sorted(registry.known(), key=lambda project: project["id"] != registry.current_id())
    holder = next((p for p in known if set_named(p, name) is not None), None)
    return set_users(registry)(holder, name) if holder else []


def with_ids(project: KnownFolder, listed: list[ListedSet]) -> list[dict[str, object]]:
    """``listed`` (sets of the known folder ``project``) each with its row's ``id`` in the
    catalog of the game it belongs to (ADR 0007): the game's own sets, and a footage folder read
    as a set. A set built in a footage folder that was a project of its own has none (None): a
    link names it by its name and folder. With the id come whose the set is and what it was made
    from (``character_id``, ``made_from_set``, ``made_from_version``), what the assets' *by
    character* tree is read from."""
    game = project.get("game") or project["path"]
    rows = SetRows(game).by_name()
    own = same_path(project["path"], game)
    out: list[dict[str, object]] = []
    for held in listed:
        row = rows.get(held["name"])
        external = bool(held.get("external"))
        fits = row is not None and (row["footage"] is not None) == external and (own or external)
        if row is None or not fits:
            out.append({**held, "id": None})
            continue
        out.append(
            {
                **held,
                "id": row["id"],
                "character_id": row["character_id"],
                "made_from_set": row["made_from_set"],
                "made_from_version": row["made_from_version"],
            }
        )
    return out
