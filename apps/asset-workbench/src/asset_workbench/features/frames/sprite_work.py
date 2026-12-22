"""A sprite made the way the build pages make one: a frame set from a clip, pictures or a folder,
the frames that stand out picked, the background removed, the strays cleaned, one size with the
feet on one line, and the sheet packed with its animation. The recipe steps
(``recipe_steps.py``) and the agent tools (``SpriteAsks``, handed to the core's
``board_tools/sprites.py`` as the caller's part ``sprites``) both go through these, so a run and a
tool give the same sprite.

Each works on the set it is named, never the one the person has open, which stays open; each
take of the set is its next version, as the edit stage's derive makes it.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Collection, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict, cast

from background_remover import METHODS as KEY_METHODS
from frame_picker.images import find_images
from sprite_workbench import colours
from sprite_workbench.pack import MODES as PACK_MODES
from sprite_workbench.services.saves import SaveFlow
from sprite_workbench.versions import Versions
from sprite_workbench.web.errors import Invalid, Missing

from ... import frameset
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ...studio import Studio
from ..catalog.catalog_links import known_project
from . import recolour as recolours
from . import set_rename

if TYPE_CHECKING:
    from sprite_workbench import Workbench

__all__ = [
    "ANCHORS",
    "KEY_METHODS",
    "MAX_FRAMES",
    "MAX_KEEP",
    "PACK_MODES",
    "WAYS",
    "SpriteAsks",
    "cleaned",
    "keyed",
    "made_set",
    "picked",
    "sheet_made",
    "sized",
]

MAX_FRAMES = 240
MAX_KEEP = 64
# How the frames are picked: the pick page's suggestions spread over the clip, or the frames
# that say the movement best (pick-frames --count).
WAYS = ("spread", "poses")
ANCHORS = ("feet", "centre", "top")


class SetMade(TypedDict):
    set: str
    frames: int
    made_from: str
    render_id: NotRequired[str]


class Picked(TypedDict):
    set: str
    indices: list[int]
    frames: int
    version: int


class Taken(TypedDict):
    """A take of the set: its frames, and the version it made (the current when it made none)."""

    set: str
    frames: int
    version: int


class Cleaned(Taken):
    strays: int


class Sized(Taken):
    height: int
    cell: list[int]


class SheetMade(TypedDict):
    set: str
    sheet: str
    atlas: str
    library_id: str | None
    animation: str
    frames: int
    fps: int
    loop: bool
    preview: str
    preview_library_id: str | None


class VersionRow(TypedDict):
    n: int
    what: str
    count: int
    mark: str


class SheetRow(TypedDict):
    name: str
    frames: int
    animations: list[str]
    library_id: NotRequired[str]


class SetRow(TypedDict):
    name: str
    kind: str
    frames: int
    version: int
    versions: list[VersionRow]
    sheets: list[SheetRow]
    id: NotRequired[str]
    made_from: NotRequired[str]


# ---- making a set --------------------------------------------------------------------------


def free_name(studio: Studio, asked: str) -> str:
    """The set's name as a set name can hold it, and free (``<name>-2`` when taken)."""
    return studio.free_set_name(frameset.slug(asked.strip() or "sprite", room=60))


def made_set(
    studio: Studio,
    name: str,
    *,
    render_id: str | None = None,
    render_ids: Sequence[str] = (),
    folder: str | None = None,
    start: float | None = None,
    end: float | None = None,
    max_frames: int | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> SetMade:
    """A new set from a rendered clip (decoded, ``start`` to ``end`` seconds, at most
    ``max_frames``), from pictures (``render_ids``, in order) or from a folder of images; the set
    the person has open stays open."""
    free = free_name(studio, name)
    if render_id:
        built = studio.import_render(
            render_id,
            free,
            start=start,
            end=end,
            max_frames=max_frames,
            should_stop=should_stop,
            opens=False,
        )
        return {
            "set": built["name"],
            "frames": len(built["frames"]),
            "made_from": "clip",
            "render_id": render_id,
        }
    if render_ids:
        built = studio.build(list(render_ids), free, opens=False)
        return {"set": built["name"], "frames": len(built["frames"]), "made_from": "pictures"}
    built = studio.import_folder(str(folder), free, opens=False)
    frames = cast("list[object]", built["frames"])
    return {"set": str(built["name"]), "frames": len(frames), "made_from": "folder"}


# ---- reading the sets ------------------------------------------------------------------------


def _versions(studio: Studio, held: Mapping[str, object]) -> tuple[int, list[VersionRow]]:
    """The set's current version and every one, newest first, as kept (nothing written)."""
    name = str(held["name"])
    kept = Versions(Path(str(held["path"])), studio.output_root_of(name)).as_dict()
    rows: list[VersionRow] = [
        {"n": v["n"], "what": v["what"], "count": v["count"], "mark": str(v.get("mark") or "")}
        for v in kept["versions"]
    ]
    return int(kept["current"]), rows


def _sheet_entries(gallery: GalleryService, name: str) -> dict[str, str]:
    """The library entries of the sheets packed from the set ``name``, by file name: the sheet
    itself, or its copy in the library (``<game>-<sheet>.png``)."""
    found: dict[str, str] = {}
    for entry in gallery.annotated_entries("sheet"):
        provenance = cast("Mapping[str, object]", entry.get("provenance") or {})
        if provenance.get("set") == name and entry.get("exists"):
            found[Path(str(entry["file"])).name] = str(entry["id"])
    return found


def _sheet_entry(entries: Mapping[str, str], sheet: str) -> str | None:
    own = f"{sheet}.png"
    return entries.get(own) or next(
        (entry for file, entry in entries.items() if file.endswith(f"-{own}")), None
    )


def _sheets_of(studio: Studio, gallery: GalleryService, name: str) -> list[SheetRow]:
    rows: list[SheetRow] = []
    entries: dict[str, str] | None = None
    for sheet in studio.sheets():
        if sheet["set"] != name or not sheet["packed"]:
            continue
        row: SheetRow = {
            "name": sheet["name"],
            "frames": sheet["frames"],
            "animations": list(sheet["animation_names"]),
        }
        entries = _sheet_entries(gallery, name) if entries is None else entries
        entry = _sheet_entry(entries, sheet["name"])
        if entry:
            row["library_id"] = entry
        rows.append(row)
    return rows


def sets_listed(studio: Studio, gallery: GalleryService, name: str | None = None) -> list[SetRow]:
    """The game's frame sets (only ``name`` when given; ``frameset.missing`` when it has none):
    each one's frames, versions and the sheets packed from it, with their library ids."""
    listed = studio.sets()
    if name is not None:
        listed = [s for s in listed if s["name"] == name]
        if not listed:
            raise _missing_set(name)
    rows: list[SetRow] = []
    for held in listed:
        current, versions = _versions(studio, held)
        count = next((v["count"] for v in versions if v["n"] == current), held.get("count") or 0)
        row: SetRow = {
            "name": str(held["name"]),
            "kind": str(held.get("kind") or ""),
            "frames": int(cast("int", count)),
            "version": current,
            "versions": versions,
            "sheets": _sheets_of(studio, gallery, str(held["name"])),
        }
        if held.get("id"):
            row["id"] = str(held["id"])
        if held.get("from"):
            row["made_from"] = str(held["from"])
        rows.append(row)
    return rows


def _missing_set(name: str) -> Missing:
    return Missing("frameset.missing", "no frame set {name}", name=name)


# ---- the takes -------------------------------------------------------------------------------


def _bench(studio: Studio, name: str) -> Workbench:
    """The build stages of a set (the studio keeps one per set)."""
    return cast("Workbench", studio.bench(name))


def spaced(indices: list[int], keep: int) -> list[int]:
    """At most ``keep`` of ``indices``, spread evenly over them."""
    if len(indices) <= keep:
        return indices
    step_by = len(indices) / keep
    return [indices[int(i * step_by)] for i in range(keep)]


def picked(
    studio: Studio,
    flow: SaveFlow,
    name: str,
    *,
    keep: int = 12,
    way: str = "spread",
    loop: bool = False,
    indices: Sequence[int] | None = None,
    check: Callable[[], None] = lambda: None,
) -> Picked:
    """The set's picks saved as its next version: ``indices`` as given, else ``keep`` frames the
    pick page would suggest (``spread``: one per run of alike frames, spread over the clip;
    ``poses``: the frames that say the movement best, from one round of a ``loop``)."""
    bench = _bench(studio, name)
    if indices is not None:
        chosen = list(dict.fromkeys(indices))
    elif way == "poses":
        chosen = bench.pick.poses(keep, loop=loop)
    else:
        frames = bench.pick.payload()["frames"]
        suggested = [f["index"] for f in frames if f["suggested"]] or [f["index"] for f in frames]
        chosen = spaced(suggested, keep)
    check()
    saved = flow.pick(bench, chosen)
    version = cast("Mapping[str, object]", saved["version"])
    return {
        "set": name,
        "indices": chosen,
        "frames": int(cast("int", saved["written"])),
        "version": int(cast("int", version["n"])),
    }


def _derived(
    studio: Studio,
    name: str,
    op: str,
    *,
    key: dict[str, object] | None = None,
    clean: dict[str, object] | None = None,
    normalise: dict[str, object] | None = None,
) -> Mapping[str, object]:
    """The derive ``op`` on the set ``name`` as its next version, the open set left open."""
    return studio.derive(op, key=key, clean=clean, normalise=normalise, source=name, opens=False)


def _taken(name: str, built: Mapping[str, object]) -> Taken:
    version = cast("Mapping[str, object]", built["version"])
    return {
        "set": name,
        "frames": int(cast("int", version["count"])),
        "version": int(cast("int", version["n"])),
    }


def keyed(studio: Studio, name: str, key: Mapping[str, object]) -> Taken:
    """The set's frames with their background removed (``key``: the edit stage's knobs,
    ``method`` among :data:`KEY_METHODS`), as its next version."""
    method = str(key.get("method") or "smooth")
    if method not in KEY_METHODS:
        raise Invalid(
            "recipe.method_unknown",
            "method must be one of {allowed}",
            allowed=", ".join(KEY_METHODS),
        )
    return _taken(name, _derived(studio, name, "remove-background", key={**key, "method": method}))


def _current(studio: Studio, name: str) -> Taken:
    held = _bench(studio, name).versions
    version = held.get(held.current)
    return {"set": name, "frames": version.count, "version": version.n}


def cleaned(studio: Studio, name: str, knobs: Mapping[str, object]) -> Cleaned:
    """The strays a background removal leaves (background on the cut's edge, specks, pinholes)
    taken out of every frame, as the set's next version (sprite-cleaner, the edit stage's strays
    tab). A set with none is left as it is, at the version it was."""
    try:
        built = _derived(studio, name, "clean", clean=dict(knobs))
    except Invalid as refused:
        if refused.code != "clean.nothing_found":
            raise
        return {**_current(studio, name), "strays": 0}
    return {**_taken(name, built), "strays": _strays_of(built)}


def _strays_of(built: Mapping[str, object]) -> int:
    """How many strays a clean took out: the derive answers no info for it, its version's line
    says it last (``strays taken out · 12``)."""
    what = str(cast("Mapping[str, object]", built["version"]).get("what") or "")
    said = what.rsplit("·", 1)[-1].strip()
    return int(said) if said.isdigit() else 0


def sized(
    studio: Studio,
    name: str,
    *,
    height: int | None = None,
    anchor: str = "feet",
    resample: str = "nearest",
) -> Sized:
    """Every frame's character brought to one ``height`` (the set's median when left out) and
    moved so its ``anchor`` (the feet) lies on one line, on one cell that holds them all
    (frame-sizer's normalise, every frame forced): a steady sprite, as the set's next version."""
    count = len(_bench(studio, name).edit.paths)
    knobs: dict[str, object] = {
        "target": height,
        "anchor": anchor,
        "resample": resample,
        "grow": True,
        "force": list(range(count)),
    }
    built = _derived(studio, name, "normalise", normalise=knobs)
    info = cast("Mapping[str, object]", built.get("normalise") or {})
    cell = cast("list[int]", info.get("cell") or [])
    return {
        **_taken(name, built),
        "height": int(cast("int", info.get("median") or height or 0)),
        "cell": [int(side) for side in cell],
    }


def library_entry(gallery: GalleryService, made: Mapping[str, object]) -> str | None:
    """The library entry of what a save made: its copy in the library, else the file itself."""
    for key in ("library_copy", "output"):
        found = made.get(key)
        if found:
            entry = gallery.id_of(str(found))
            if entry:
                return entry
    return None


class Packed(TypedDict):
    set: str
    sheet: str
    atlas: str
    entry: str | None


def packed(
    studio: Studio, flow: SaveFlow, gallery: GalleryService, name: str, knobs: Mapping[str, object]
) -> Packed:
    """The set's frames packed into a sheet with its atlas, kept in the library."""
    made = flow.pack(_bench(studio, name), dict(knobs), overwrite=True)
    return {
        "set": name,
        "sheet": str(made["output"]),
        "atlas": str(made["atlas"]),
        "entry": library_entry(gallery, made),
    }


class Animated(TypedDict):
    set: str
    name: str
    file: str
    entry: str | None


def animated(
    studio: Studio,
    flow: SaveFlow,
    gallery: GalleryService,
    name: str,
    animation: str,
    *,
    fps: int = 8,
    loop: bool = True,
    fmt: str = "gif",
) -> Animated:
    """An animation of every frame on the set's sheet, stored in its atlas (looping, or played
    once) and kept as a preview file in the library."""
    bench = _bench(studio, name)
    # One of that name already on the sheet is made again in its place.
    held = {str(a.get("part_of") or a["name"]) for a in bench.sheet_stage().animations}
    previous = animation if animation.strip() in held else None
    stored = flow.animate(
        bench, animation, {"fps": fps, "loop": 0 if loop else 1}, previous=previous
    )
    stored_name = str(stored["name"])
    exported = flow.export_animation(
        bench, stored_name, {"format": fmt, "loop": 0 if loop else 1}, overwrite=True
    )
    return {
        "set": name,
        "name": stored_name,
        "file": str(exported["output"]),
        "entry": library_entry(gallery, exported),
    }


def sheet_made(
    studio: Studio,
    flow: SaveFlow,
    gallery: GalleryService,
    name: str,
    knobs: Mapping[str, object],
    animation: str,
    *,
    fps: int = 8,
    loop: bool = True,
) -> SheetMade:
    """The set packed into a sheet and an animation of it made: the sheet's library entry (what
    the catalog's assign takes), the animation's name on it and a preview."""
    sheet = packed(studio, flow, gallery, name, knobs)
    made = animated(studio, flow, gallery, name, animation, fps=fps, loop=loop)
    # The animation is stored in the sheet's atlas, which its library copy now carries too.
    entry = sheet["entry"] or library_entry(gallery, {"output": sheet["sheet"]})
    return {
        "set": name,
        "sheet": sheet["sheet"],
        "atlas": sheet["atlas"],
        "library_id": entry,
        "animation": made["name"],
        "frames": _current(studio, name)["frames"],
        "fps": fps,
        "loop": loop,
        "preview": made["file"],
        "preview_library_id": made["entry"],
    }


# ---- for the agent tools ---------------------------------------------------------------------


def _beside(name: str, taken: Collection[str]) -> str:
    """``name``, or with the first free number when it is ``taken`` (a look's is 40 long at most)."""
    if name not in taken:
        return name
    numbered = (f"{name[:36].rstrip()} {n}" for n in itertools.count(2))
    return next(each for each in numbered if each not in taken)


class SpriteAsks:
    """The sprite work of one game, as the agent tools ask it (the core's ``SpriteMaker``):
    handed to ``/agent/tools`` and the board's chat by ``web/deps.get_sprite_asks``."""

    def __init__(
        self, studio: Studio, flow: SaveFlow, gallery: GalleryService, registry: Registry
    ) -> None:
        self.studio = studio
        self.registry = registry
        self.flow = flow
        self.gallery = gallery

    def made_set(
        self,
        name: str,
        *,
        render_id: str | None,
        render_ids: Sequence[str],
        folder: str | None,
        start: float | None,
        end: float | None,
        max_frames: int | None,
    ) -> SetMade:
        return made_set(
            self.studio,
            name,
            render_id=render_id,
            render_ids=render_ids,
            folder=folder,
            start=start,
            end=end,
            max_frames=max_frames,
        )

    def sets(self, name: str | None) -> list[SetRow]:
        return sets_listed(self.studio, self.gallery, name)

    def pick(
        self, name: str, *, keep: int, way: str, loop: bool, indices: Sequence[int] | None
    ) -> Picked:
        self._held(name)
        return picked(self.studio, self.flow, name, keep=keep, way=way, loop=loop, indices=indices)

    def remove_background(self, name: str, key: Mapping[str, object]) -> Taken:
        self._held(name)
        return keyed(self.studio, name, key)

    def clean(self, name: str, knobs: Mapping[str, object]) -> Cleaned:
        self._held(name)
        return cleaned(self.studio, name, knobs)

    def size(self, name: str, *, height: int | None, anchor: str, resample: str) -> Sized:
        self._held(name)
        return sized(self.studio, name, height=height, anchor=anchor, resample=resample)

    def sheet(
        self, name: str, knobs: Mapping[str, object], animation: str, *, fps: int, loop: bool
    ) -> SheetMade:
        self._held(name)
        return sheet_made(
            self.studio, self.flow, self.gallery, name, knobs, animation, fps=fps, loop=loop
        )

    def frames_of(self, name: str, version: int | None) -> tuple[int, list[Path]]:
        """A version of the set (its current one when none is named) and its frames' files."""
        self._held(name)
        held = _bench(self.studio, name).versions
        chosen = held.known(version if version is not None else held.current)
        return chosen.n, find_images(held.folder_of(chosen.n))

    def make_current(self, name: str, version: int) -> Taken:
        """``version`` as the set's current one, no version made or dropped; its stages are read
        again at their next use, as the version list's switch does."""
        self._held(name)
        _bench(self.studio, name).versions.make_current(version)
        self.studio.forget_bench(name)
        return _current(self.studio, name)

    def copied(self, name: str, to: str, flip: str | None) -> Taken:
        """A new set called ``to``: the current version's frames as they are, or mirrored
        (``flip``)."""
        self._held(name)
        if flip is None:
            built = self.studio.duplicate(to, source=name, current=True, opens=False)
        else:
            built = self.studio.mirror(to, flip=flip, source=name, current=True, opens=False)
        return _current(self.studio, str(built["name"]))

    def renamed(self, name: str, to: str) -> Taken:
        """The set called ``to``; what was made from it and what links it follow."""
        self._held(name)
        known = known_project(self.registry, str(self.studio.folder))
        done = set_rename.rename_in(self.registry, known, name, to)
        return _current(self.studio, str(done["name"]))

    def recoloured(self, name: str, look: Mapping[str, object]) -> Taken:
        """The look laid on the set as a new one named after it; the look is kept with the game,
        beside one of its name that the set has already (``blue 2``), and not when it makes no
        set. Without a ``table`` its ids are the set's groups as kept, or found now."""
        self._held(name)
        roots, _ = recolours.roots_of(self.studio, name)
        table = look.get("table") or self.colour_groups(name)
        looks = recolours.Looks(self.studio.folder)
        asked = colours.look_of({**look, "table": table})
        held = {each["name"]: each for each in looks.of(name, roots)}
        same = held.get(asked["name"])
        if same and (same["groups"], same["table"]) == (asked["groups"], asked.get("table")):
            (made,) = recolours.derive_sets(self.studio, same, [name], opens=False)
            return _current(self.studio, made["name"])
        kept = looks.keep({**asked, "name": _beside(asked["name"], held)}, name, roots)
        try:
            (made,) = recolours.derive_sets(self.studio, kept, [name], opens=False)
        except Exception:
            looks.remove(kept["name"], name, roots)
            raise
        return _current(self.studio, made["name"])

    def colour_groups(self, name: str) -> Mapping[str, object]:
        """The set's colour groups as kept, else found now."""
        self._held(name)
        stage = _bench(self.studio, name).edit
        found = colours.kept(stage.output) or colours.find(stage)
        return cast("Mapping[str, object]", found)

    def _held(self, name: str) -> None:
        """``frameset.missing`` for a set the game has not, before a bench is made for it."""
        if not any(s["name"] == name for s in self.studio.sets()):
            raise _missing_set(name)
